"""AgriDecide · Predictor de producción agrícola (Streamlit).

Usa el modelo entrenado en models/model.joblib y los datasets procesados de outputs/.

Uso:
    streamlit run app_streamlit.py
"""
from __future__ import annotations

import io

import altair as alt
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from sklearn.base import clone

import config

# Tokens del design system AgriDecide (docs/design_system.md)
C = {
    "primary": "#153E35",
    "accent": "#32845B",
    "mint": "#B3CEB5",
    "canvas": "#F4F7F5",
    "surface": "#FFFFFF",
    "text": "#17342D",
    "body": "#33493F",
    "muted": "#64776E",
    "border": "#DFE7E3",
    "warning": "#D9A441",
    "warning_bg": "#FFFBF1",
    "warning_border": "#EEDDB0",
    "risk": "#C65353",
    "risk_bg": "#FFF7F7",
    "risk_border": "#EBCFCF",
    "ok_bg": "#F3F9F5",
    "ok_border": "#C5D8CB",
}
FONT = "'Segoe UI', 'Segoe UI Variable', helvetica, arial, sans-serif"

FEATURE_LABELS = {
    "Area Cosechada (ha)": "Área cosechada (ha)",
    "Diammonium phosphate (DAP)": "Fosfato diamónico · DAP",
    "Urea": "Urea",
    "Ammonium sulphate": "Sulfato de amonio",
    "Monoammonium phosphate (MAP)": "Fosfato monoamónico · MAP",
    "Ammonium nitrate (AN)": "Nitrato de amonio · AN",
    "Potassium chloride (muriate of potash) (MOP)": "Cloruro de potasio · MOP",
    "Herbicides": "Herbicidas",
    "Insecticides": "Insecticidas",
    "Potassium sulphate (sulphate of potash) (SOP)": "Sulfato de potasio · SOP",
    "Fungicides and Bactericides": "Fungicidas y bactericidas",
    "Superphosphates above 35%": "Superfosfatos > 35 %",
}
COUNTRY_LABELS = {
    "Brazil": "Brasil",
    "Colombia": "Colombia",
    "Ecuador": "Ecuador",
    "Mexico": "México",
    "Peru": "Perú",
    "United States of America": "Estados Unidos",
}
ID_COLUMNS = ["Pais", "Year", "Cultivo", "Agrupacion"]


# ---------------------------------------------------------------- utilidades
def fmt_num(value: float, decimals: int = 0) -> str:
    """Formato es-PE: miles con espacio fino, decimales con coma."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\u202f").replace(".", ",")


def fmt_t(value: float) -> str:
    if abs(value) >= 1e6:
        return f"{fmt_num(value / 1e6, 2)} Mt"
    if abs(value) >= 1e3:
        return f"{fmt_num(value / 1e3, 1)} mil t"
    return f"{fmt_num(value, 0)} t"


def fmt_pct(value: float, decimals: int = 1, signed: bool = False) -> str:
    sign = "+" if signed and value > 0 else ""
    return f"{sign}{fmt_num(value, decimals)} %"


def wape(real: pd.Series, pred: pd.Series) -> float:
    total = float(np.abs(real).sum())
    return float(np.abs(pred - real).sum() / total * 100) if total else float("nan")


# ---------------------------------------------------------------- carga
@st.cache_resource(show_spinner="Cargando modelo…")
def load_bundle() -> dict:
    return joblib.load(config.MODEL_PATH)


@st.cache_data(show_spinner="Cargando histórico…")
def load_history() -> tuple[pd.DataFrame, bool]:
    bundle = load_bundle()
    features, target = list(bundle["feature_columns"]), bundle["target_col"]
    clean = pd.read_csv(config.clean_dataset_path())
    reg = pd.read_csv(config.regression_dataset_path())
    if len(clean) != len(reg):
        raise ValueError("El dataset limpio y el de regresión no tienen las mismas filas; ejecuta predict.py --rebuild.")

    real = clean[target].to_numpy(dtype=float)
    is_log = (not np.allclose(reg[target], real)) and np.allclose(reg[target], np.log1p(real))

    hist = pd.concat([clean[ID_COLUMNS].reset_index(drop=True), reg[features].reset_index(drop=True)], axis=1)
    hist["Real_t"] = real
    raw = np.asarray(bundle["model"].predict(reg[features]), dtype=float)
    hist["Predicha_t"] = np.maximum(np.expm1(raw) if is_log else raw, 0.0)

    # El modelo desplegado se reentrenó con el 100 %; para medir error fuera de muestra se reentrena una copia
    # con los mismos hiperparámetros solo en las filas de entrenamiento y se predicen las de validación.
    hist["Conjunto"] = "Entrenamiento"
    hist["Holdout_t"] = np.nan
    val_idx = bundle.get("validation_idx")
    if val_idx is not None:
        val_idx = np.asarray(val_idx)
        es_val = np.zeros(len(hist), dtype=bool)
        es_val[val_idx] = True
        y_fit = reg[target].to_numpy(dtype=float)
        holdout_model = clone(bundle["model"]).fit(reg.loc[~es_val, features], y_fit[~es_val])
        raw_h = np.asarray(holdout_model.predict(reg.loc[es_val, features]), dtype=float)
        hist.loc[es_val, "Conjunto"] = "Validación"
        hist.loc[es_val, "Holdout_t"] = np.maximum(np.expm1(raw_h) if is_log else raw_h, 0.0)
    hist["Pais_es"] = hist["Pais"].map(COUNTRY_LABELS).fillna(hist["Pais"])
    return hist, bool(is_log)


@st.cache_data
def load_metrics() -> tuple[pd.Series | None, pd.DataFrame]:
    metrics = pd.read_csv(config.METRICS_PATH) if config.METRICS_PATH.exists() else pd.DataFrame()
    holdout = None
    if not metrics.empty:
        sub = metrics[metrics["Conjunto"] == "Validacion_holdout_seleccion"]
        holdout = sub.iloc[0] if not sub.empty else None
    fi = pd.read_csv(config.FEATURE_IMPORTANCE_PATH) if config.FEATURE_IMPORTANCE_PATH.exists() else pd.DataFrame()
    return holdout, fi


def predict_frame(bundle: dict, X: pd.DataFrame, is_log: bool) -> np.ndarray:
    raw = np.asarray(bundle["model"].predict(X[bundle["feature_columns"]]), dtype=float)
    return np.maximum(np.expm1(raw) if is_log else raw, 0.0)


def predict_batch(bundle: dict, df: pd.DataFrame, is_log: bool) -> pd.DataFrame:
    """Predice las filas válidas; las inválidas quedan sin predicción y marcadas en 'Estado'."""
    features = list(bundle["feature_columns"])
    faltan = [f for f in features if f not in df.columns]
    if faltan:
        raise ValueError("Faltan columnas requeridas: " + ", ".join(faltan))

    X = df[features].apply(pd.to_numeric, errors="coerce")
    invalidas = X.isna().any(axis=1) | (X < 0).any(axis=1)
    if invalidas.all():
        raise ValueError("Ninguna fila es válida: revisa que las 12 variables sean números ≥ 0.")

    resultado = df.copy()
    resultado["Produccion_Predicha_t"] = np.nan
    resultado.loc[~invalidas, "Produccion_Predicha_t"] = predict_frame(bundle, X[~invalidas], is_log)
    resultado["Estado"] = np.where(invalidas, "Fila inválida (vacíos, texto o negativos)", "OK")
    primeras = ["Produccion_Predicha_t", "Estado"]
    return resultado[primeras + [c for c in resultado.columns if c not in primeras]]


def validation_wape_by_country(hist: pd.DataFrame) -> pd.DataFrame:
    val = hist[hist["Conjunto"] == "Validación"]
    rows = [
        {"Pais": pais, "País": COUNTRY_LABELS.get(pais, pais), "WAPE": wape(g["Real_t"], g["Holdout_t"]), "N": len(g)}
        for pais, g in val.groupby("Pais")
    ]
    return pd.DataFrame(rows).sort_values("WAPE")


def reliability(wape_value: float) -> tuple[str, str]:
    if np.isnan(wape_value):
        return "Sin dato de validación", "warn"
    if wape_value <= 25:
        return "Confiable", "ok"
    if wape_value <= 50:
        return "Referencial", "warn"
    return "Baja confianza", "risk"


# ---------------------------------------------------------------- UI
def inject_css():
    st.markdown(
        f"""
<style>
html, body, [class*="css"], .stApp, .stMarkdown, button, input, select, textarea, label {{ font-family: {FONT} !important; }}
.stApp {{ background: {C['canvas']}; }}
h1, h2, h3, h4 {{ font-family: {FONT} !important; color: {C['text']}; letter-spacing: -0.01em; }}
[data-testid="stSidebar"] {{ background: {C['primary']}; }}
[data-testid="stSidebar"] * {{ color: #EAF2EE !important; }}
[data-testid="stSidebar"] [data-baseweb="select"] * {{ color: {C['text']} !important; }}
.ad-hero {{ background: {C['primary']}; border-radius: 14px; padding: 22px 26px; color: #fff; margin-bottom: 18px; }}
.ad-hero .kicker {{ font-size: 12px; letter-spacing: .12em; text-transform: uppercase; color: {C['mint']}; font-weight: 600; }}
.ad-hero h1 {{ color: #fff !important; font-size: 28px; font-weight: 600; margin: 4px 0 6px; padding: 0; }}
.ad-hero p {{ color: #D6E4DD; font-size: 14.5px; margin: 0; max-width: 900px; }}
.ad-card {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 12px; padding: 16px 18px; height: 100%; min-height: 116px; }}
.ad-card .lbl {{ font-size: 12px; font-weight: 600; color: {C['muted']}; text-transform: uppercase; letter-spacing: .06em; }}
.ad-card .val {{ font-size: 28px; font-weight: 600; color: {C['text']}; margin-top: 4px; line-height: 1.15; }}
.ad-card .sub {{ font-size: 13px; color: {C['body']}; margin-top: 4px; }}
.ad-card.hero {{ background: {C['primary']}; border-color: {C['primary']}; }}
.ad-card.hero .lbl {{ color: {C['mint']}; }}
.ad-card.hero .val {{ color: #fff; font-size: 34px; }}
.ad-card.hero .sub {{ color: #D6E4DD; }}
.ad-note {{ border-radius: 10px; padding: 12px 14px; font-size: 14px; color: {C['body']}; margin: 6px 0 10px; border: 1px solid; }}
.ad-note b {{ color: {C['text']}; }}
.ad-note.ok {{ background: {C['ok_bg']}; border-color: {C['ok_border']}; }}
.ad-note.warn {{ background: {C['warning_bg']}; border-color: {C['warning_border']}; }}
.ad-note.risk {{ background: {C['risk_bg']}; border-color: {C['risk_border']}; }}
.ad-pill {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
.ad-pill.ok {{ background: {C['ok_bg']}; color: {C['accent']}; border: 1px solid {C['ok_border']}; }}
.ad-pill.warn {{ background: {C['warning_bg']}; color: #9A6F16; border: 1px solid {C['warning_border']}; }}
.ad-pill.risk {{ background: {C['risk_bg']}; color: {C['risk']}; border: 1px solid {C['risk_border']}; }}
.ad-section {{ font-size: 13px; font-weight: 600; color: {C['accent']}; text-transform: uppercase; letter-spacing: .08em; margin: 18px 0 2px; }}
.ad-source {{ font-size: 12px; color: {C['muted']}; margin-top: 18px; border-top: 1px solid {C['border']}; padding-top: 8px; }}
.stTabs [data-baseweb="tab"] {{ font-weight: 600; }}
.stTabs [aria-selected="true"] {{ color: {C['primary']} !important; }}
</style>
""",
        unsafe_allow_html=True,
    )


def card(label: str, value: str, sub: str = "", hero: bool = False):
    st.markdown(
        f'<div class="ad-card{" hero" if hero else ""}"><div class="lbl">{label}</div>'
        f'<div class="val">{value}</div><div class="sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


def note(html: str, tone: str = "warn"):
    st.markdown(f'<div class="ad-note {tone}">{html}</div>', unsafe_allow_html=True)


def section(title: str):
    st.markdown(f'<div class="ad-section">{title}</div>', unsafe_allow_html=True)


def chart_theme(chart: alt.Chart) -> alt.Chart:
    return (
        chart.configure(font="Segoe UI")
        .configure_axis(labelColor=C["muted"], titleColor=C["body"], gridColor="#E6ECE8", domainColor=C["border"], labelFontSize=12, titleFontSize=12)
        .configure_legend(labelColor=C["body"], titleColor=C["body"], orient="top", labelFontSize=12)
        .configure_view(strokeOpacity=0)
    )


# ---------------------------------------------------------------- pestañas
def tab_individual(bundle, hist, is_log, wape_country):
    features = list(bundle["feature_columns"])
    left, right = st.columns([1, 1.35], gap="large")

    with left:
        section("1 · Caso de referencia")
        paises = sorted(hist["Pais"].unique(), key=lambda p: COUNTRY_LABELS.get(p, p))
        pais = st.selectbox("País", paises, format_func=lambda p: COUNTRY_LABELS.get(p, p))
        h_pais = hist[hist["Pais"] == pais]
        cultivos = h_pais.groupby("Cultivo")["Real_t"].sum().sort_values(ascending=False).index.tolist()
        cultivo = st.selectbox("Cultivo (ordenado por volumen histórico)", cultivos)
        h_serie = h_pais[h_pais["Cultivo"] == cultivo].sort_values("Year")
        anios = h_serie["Year"].astype(int).tolist()
        anio = st.selectbox("Año base", anios[::-1])
        base = h_serie[h_serie["Year"] == anio].iloc[0]

        section("2 · Escenario")
        escala = st.slider(
            "Ajuste uniforme de área e insumos (%)", -20, 20, 0, 1,
            help="Multiplica las 12 variables del año base por el mismo factor.",
        )
        editar = st.toggle("Editar variables una por una", value=False)
        valores = {f: float(base[f]) * (1 + escala / 100) for f in features}
        if editar:
            cols = st.columns(2)
            for i, f in enumerate(features):
                with cols[i % 2]:
                    valores[f] = st.number_input(
                        FEATURE_LABELS.get(f, f) + (" (t)" if f != "Area Cosechada (ha)" else ""),
                        min_value=0.0, value=round(valores[f], 2), step=max(1.0, round(valores[f] * 0.05, 0)),
                        format="%.2f", key=f"in_{f}",
                    )

    X = pd.DataFrame([valores], columns=features)
    pred = float(predict_frame(bundle, X, is_log)[0])
    real = float(base["Real_t"])
    pred_base = float(base["Predicha_t"])
    es_base = escala == 0 and np.allclose(X.iloc[0].to_numpy(), base[features].to_numpy(dtype=float))

    row_w = wape_country[wape_country["Pais"] == pais]
    w_pais = float(row_w["WAPE"].iloc[0]) if not row_w.empty else float("nan")
    nivel, tono = reliability(w_pais)

    with right:
        section("3 · Resultado")
        c1, c2 = st.columns(2)
        with c1:
            card("Producción predicha", fmt_t(pred), f"{COUNTRY_LABELS.get(pais, pais)} · {cultivo} · {anio}", hero=True)
        with c2:
            if es_base:
                dev = (pred - real) / real * 100 if real else float("nan")
                card("Producción real registrada", fmt_t(real), f"Ajuste vs. real: {fmt_pct(dev, signed=True)}")
            else:
                delta = (pred - pred_base) / pred_base * 100 if pred_base else float("nan")
                card("Cambio vs. predicción base", fmt_pct(delta, signed=True), f"Base {fmt_t(pred_base)} · real {fmt_t(real)}")

        st.markdown(
            f'<div style="margin:12px 0 4px;">Confiabilidad para {COUNTRY_LABELS.get(pais, pais)}: '
            f'<span class="ad-pill {tono}">{nivel} · WAPE validación {fmt_pct(w_pais)}</span></div>',
            unsafe_allow_html=True,
        )
        if base["Conjunto"] == "Validación":
            dev_h = (base["Holdout_t"] - real) / real * 100 if real else float("nan")
            note(
                f"<b>Prueba fuera de muestra disponible:</b> este registro quedó en el 20 % de validación. Un modelo entrenado "
                f"sin él predijo {fmt_t(float(base['Holdout_t']))} ({fmt_pct(dev_h, signed=True)} vs. real). "
                "El modelo desplegado sí lo vio, porque se reentrenó con todo el histórico.",
                "ok",
            )
        else:
            note(
                "El modelo desplegado se reentrenó con <b>todo el histórico</b>, así que la cercanía al real en años pasados es "
                "ajuste, no evidencia de precisión. El error esperado en datos nuevos es el WAPE de validación del país.",
                "warn",
            )

        h_cultivo = hist[hist["Cultivo"] == cultivo]
        fuera = [
            FEATURE_LABELS.get(f, f) for f in features
            if not (h_cultivo[f].min() <= valores[f] <= h_cultivo[f].max())
        ]
        if fuera:
            note(
                "<b>Fuera del rango histórico del cultivo:</b> " + ", ".join(fuera)
                + ". Un árbol de decisión no extrapola: por encima del máximo devuelve el mismo valor que en el extremo.",
                "risk",
            )

        section("Serie histórica · real vs. ajuste del modelo desplegado")
        serie = h_serie.melt(id_vars=["Year", "Conjunto"], value_vars=["Real_t", "Predicha_t"], var_name="Serie", value_name="t")
        serie["Serie"] = serie["Serie"].map({"Real_t": "Real", "Predicha_t": "Predicha"})
        serie["Mt"] = serie["t"] / 1e6
        color = alt.Scale(domain=["Real", "Predicha"], range=[C["primary"], C["warning"]])
        lines = alt.Chart(serie).mark_line(strokeWidth=2.5).encode(
            x=alt.X("Year:O", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True)),
            y=alt.Y("Mt:Q", title="Millones de t"),
            color=alt.Color("Serie:N", scale=color, title=None),
            strokeDash=alt.condition(alt.datum.Serie == "Predicha", alt.value([5, 3]), alt.value([1, 0])),
        )
        pts = alt.Chart(serie[serie["Serie"] == "Real"]).mark_point(filled=True, size=55).encode(
            x="Year:O", y="Mt:Q",
            shape=alt.Shape("Conjunto:N", title=None, scale=alt.Scale(domain=["Entrenamiento", "Validación"], range=["circle", "diamond"])),
            color=alt.value(C["primary"]),
            tooltip=[alt.Tooltip("Year:O", title="Año"), alt.Tooltip("Mt:Q", title="Real (Mt)", format=",.3f"), alt.Tooltip("Conjunto:N")],
        )
        st.altair_chart(chart_theme((lines + pts).properties(height=260)), width="stretch")

    section("Sensibilidad del escenario · ¿qué pasa si muevo área e insumos?")
    pasos = np.arange(-20, 21, 2)
    base_vec = base[features].to_numpy(dtype=float)
    Xs = pd.DataFrame([base_vec * (1 + p / 100) for p in pasos], columns=features)
    sens = pd.DataFrame({"Ajuste": pasos, "Mt": predict_frame(bundle, Xs, is_log) / 1e6})
    sens_chart = alt.Chart(sens).mark_line(
        point=alt.OverlayMarkDef(color=C["accent"], size=40), color=C["accent"], strokeWidth=2.5, interpolate="step-after",
    ).encode(
        x=alt.X("Ajuste:Q", title="Ajuste uniforme de área e insumos (%)"),
        y=alt.Y("Mt:Q", title="Producción predicha (Mt)", scale=alt.Scale(zero=False)),
        tooltip=[alt.Tooltip("Ajuste:Q", title="Ajuste %"), alt.Tooltip("Mt:Q", title="Predicha (Mt)", format=",.3f")],
    )
    regla = alt.Chart(pd.DataFrame({"x": [escala]})).mark_rule(color=C["warning"], strokeWidth=2).encode(x="x:Q")
    st.altair_chart(chart_theme((sens_chart + regla).properties(height=230)), width="stretch")
    diffs = np.diff(sens["Mt"].to_numpy())
    no_monotono = (diffs > 1e-9).any() and (diffs < -1e-9).any()
    planos = int((np.abs(diffs) <= 1e-9).sum())
    if no_monotono:
        note(
            "<b>Respuesta no monótona:</b> para este caso, aumentar área e insumos puede bajar la predicción. "
            "Es un efecto de los cortes del árbol, no una relación agronómica. Usa el escenario como referencia, no como simulador.",
            "risk",
        )
    elif planos:
        note(
            f"<b>Respuesta escalonada:</b> en {planos} de {len(diffs)} tramos la predicción no cambia. "
            "El árbol agrupa casos parecidos en la misma hoja y solo cambia al cruzar un umbral.",
            "warn",
        )
    else:
        note("La predicción responde en la misma dirección que el ajuste en todo el rango probado.", "ok")


def tab_lote(bundle, hist, is_log):
    features = list(bundle["feature_columns"])
    section("Predicción por lote")
    st.markdown(
        "Sube un CSV con las **12 variables del modelo** (mismos nombres de columna). "
        "Las columnas adicionales (por ejemplo, `Pais`, `Cultivo`, `Year`) se conservan en el resultado."
    )
    plantilla = hist[hist["Year"] == hist["Year"].max()].nlargest(10, "Real_t")[["Pais", "Year", "Cultivo"] + features]
    st.download_button(
        "Descargar plantilla CSV (10 casos reales de " + str(int(hist["Year"].max())) + ")",
        plantilla.to_csv(index=False).encode("utf-8-sig"),
        file_name="plantilla_prediccion.csv", mime="text/csv",
    )
    archivo = st.file_uploader("Archivo CSV", type=["csv"])
    if archivo is None:
        return

    try:
        df = pd.read_csv(io.BytesIO(archivo.getvalue()), sep=None, engine="python", encoding="utf-8-sig")
    except Exception as exc:  # noqa: BLE001 - se muestra al usuario
        note(f"<b>No se pudo leer el archivo:</b> {exc}", "risk")
        return

    try:
        resultado = predict_batch(bundle, df, is_log)
    except ValueError as exc:
        note(f"<b>{exc}</b>", "risk")
        return
    invalidas = resultado["Estado"] != "OK"

    c1, c2, c3 = st.columns(3)
    with c1:
        card("Filas procesadas", fmt_num(int((~invalidas).sum())), f"de {fmt_num(len(df))} en el archivo")
    with c2:
        card("Producción predicha total", fmt_t(float(resultado["Produccion_Predicha_t"].sum())))
    with c3:
        card("Filas inválidas", fmt_num(int(invalidas.sum())), "No se predicen; revisa la columna Estado")
    st.dataframe(resultado, width="stretch", hide_index=True)
    st.download_button(
        "Descargar resultados", resultado.to_csv(index=False).encode("utf-8-sig"),
        file_name="predicciones_lote.csv", mime="text/csv", type="primary",
    )


def tab_modelo(bundle, hist, holdout, fi, wape_country):
    section("Desempeño en validación (20 % hold-out, datos no vistos)")
    c1, c2, c3, c4 = st.columns(4)
    if holdout is not None:
        with c1:
            card("R²", fmt_num(float(holdout["R2"]), 3), "Varianza explicada")
        with c2:
            card("WAPE", fmt_pct(float(holdout["WAPE_Pct"])), "Error sobre el volumen real")
        with c3:
            card("MAE", fmt_t(float(holdout["MAE"])), "Error medio por registro")
        with c4:
            card("Registros de validación", fmt_num(int(holdout["N_Registros"])), f"de {fmt_num(len(hist))} totales")
    else:
        note("No se encontró outputs/model_metrics.csv; ejecuta train.py.", "risk")

    note(
        "<b>Cómo leerlo:</b> el R² alto lo sostienen los cultivos de gran volumen (caña, maíz, soya) de Brasil y EE. UU. "
        "En países y cultivos pequeños el error relativo es mucho mayor; por eso la confiabilidad se informa por país.",
        "warn",
    )

    left, right = st.columns(2, gap="large")
    with left:
        section("WAPE de validación por país")
        wc = wape_country.copy()
        wc["Nivel"] = wc["WAPE"].apply(lambda w: reliability(w)[0])
        bars = alt.Chart(wc).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("País:N", sort="x", title=None, axis=alt.Axis(labelLimit=200, labelOverlap=False)),
            x=alt.X("WAPE:Q", title="WAPE (%)"),
            color=alt.Color("Nivel:N", title=None, scale=alt.Scale(
                domain=["Confiable", "Referencial", "Baja confianza"], range=[C["accent"], C["warning"], C["risk"]])),
            tooltip=["País", alt.Tooltip("WAPE:Q", format=".1f"), alt.Tooltip("N:Q", title="Registros")],
        )
        st.altair_chart(chart_theme(bars.properties(height=300)), width="stretch")
        st.caption("Umbrales: ≤ 25 % confiable · 25–50 % referencial · > 50 % baja confianza.")
    with right:
        section("Importancia de variables")
        if not fi.empty:
            fi2 = fi.head(8).assign(Variable=lambda d: d["Feature"].map(FEATURE_LABELS).fillna(d["Feature"]), Pct=lambda d: d["Importancia"] * 100)
            bars = alt.Chart(fi2).mark_bar(color=C["primary"], cornerRadiusEnd=4).encode(
                y=alt.Y("Variable:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
                x=alt.X("Pct:Q", title="Importancia (%)"),
                tooltip=["Variable", alt.Tooltip("Pct:Q", format=".1f", title="%")],
            )
            st.altair_chart(chart_theme(bars.properties(height=300)), width="stretch")
            st.caption("Fosfato monoamónico, insecticidas y área cosechada concentran el 90 % de las decisiones del árbol.")

    section("Ficha técnica")
    params = bundle.get("params", {})
    st.markdown(
        f"""
| Elemento | Valor |
|---|---|
| Algoritmo | {bundle.get('model_name', '—')} |
| Profundidad máxima | {params.get('max_depth', '—')} |
| Variable objetivo | Producción (t) |
| Variables de entrada | {len(bundle['feature_columns'])} (área cosechada, 8 fertilizantes, 3 pesticidas) |
| Cobertura | {hist['Pais'].nunique()} países · {hist['Cultivo'].nunique()} cultivos · {int(hist['Year'].min())}–{int(hist['Year'].max())} |
| Entrenado | {bundle.get('trained_at', '—')} |
"""
    )


def tab_limites():
    section("Antes de usar una predicción")
    note(
        "<b>1 · El área cosechada se conoce después de la cosecha.</b> El modelo sirve para estimar o auditar la producción "
        "de una campaña con área ya medida; para pronosticar antes de sembrar hay que usar área sembrada o proyectada.",
        "warn",
    )
    note(
        "<b>2 · Los insumos son estimaciones.</b> FAOSTAT publica fertilizantes y pesticidas por país; el proyecto los repartió "
        "entre cultivos en proporción al área. Cambiar un insumo sin cambiar el área no refleja una práctica real del cultivo.",
        "warn",
    )
    note(
        "<b>3 · No es un simulador de decisiones.</b> En los escenarios de 2024 (445 combinaciones país-cultivo), "
        "+5 % de área e insumos subió la producción total 14,2 %, pero +10 % la bajó 37,3 %. Solo entre 22 % y 35 % de las "
        "combinaciones cambian. Es el comportamiento escalonado del árbol.",
        "risk",
    )
    note(
        "<b>4 · La validación fue aleatoria, no temporal.</b> El hold-out mezcla años; todavía no se ha probado prediciendo "
        "un año futuro completo ni contra una línea base (por ejemplo, la producción del año anterior).",
        "warn",
    )
    note(
        "<b>5 · El clima no está en el modelo.</b> El cambio de temperatura tuvo correlación baja (ρ = 0,08) y se excluyó; "
        "años con eventos climáticos extremos pueden quedar mal estimados.",
        "warn",
    )
    section("Uso recomendado")
    note(
        "Usa la predicción como <b>referencia de volumen</b> para Brasil (WAPE 16,8 %) y, con cautela, México y EE. UU. "
        "(31–35 %). En Colombia, Perú y Ecuador (WAPE ≥ 90 %) úsala solo para comparar órdenes de magnitud.",
        "ok",
    )


# ---------------------------------------------------------------- main
def main():
    st.set_page_config(page_title="AgriDecide · Predictor ML", page_icon="🌾", layout="wide")
    inject_css()

    try:
        bundle = load_bundle()
        hist, is_log = load_history()
    except FileNotFoundError as exc:
        st.error(f"No se encontró un archivo necesario: {exc}. Ejecuta `python train.py` y `python predict.py`.")
        st.stop()
    holdout, fi = load_metrics()
    wape_country = validation_wape_by_country(hist)

    with st.sidebar:
        logo = config.BASE_DIR / "assets" / "logo_upc.png"
        if logo.exists():
            st.image(str(logo), width=150)
        st.markdown("### AgriDecide")
        st.markdown("Predictor de producción agrícola · BPA (SI709) · UPC Grupo 1")
        st.markdown("---")
        st.markdown(f"**Modelo:** {bundle.get('model_name', '—')}")
        if holdout is not None:
            st.markdown(f"**R² validación:** {fmt_num(float(holdout['R2']), 3)}")
            st.markdown(f"**WAPE validación:** {fmt_pct(float(holdout['WAPE_Pct']))}")
        st.markdown(f"**Entrenado:** {bundle.get('trained_at', '—')}")

    st.markdown(
        """
<div class="ad-hero">
  <div class="kicker">AgriDecide · Predictor ML</div>
  <h1>¿Cuánto debería producir este cultivo?</h1>
  <p>Estima la producción en toneladas a partir del área cosechada y los insumos, compárala con lo real
  y revisa qué tan confiable es el modelo en cada país antes de usar el número.</p>
</div>
""",
        unsafe_allow_html=True,
    )

    t1, t2, t3, t4 = st.tabs(["Predicción individual", "Predicción por lote", "Desempeño del modelo", "Límites de uso"])
    with t1:
        tab_individual(bundle, hist, is_log, wape_country)
    with t2:
        tab_lote(bundle, hist, is_log)
    with t3:
        tab_modelo(bundle, hist, holdout, fi, wape_country)
    with t4:
        tab_limites()

    st.markdown(
        '<div class="ad-source">Fuente: FAOSTAT 2002–2024 (6 países, 92 cultivos) · modelo models/model.joblib · '
        "métricas outputs/model_metrics.csv · WAPE por país: copia del modelo reentrenada sin el 20 % de validación.</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
