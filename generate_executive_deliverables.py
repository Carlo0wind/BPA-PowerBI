"""Genera artefactos ejecutivos verificables a partir de los CSV y el modelo existentes."""
from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = BASE_DIR / "Outputs"
DOCS_DIR = BASE_DIR / "docs"


def fmt_millions(value: float) -> str:
    return f"{value / 1_000_000:,.2f}"


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    clean = pd.read_csv(OUTPUTS_DIR / "df_consolidado_limpiado.csv")
    pred = pd.read_csv(OUTPUTS_DIR / "predictions.csv")
    metrics = pd.read_csv(OUTPUTS_DIR / "model_metrics.csv")
    candidates = pd.read_csv(OUTPUTS_DIR / "model_candidates.csv")
    fi = pd.read_csv(OUTPUTS_DIR / "feature_importance.csv")

    country_summary = (
        clean.groupby(["Pais"], as_index=False)
        .agg(
            Produccion_Total_t=("Produccion (t)", "sum"),
            Area_Cosechada_ha=("Area Cosechada (ha)", "sum"),
            Cultivos=("Cultivo", "nunique"),
            Filas=("Pais", "size"),
        )
    )
    country_summary["Productividad_t_ha"] = (
        country_summary["Produccion_Total_t"] / country_summary["Area_Cosechada_ha"]
    )
    country_summary.to_csv(OUTPUTS_DIR / "country_summary.csv", index=False)

    annual = clean.groupby(["Pais", "Year"], as_index=False)["Produccion (t)"].sum()
    annual["YoY_pct"] = annual.groupby("Pais")["Produccion (t)"].pct_change() * 100
    annual.to_csv(OUTPUTS_DIR / "annual_country_production.csv", index=False)

    risk_rows = []
    for (country, group), group_df in clean.groupby(["Pais", "Agrupacion"]):
        annual_group = group_df.groupby("Year")["Produccion (t)"].sum()
        if len(annual_group) >= 2:
            mean = annual_group.mean()
            cv = annual_group.std(ddof=0) / mean * 100 if mean != 0 else np.nan
            yoy = annual_group.pct_change() * 100
            risk_rows.append({
                "Pais": country,
                "Agrupacion": group,
                "Anios_Observados": int(annual_group.count()),
                "Produccion_Promedio_Anual_t": float(mean),
                "Volatilidad_CV_pct": float(cv) if pd.notna(cv) else np.nan,
                "Mayor_Caida_YoY_pct": float(yoy.min()) if yoy.notna().any() else np.nan,
                "Mayor_Aumento_YoY_pct": float(yoy.max()) if yoy.notna().any() else np.nan,
            })
    risk = pd.DataFrame(risk_rows)
    risk.to_csv(OUTPUTS_DIR / "production_risk.csv", index=False)

    numerical = clean.select_dtypes(include=[np.number])
    correlations = numerical.corr(method="spearman")["Produccion (t)"].drop(
        labels=["Produccion (t)", "Rendimiento (t/ha)"], errors="ignore"
    )
    correlation_rows = (
        correlations.rename("Spearman")
        .reset_index()
        .rename(columns={"index": "Variable"})
        .sort_values("Spearman", key=lambda s: s.abs(), ascending=False)
    )
    correlation_rows.to_csv(OUTPUTS_DIR / "correlations_spearman.csv", index=False)

    holdout = metrics[metrics["Conjunto"] == "Validacion_holdout_seleccion"].iloc[0]
    selected = candidates[candidates["Seleccionado"]].iloc[0]

    top_countries = country_summary.sort_values("Produccion_Total_t", ascending=False)
    leader = top_countries.iloc[0]
    group_totals = clean.groupby("Agrupacion")["Produccion (t)"].sum().sort_values(ascending=False)
    group_leader = group_totals.index[0]

    feature_bundle = joblib.load(BASE_DIR / "models" / "model.joblib")
    feature_columns = feature_bundle["feature_columns"]
    clean_2024 = clean[clean["Year"] == 2024].copy()
    reg = pd.read_csv(OUTPUTS_DIR / "df_consolidado_regresion.csv")

    scenario_rows = []
    scenario_defs = [
        ("Base", 1.00, 1.00),
        ("Restriccion", 0.90, 0.90),
        ("Optimizacion", 1.05, 1.05),
        ("Favorable", 1.10, 1.10),
    ]
    area_col = "Area Cosechada (ha)"
    input_cols = [c for c in feature_columns if c != area_col]

    for _, row in clean_2024.iterrows():
        base_features = reg.loc[
            (clean["Pais"].to_numpy() == row["Pais"])
            & (clean["Year"].to_numpy() == row["Year"])
            & (clean["Cultivo"].to_numpy() == row["Cultivo"])
            ,
            feature_columns,
        ]
        if base_features.empty:
            continue
        base_values = base_features.iloc[0].copy()
        for scenario_name, area_factor, input_factor in scenario_defs:
            scenario_values = base_values.copy()
            scenario_values[area_col] = np.clip(
                scenario_values[area_col] * area_factor,
                reg[area_col].min(),
                reg[area_col].max(),
            )
            for c in input_cols:
                scenario_values[c] = np.clip(
                    scenario_values[c] * input_factor,
                    reg[c].min(),
                    reg[c].max(),
                )
            pred_value = float(feature_bundle["model"].predict(
                pd.DataFrame([scenario_values], columns=feature_columns)
            )[0])
            scenario_rows.append({
                "Pais": row["Pais"],
                "Cultivo": row["Cultivo"],
                "Agrupacion": row["Agrupacion"],
                "Campana": int(row["Year"]),
                "Escenario": scenario_name,
                "Tipo": "Supuesto explícito; no pronóstico",
                "Variacion_Area_pct": (area_factor - 1) * 100,
                "Variacion_Insumos_pct": (input_factor - 1) * 100,
                "Produccion_Estimada_t": pred_value,
            })

    scenarios = pd.DataFrame(scenario_rows)
    base_by_key = scenarios[scenarios["Escenario"] == "Base"].set_index(
        ["Pais", "Cultivo", "Campana"]
    )["Produccion_Estimada_t"]
    scenarios["Produccion_Base_t"] = [
        base_by_key.loc[(r["Pais"], r["Cultivo"], r["Campana"])]
        for r in scenarios.to_dict("records")
    ]
    scenarios["Delta_t"] = scenarios["Produccion_Estimada_t"] - scenarios["Produccion_Base_t"]
    scenarios["Delta_pct"] = np.where(
        scenarios["Produccion_Base_t"] != 0,
        scenarios["Delta_t"] / scenarios["Produccion_Base_t"] * 100,
        np.nan,
    )
    scenarios.to_csv(OUTPUTS_DIR / "scenario_predictions.csv", index=False)

    top_features = fi.sort_values("Ranking").head(12)
    feature_lines = "\n".join(
        f"- {int(r.Ranking)}. {r.Feature}: {r.Importancia:.4f}"
        for r in top_features.itertuples()
    )

    report = f"""# Entregables ejecutivos verificables

## Resumen ejecutivo

- Cobertura real del proyecto: {clean.shape[0]:,} registros, {clean.Pais.nunique()} países, {clean.Year.nunique()} años ({int(clean.Year.min())}–{int(clean.Year.max())}), {clean.Cultivo.nunique()} cultivos y {clean.Agrupacion.nunique()} grupos.
- Países presentes: {', '.join(sorted(clean.Pais.unique()))}.
- Esta ejecución no coincide con el universo preliminar de cinco países: el dataset limpio incluye Brasil y Estados Unidos, mientras el texto maestro enumeraba Perú, Ecuador, Colombia, México y Estados Unidos. Se utiliza el dataset como fuente de verdad.
- Producción acumulada visible en el dataset limpio: {fmt_millions(clean['Produccion (t)'].sum())} millones de toneladas.
- Área cosechada acumulada: {clean['Area Cosechada (ha)'].sum():,.0f} ha.
- Productividad ponderada acumulada: {clean['Produccion (t)'].sum() / clean['Area Cosechada (ha)'].sum():.3f} t/ha.
- Mayor volumen histórico acumulado por país: {leader['Pais']} con {fmt_millions(leader['Produccion_Total_t'])} millones de toneladas.
- Mayor volumen acumulado por grupo: {group_leader}.

## Desempeño predictivo

- Modelo seleccionado: {holdout['Modelo']}.
- Parámetros: {holdout['Parametros']}.
- Conjunto: hold-out de selección, {int(holdout['N_Registros']):,} registros.
- R²: {holdout['R2']:.4f}.
- RMSE: {holdout['RMSE']:,.0f} t.
- MAE: {holdout['MAE']:,.0f} t.
- WAPE: {holdout['WAPE_Pct']:.2f}%.
- Cumple R² ≥ 0.80: {'Sí' if holdout['R2'] >= 0.80 else 'Pendiente'}.
- Las predicciones de entrenamiento son in-sample; el modelo final se reentrenó con el 100% de los datos. La métrica honesta disponible es el hold-out.
- No hay baseline comparativo ni MAE/RMSE de referencia calculados en los artefactos disponibles.

## Factores predictivos

Spearman fue el método seleccionado por el notebook. Importancia disponible para el modelo ganador:

{feature_lines}

Importante: estas salidas representan asociación/importancia predictiva, no causalidad. Los insumos fueron estimados proporcionalmente al área cosechada.

## Riesgo operativo

Los indicadores CV y mayor caída se exportaron por país y agrupación. Son volatilidad histórica, no pérdidas observadas ni riesgos financieros de una empresa.

## Simulador

Se generó una cuadrícula precalculada para el año 2024 con escenarios Base, Restricción (-10% área e insumos), Optimización (+5%) y Favorable (+10%). Son supuestos explícitos para demostración; no representan pronósticos comerciales ni recomendaciones agronómicas.

Variables excluidas: temperatura nacional, área total y rendimiento derivado. La superficie se usa como entrada real del modelo, pero puede no estar disponible antes de la cosecha.

## Limitaciones pendientes

- Validación cronológica fuera de muestra no comprobada en el artefacto actual.
- No comparar MAE/RMSE contra baseline de último año ni regresión simple.
- No declarar intervalos predictivos calibrados.
- No vincular capacidad, compromisos, costos o ROI internos.
- Verificar si el modelo seleccionado permanece estable al reentrenar con datos nuevos.
- El universo real difiere de la descripción preliminar del brief.

## Archivos reales generados

- `Outputs/country_summary.csv`
- `Outputs/annual_country_production.csv`
- `Outputs/production_risk.csv`
- `Outputs/correlations_spearman.csv`
- `Outputs/scenario_predictions.csv`
"""
    (DOCS_DIR / "entregables_ejecutivos_verificados.md").write_text(
        report, encoding="utf-8"
    )

    with open(DOCS_DIR / "qa_ejecutivo.json", "w", encoding="utf-8") as fh:
        json.dump({
            "cobertura": {
                "filas": int(clean.shape[0]),
                "paises": int(clean.Pais.nunique()),
                "anios": int(clean.Year.nunique()),
                "cultivos": int(clean.Cultivo.nunique()),
                "grupos": int(clean.Agrupacion.nunique()),
                "anio_min": int(clean.Year.min()),
                "anio_max": int(clean.Year.max()),
                "paises_reales": sorted(clean.Pais.unique()),
            },
            "holdout": {
                "modelo": str(holdout["Modelo"]),
                "r2": float(holdout["R2"]),
                "mae_t": float(holdout["MAE"]),
                "rmse_t": float(holdout["RMSE"]),
                "wape_pct": float(holdout["WAPE_Pct"]),
                "n": int(holdout["N_Registros"]),
            },
            "granularidad_unica": {
                "pais_anio_cultivo": bool(
                    clean.duplicated(["Pais", "Year", "Cultivo"]).sum() == 0
                )
            },
            "pendientes": [
                "baseline comparativo",
                "validación cronológica",
                "capacidad y compromisos internos",
                "intervalos predictivos calibrados",
            ],
        }, fh, ensure_ascii=False, indent=2)

    print("Entregables ejecutivos generados.")


if __name__ == "__main__":
    main()
