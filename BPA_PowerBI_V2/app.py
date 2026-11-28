"""AgroPredict · aplicación académica local."""
import json
import logging
import sqlite3

import pandas as pd
import streamlit as st

import agro_scenarios as ag
import config

from pathlib import Path

st.set_page_config(page_title="AgroPredict · Simulador agrícola", layout="wide")
state = st.session_state
VIEWS = ["Inicio", "Simulador", "Comparar escenarios", "Historial", "Información del modelo"]
CONTEXT = ["country", "year", "crop_group", "crop", "source_record_id"]
SUMMARY = {"scenario_name": "Escenario", "predicted_production_t": "Estimación (t)",
           "baseline_predicted_t": "Base (t)", "delta_t": "Diferencia (t)", "delta_pct": "Cambio (%)"}
PESTICIDES = {"Herbicides", "Insecticides", "Fungicides and Bactericides"}
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agropredict")
st.markdown(f"<style>{Path(__file__).parent.joinpath('styles/app.css').read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True)


@st.cache_resource
def load_model(stamp):
    bundle, version = ag.model()
    meta = json.loads((config.MODELS_DIR / "metadata.json").read_text(encoding="utf-8"))
    if meta["model_version"] != version:
        raise ValueError("Regenera el contrato del modelo.")
    return bundle, version, meta


@st.cache_data
def load_history(stamps):
    return ag.historical()


def navigate(view):
    state.nav_target = view
    state.nav_epoch = state.get("nav_epoch", 0) + 1


def fmt(value):
    return f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


def compact(value):
    if abs(value) >= 1_000_000:
        return f"{fmt(value / 1_000_000)} M t"
    if abs(value) >= 1_000:
        return f"{fmt(value / 1_000)} mil t"
    return f"{fmt(value)} t"


def heading(title, subtitle):
    st.markdown('<p class="ap-kicker">AGROPREDICT / PLANIFICACIÓN AGRÍCOLA</p>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<p class="ap-subtitle">{subtitle}</p>', unsafe_allow_html=True)


def empty(title, body):
    st.markdown(f'<div class="ap-empty"><strong>{title}</strong>{body}</div>', unsafe_allow_html=True)


def chart(data, x, y, title):
    import altair as alt

    plot = alt.Chart(data).mark_bar(cornerRadiusEnd=3, color="#32845B", size=24).encode(
        x=alt.X(x, title="Toneladas", axis=alt.Axis(format="~s", grid=False)),
        y=alt.Y(y, title=None, sort=None, scale=alt.Scale(paddingInner=0.35)),
        tooltip=[alt.Tooltip(y, title="Escenario"), alt.Tooltip(x, title="Producción (t)", format=",.2f")],
    ).properties(title=title, height=alt.Step(52))
    st.altair_chart(plot, width="stretch")


def download(frame, label, filename):
    st.download_button(label, frame.to_csv(index=False).encode("utf-8-sig"), filename, "text/csv")


def persist(rows):
    try:
        ag.save(rows)
        st.success("Guardado en el historial local.")
    except (OSError, sqlite3.Error):
        logger.exception("Error al guardar escenarios")
        st.error("No se pudo guardar. Comprueba que el CSV esté cerrado y vuelve a intentarlo.")


def inputs_table(rows):
    data = {r["scenario_name"]: [r[k] for k in features] for r in rows}
    table = pd.DataFrame(data, index=[ag.LABELS[k] for k in features])
    table.insert(0, "Unidad", ["ha" if k == ag.AREA else "t asignadas" for k in features])
    for r in rows[1:]:
        table["Cambio · " + r["scenario_name"]] = table[r["scenario_name"]] - table[rows[0]["scenario_name"]]
    st.dataframe(table)


def simulate():
    heading("Estima la producción agrícola", "Configura una campaña y revisa el volumen estimado para la planificación logística.")
    left, right = st.columns([1.1, 0.9], gap="large")
    with left:
        st.subheader("1. Configura el escenario")
        simulate_form()
    with right:
        st.subheader("2. Resultado")
        simulate_result()


def simulate_form():
    saved = state.get("recovered")
    modes = ["Registro histórico", "Ingreso manual"] + (["Copia del historial"] if saved else [])
    mode = st.radio("Origen de las entradas", modes, horizontal=True, index=len(modes)-1 if saved else 0)
    if mode == "Copia del historial":
        context = {k: saved[k] for k in CONTEXT}
        seed = saved
        record = clean.loc[(clean.Pais == context["country"]) & (clean.Year == context["year"]) &
                           (clean.Cultivo == context["crop"])].iloc[0]
        context["year"] = int(context["year"])
        st.caption(f"Referencia · {record.Pais} / {record.Cultivo} / {record.Year}")
    else:
        subset = clean
        context_left, context_right = st.columns(2)
        for col, label, holder in zip(["Pais", "Year", "Agrupacion", "Cultivo"],
                                      ["País", "Año", "Agrupación", "Cultivo"],
                                      [context_left, context_right, context_left, context_right]):
            selected = holder.selectbox(label, sorted(subset[col].unique(), reverse=col == "Year"))
            subset = subset[subset[col] == selected]
        record = subset.iloc[0]
        context = dict(country=record.Pais, year=int(record.Year), crop_group=record.Agrupacion,
                       crop=record.Cultivo, source_record_id=f"{record.Pais}|{record.Year}|{record.Cultivo}")
        seed = record
    scope = (mode, context["source_record_id"], saved["scenario_id"] if mode == "Copia del historial" else "",
             version, state.get("reset_count", 0))
    state.active_scope = scope
    state.active_record = record
    if st.button("Restaurar valores de referencia", disabled=mode == "Ingreso manual"):
        if mode == "Copia del historial":
            state.pop("recovered", None)
        state.reset_count = state.get("reset_count", 0) + 1
        state.pop("result", None)
        state.pop("alternatives", None)
        st.rerun()
    values = {}
    with st.form(str(scope)):
        st.markdown("**Superficie productiva**")
        def field(k):
            unit = "ha" if k == ag.AREA else "t"
            return st.number_input(f"{ag.LABELS[k]} ({unit})", min_value=0.0, format="%.6f",
                                   value=None if mode == "Ingreso manual" else float(seed[k]),
                                   key=str((scope, k)), help="Cantidad asignada al cultivo en los datos procesados." if k != ag.AREA else "Superficie cosechada en hectáreas.")
        values[ag.AREA] = field(ag.AREA)
        st.caption("Los insumos son toneladas asignadas a este cultivo. Si cambias el área, revisa esas cantidades.")
        with st.expander("Fertilizantes", expanded=mode == "Ingreso manual"):
            for k in features:
                if k != ag.AREA and k not in PESTICIDES:
                    values[k] = field(k)
        with st.expander("Pesticidas", expanded=mode == "Ingreso manual"):
            for k in features:
                if k in PESTICIDES:
                    values[k] = field(k)
        submit = st.form_submit_button("Estimar producción", type="primary")
    if submit:
        state.pop("result", None)
        state.pop("alternatives", None)
        try:
            with st.spinner("Calculando estimación…"):
                pred, flags = ag.estimate(bundle, values, bounds, is_log)
                baseline, _ = ag.estimate(bundle, {k: float(record[k]) for k in features}, bounds, is_log)
            observed = float(record[config.TARGET_COL]) if all(values[k] == record[k] for k in features) else None
            row = ag.scenario(context, values, pred, flags, version, "Base", mode, observed=observed)
            row["baseline_predicted_t"] = baseline
            row["delta_t"] = pred - baseline
            row["delta_pct"] = 100 * (pred - baseline) / baseline if baseline else None
            state.result = (scope, row)
        except (ValueError, TypeError) as error:
            logger.info("Entradas rechazadas: %s", error)
            st.error("Revisa las doce entradas. Todas deben ser cantidades numéricas y no negativas. Un área de cero requiere insumos de cero.")


def simulate_result():
    result = state.get("result")
    if not result or result[0] != state.active_scope:
        empty("Estimación pendiente", "Selecciona una campaña, revisa los valores y pulsa «Estimar producción».")
        return
    row = result[1]
    pred = row["predicted_production_t"]
    st.metric("Producción agrícola estimada", compact(pred), help=f"Valor completo: {fmt(pred)} toneladas")
    st.caption(f"Valor completo · {fmt(pred)} t  |  {row['country']} / {row['crop']} / {row['year']}")
    baseline = row["baseline_predicted_t"]
    cols = st.columns(2)
    cols[0].metric("Estimación base", compact(baseline))
    cols[1].metric("Diferencia", compact(row["delta_t"]),
                   f"{fmt(row['delta_pct'])} %" if row["delta_pct"] is not None else None)
    real = float(state.active_record[config.TARGET_COL])
    st.caption(f"Producción histórica observada · {fmt(real)} t")
    if row[ag.AREA]:
        st.caption(f"Rendimiento derivado · {fmt(pred / row[ag.AREA])} t/ha")
    if row["warning_flags"]:
        st.warning(row["warning_flags"])
    chart(pd.DataFrame({"Escenario": ["Referencia", "Actual"], "Toneladas": [baseline, pred]}),
          "Toneladas:Q", "Escenario:N", "Estimación de referencia y escenario actual")
    with st.expander("Ver las doce entradas utilizadas"):
        inputs_table([row])
    st.caption("Las variaciones describen la respuesta del modelo. Contrasta el volumen con información de campo antes de reservar capacidad.")
    if st.button("Guardar escenario"):
        persist([row])
    st.button("Comparar esta base", on_click=navigate, args=("Comparar escenarios",))
    download(pd.DataFrame([row]), "Descargar resultado", "estimacion.csv")


def compare():
    heading("Comparar escenarios", "Cambia las condiciones de entrada y compara las estimaciones del mismo modelo.")
    result = state.get("result")
    if not result or result[1]["model_version"] != version:
        st.info("Calcula una base en el simulador para comparar alternativas.")
        return
    base = result[1]
    st.metric(f"Base · {base['country']} / {base['crop']} / {base['year']}", compact(base['predicted_production_t']))
    st.caption("El ajuste se aplica solo a las variables seleccionadas. Al cambiar el área, revisa si corresponde ajustar también los insumos.")
    alternatives = {}
    with st.form("compare"):
        fields = st.multiselect("Variables que cambian", features, default=[ag.AREA], format_func=ag.LABELS.get)
        method = st.radio("Tipo de ajuste", ["Variación porcentual", "Valor absoluto"], horizontal=True)
        for holder, name, pct in zip(st.columns(3), ["Restricción", "Expansión agrícola", "Personalizado"], [-10., 5., 10.]):
            with holder:
                st.subheader(name)
                updated = {k: base[k] for k in features}
                if method == "Variación porcentual":
                    change = st.number_input("Cambio (%)", value=pct, min_value=-100., key=name)
                    updated.update({k: base[k] * (1 + change/100) for k in fields})
                else:
                    for k in fields:
                        updated[k] = st.number_input(f"{ag.LABELS[k]} ({'ha' if k == ag.AREA else 't'})",
                                                    value=float(base[k]), min_value=0., key=name+k, format="%.6f")
                alternatives[name] = updated
        submit = st.form_submit_button("Calcular comparación", type="primary")
    if submit:
        state.pop("alternatives", None)
        comparison_base = ag.scenario({k: base[k] for k in CONTEXT}, {k: base[k] for k in features},
                                      base["predicted_production_t"], [base["warning_flags"]], version,
                                      "Base", base["input_origin"], observed=base["observed_production_t"])
        rows = [comparison_base]
        try:
            with st.spinner("Calculando alternativas…"):
                for name, values in alternatives.items():
                    pred, flags = ag.estimate(bundle, values, bounds, is_log)
                    rows.append(ag.scenario({k: base[k] for k in CONTEXT}, values, pred, flags, version,
                                            name, "Comparación", comparison_base))
            state.alternatives = rows
        except ValueError as error:
            st.error(str(error))
    rows = state.get("alternatives")
    if not rows:
        return
    st.subheader("Última comparación calculada")
    frame = pd.DataFrame(rows)
    chart(frame.rename(columns={"scenario_name": "Escenario", "predicted_production_t": "Toneladas"}),
          "Toneladas:Q", "Escenario:N", "Producción estimada por escenario")
    st.dataframe(frame[list(SUMMARY)].rename(columns=SUMMARY), hide_index=True)
    for row in rows[1:]:
        if row["warning_flags"]:
            st.warning(row["scenario_name"] + " · " + row["warning_flags"])
    if frame.delta_t.abs().max() == 0:
        st.write("Las alternativas mantienen la misma estimación. Estos cambios pueden quedar en la misma hoja del árbol.")
    else:
        idx = frame.delta_t.abs().idxmax()
        st.write(f"{frame.loc[idx,'scenario_name']} presenta la mayor diferencia con la base ({fmt(frame.loc[idx,'delta_t'])} t). Revisa la capacidad de almacenamiento y transporte para ese volumen.")
    with st.expander("Entradas y diferencias"):
        inputs_table(rows)
    if st.button("Guardar comparación"):
        persist(rows)
    download(frame, "Descargar comparación", "comparacion.csv")


def recover(row):
    state.recovered = row
    state.pop("result", None)
    state.pop("alternatives", None)
    navigate("Simulador")


def history_view():
    heading("Historial de simulaciones", "Consulta los resultados guardados y recupera sus valores de entrada.")
    frame = ag.history()
    if frame.empty:
        st.info("Los escenarios aparecerán aquí cuando confirmes que deseas guardarlos.")
        return
    days = pd.to_datetime(frame.created_at, utc=True).dt.date
    interval = st.date_input("Fechas de creación (UTC)", value=(days.min(), days.max()))
    if len(interval) == 2:
        frame = frame[days.between(*interval)]
    for holder, k, label in zip(st.columns(3), ["country", "crop_group", "crop"], ["País", "Agrupación", "Cultivo"]):
        selected = holder.multiselect(label, sorted(frame[k].unique()))
        if selected:
            frame = frame[frame[k].isin(selected)]
    if frame.empty:
        st.info("Ningún escenario coincide con los filtros.")
        return
    st.dataframe(frame[["created_at","country","year","crop","scenario_id",*SUMMARY,"model_version"]].rename(columns=SUMMARY), hide_index=True)
    download(frame, "Descargar historial filtrado", "historial.csv")
    options = frame.set_index("scenario_id")
    uid = st.selectbox("Detalle del escenario", options.index, format_func=lambda i: f"{options.loc[i,'scenario_name']} · {options.loc[i,'crop']} · {i[:8]}")
    row = frame[frame.scenario_id == uid].iloc[0].to_dict()
    inputs_table([row])
    if pd.notna(row["warning_flags"]):
        st.warning(row["warning_flags"])
    st.button("Abrir copia en el simulador", on_click=recover, args=(row,))
    download(frame[frame.scenario_id == uid], "Descargar escenario", "escenario.csv")


def home():
    heading("Planifica con una estimación de producción", "Explora una campaña, compara alternativas y conserva las decisiones que necesitas revisar.")
    st.write("AgroPredict utiliza el modelo agrícola del proyecto para estimar toneladas a partir de una superficie cosechada y cantidades de insumos asignadas al cultivo.")
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader("Crear una estimación")
        st.write("Elige una campaña histórica como punto de partida o introduce tus cantidades. Revisa el volumen estimado junto a la referencia.")
        st.button("Abrir simulador", type="primary", on_click=navigate, args=("Simulador",))
    with b:
        st.subheader("Revisar escenarios")
        st.write("Compara cambios en las entradas y consulta las simulaciones que hayas guardado.")
        st.button("Ver historial", on_click=navigate, args=("Historial",))


def model_info():
    heading("Información del modelo", "Alcance, evaluación y condiciones de uso del estimador.")
    ev = meta["evaluation"]
    cols = st.columns(3)
    cols[0].metric("Modelo seleccionado", "Árbol de decisión")
    cols[1].metric("R² · validación interna", f"{ev['r2']:.4f}".replace(".", ","))
    cols[2].metric("RMSE · validación interna", compact(ev["rmse_t"]))
    st.write(f"El R² describe qué parte de la variación de producción explicó el modelo en los {ev['rows']:,} registros de validación. El RMSE resume el tamaño del error en toneladas. Son métricas globales de evaluación.")
    st.subheader("Datos y variables")
    st.write(f"Fuente FAOSTAT · {int(clean.Year.min())}–{int(clean.Year.max())} · {', '.join(sorted(clean.Pais.unique()))}.")
    st.write("El modelo usa área cosechada en ha y once cantidades de fertilizantes y pesticidas asignadas al cultivo en t. País, año y cultivo identifican el registro de referencia.")
    with st.expander("Variables y rangos observados"):
        st.dataframe(pd.DataFrame({"Variable": [ag.LABELS[k] for k in features],
                                   "Unidad": ["ha" if k == ag.AREA else "t" for k in features],
                                   "Mínimo histórico": [bounds.loc["min", k] for k in features],
                                   "Máximo histórico": [bounds.loc["max", k] for k in features]}), hide_index=True)
    with st.expander("Importancia en el árbol"):
        st.dataframe(pd.Series(bundle["model"].feature_importances_, index=[ag.LABELS[k] for k in features], name="Importancia").sort_values(ascending=False))
    st.subheader("Cómo interpretar una estimación")
    st.write("El modelo final se ajustó con todo el histórico. La selección de variables precedió a la partición aleatoria y falta una prueba temporal independiente. Los insumos se asignaron según el área cosechada. Un cambio de entrada describe la respuesta del modelo y requiere contraste con información de campo antes de tomar una decisión logística.")
    st.caption(f"Versión del artefacto · {version[:12]}  |  Entrenamiento · {bundle['trained_at']}  |  Profundidad máxima · {bundle['model'].max_depth}")


st.sidebar.markdown("## AgroPredict")
st.sidebar.caption("Simulación agrícola")
view = st.sidebar.radio("Navegación", VIEWS, index=VIEWS.index(state.get("nav_target", "Inicio")),
                        key=f"nav_{state.get('nav_epoch', 0)}")
st.sidebar.caption("Versión local · 1.1")
try:
    bundle, version, meta = load_model(tuple(p.stat().st_mtime_ns for p in [config.MODEL_PATH, config.MODELS_DIR / "metadata.json"]))
    clean, is_log = load_history(tuple(p.stat().st_mtime_ns for p in [config.clean_dataset_path(), config.regression_dataset_path()]))
    features = list(bundle["feature_columns"])
    bounds = clean[features].agg(["min", "max"])
except Exception:
    logger.exception("No se pudo cargar el modelo o los datos históricos")
    st.error("Inferencia no disponible. Comprueba el modelo local y los dos archivos históricos procesados.")
    st.stop()
{"Inicio": home, "Simulador": simulate, "Comparar escenarios": compare,
 "Historial": history_view, "Información del modelo": model_info}[view]()
