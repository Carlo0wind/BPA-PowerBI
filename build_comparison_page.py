"""Add notebook-grounded comparison to AgriDecision without rebuilding other pages."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
from pathlib import Path

import build_powerbi_report as br
from create_powerbi_v2 import C, normalize_fonts


ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "BPA_PowerBI_V2" / "powerbi" / "BPA_AgriDecision.Report"
MODEL = ROOT / "BPA_PowerBI_V2" / "powerbi" / "BPA_AgriDecision.SemanticModel" / "definition"
DATA = ROOT / "Outputs" / "comparison_experiments.csv"
PAGE = "v5_comparison"
FACT = "Fact_Comparacion"
FIELDS = [
    "Experimento", "Modelo", "Etiqueta", "Familia", "Variante", "Target",
    "Version", "R2", "RMSE", "Finalista", "Seleccionado", "Serie",
    "Estado", "Parametros", "Fuente",
]
TRANSFORMS = {"linear": "Original", "log": "Log", "sqrt": "Raíz", "yeo-johnson": "Yeo-Johnson"}
WINNER_FAMILY = "Árbol de Decisión"
REMOVED_TABLES = ["Param_Comparacion_Alcance", "Param_Comparacion_Limite", "Param_Comparacion_Mapa"]


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, value: dict) -> None:
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def classify(name: str) -> dict[str, str]:
    if name.startswith("StandardLinearModel"):
        family = variant = "Lineal"
        params = "OLS; StandardScaler; target invertido antes de evaluar"
    elif name.startswith("AdvancedRegressionModel"):
        family = "Polinómica"
        degree = re.search(r"degree=(\d+)", name)
        if degree is None:
            raise ValueError(f"Polynomial degree missing: {name}")
        variant = f"Polinómica G{degree[1]}"
        params = f"OLS; grado={degree[1]}; StandardScaler; target invertido"
    elif name.startswith("DecisionTreeRegressor"):
        family = variant = WINNER_FAMILY
        params = "max_depth=10; random_state=42"
    elif name.startswith("RandomForestRegressor"):
        family = variant = "Random Forest"
        params = "n_estimators=150; max_depth=10; random_state=42"
    elif name.startswith("XGBoostRegressor"):
        family = variant = "XGBoost"
        params = "n_estimators=150; max_depth=6; learning_rate=0.1; random_state=42"
    else:
        raise ValueError(f"Unclassified model: {name}")
    match = re.search(r"transformation=([a-z-]+)", name)
    target = TRANSFORMS[match[1]] if match else "Original"
    version = "Optimizado" if "(Tuned)" in name else "Base"
    if version == "Optimizado":
        params = "Mejores hiperparametros no publicados en esta salida; RandomizedSearchCV: 10 configuraciones x 5 folds"
    return {
        "Familia": family, "Variante": variant, "Target": target,
        "Version": version, "Parametros": params,
        "Etiqueta": f"{variant} | {target} | {version}",
    }


def extract_output(path: Path) -> list[dict[str, str]]:
    """Use the untruncated stdout table, never the abbreviated HTML/plain table."""
    outputs = json.loads(path.read_text(encoding="utf-8"))
    streams = [
        item["data"]
        for output in outputs for item in output.get("outputItems", [])
        if item.get("mimeType") == "application/vnd.code.notebook.stdout"
    ]
    tables = [text for text in streams if "name" in text and "rmse" in text and ">>> Modelo Ganador" in text]
    if len(tables) != 1:
        raise ValueError("Expected one complete model-selection stdout table.")
    text = tables[0]
    source = f"Notebook_v2; salida compartida SHA256={hashlib.sha256(path.read_bytes()).hexdigest()}; R2 4 decimales; RMSE 2 decimales"
    rows = []
    pattern = re.compile(r"^\s*(\d+)\s+(.+?)\s+(-?\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(Invalido|Válido \[0.78, 0.95\])\s*$", re.MULTILINE)
    for match in pattern.finditer(text):
        index, name, r2, rmse, status = match.groups()
        if not all(math.isfinite(float(v)) for v in (r2, rmse)):
            raise ValueError(f"Non-finite metric: {name}")
        rows.append({
            "Experimento": f"E{int(index) + 1:02}", "Modelo": name,
            **classify(name), "R2": r2, "RMSE": rmse,
            "Finalista": str(status.startswith("Válido")).lower(),
            "Seleccionado": "false", "Estado": "Con resultado",
            "Fuente": source,
        })
    printed_indices = [int(index) for index in re.findall(r"^\s*(\d+)\s+\S", text, re.MULTILINE)]
    if not rows or printed_indices != list(range(len(rows))):
        raise ValueError("Incomplete experiment table; refusing to silently drop rows.")
    valid = [row for row in rows if row["Finalista"] == "true"]
    if not valid:
        raise ValueError("Cannot establish the selected model without valid candidates.")
    winner = max(valid, key=lambda row: float(row["R2"]))
    winner["Seleccionado"] = "true"
    if winner["Familia"] != WINNER_FAMILY or winner["Version"] != "Base":
        raise ValueError("Winner conflicts with the published selection; review before generating.")
    for match in re.finditer(r"Error evaluando (.+?): (.+)", text):
        name, error = match.groups()
        rows.append({
            "Experimento": f"E{len(rows) + 1:02}", "Modelo": name,
            **classify(name), "R2": "", "RMSE": "",
            "Finalista": "false", "Seleccionado": "false",
            "Estado": f"Fallo: {error}", "Fuente": source,
        })
    for row in rows:
        row["Serie"] = row["Familia"] + (" | elegido" if row["Seleccionado"] == "true" else "")
    return rows


def save_results(rows: list[dict[str, str]]) -> None:
    DATA.parent.mkdir(parents=True, exist_ok=True)
    with DATA.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def column(name: str, kind: str = "string", hidden: bool = False) -> str:
    fmt = "\n\t\tformatString: 0.0000" if name == "R2" else (
        "\n\t\tformatString: #,0.00" if name == "RMSE" else ""
    )
    return (
        f"\tcolumn {name}\n\t\tdataType: {kind}"
        + ("\n\t\tisHidden" if hidden else "") + fmt
        + f"\n\t\tsummarizeBy: none\n\t\tsourceColumn: {name}\n"
    )


def measure(name: str, expression: str, fmt: str, description: str) -> str:
    expression = expression.strip()
    lines = "\n".join("\t\t\t" + line for line in expression.splitlines())
    return (
        f"\t/// {description}\n\tmeasure '{name}' = ```\n{lines}\n\t\t\t```\n"
        f"\t\tformatString: {fmt}\n\t\tdisplayFolder: 05_Comparacion\n"
    )


def import_table(name: str, cols: list[str], expression: str) -> None:
    text = f"table {name}\n\n"
    for col in cols:
        text += column(col) + "\n"
    text += f"\tpartition {name} = m\n\t\tmode: import\n\t\tsource = {expression}\n"
    write_text(MODEL / "tables" / f"{name}.tmdl", text)


def build_model() -> None:
    text = "/// Una fila por configuracion intentada en la salida maestra; nunca por fold o iteracion de tuning.\ntable Fact_Comparacion\n\n"
    for field in FIELDS:
        kind = "double" if field in ("R2", "RMSE") else (
            "boolean" if field in ("Finalista", "Seleccionado") else "string"
        )
        text += column(field, kind, field in ("Experimento", "Finalista", "Seleccionado", "Serie")) + "\n"
    specs = [
        ("Comp R2", "MAX ( 'Fact_Comparacion'[R2] )", "0.0000", "R2 del hold-out aleatorio de seleccion; maximo en una celda con varias configuraciones."),
        ("Comp RMSE", "MIN ( 'Fact_Comparacion'[RMSE] )", "#,0.00", "RMSE del mismo hold-out en toneladas originales; minimo en celdas multiples."),
        ("Comp Metrica", 'SELECTEDVALUE ( \'Param_Comparacion_Metrica\'[Valor], "R2" )', "@", "Metrica seleccionada; solo se ofrecen las publicadas bajo el mismo protocolo."),
        ("Comp Valor", 'SWITCH ( [Comp Metrica], "R2", [Comp R2], "RMSE (t)", [Comp RMSE] )', "#,0.0000", "Valor numerico de la metrica elegida, sin recortar R2 negativos."),
        ("Comp Intentos", "CALCULATE ( COUNTROWS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ), REMOVEFILTERS ( 'Dim_Comparacion_Target' ) )", "0", "Configuraciones intentadas, incluidos fallos; no cuenta folds."),
        ("Comp Experimentos", "CALCULATE ( COUNT ( 'Fact_Comparacion'[R2] ), REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ), REMOVEFILTERS ( 'Dim_Comparacion_Target' ) )", "0", "Configuraciones con metricas publicadas; mantiene visible el universo al explorar."),
        ("Comp Familias", "CALCULATE ( DISTINCTCOUNT ( 'Fact_Comparacion'[Familia] ), REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ), REMOVEFILTERS ( 'Dim_Comparacion_Target' ) )", "0", "Familias distintas, sin confundir grados ni versiones con algoritmos nuevos."),
        ("Comp Finalistas", "CALCULATE ( DISTINCTCOUNT ( 'Fact_Comparacion'[Familia] ), REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ), REMOVEFILTERS ( 'Dim_Comparacion_Target' ), 'Fact_Comparacion'[Finalista] = TRUE () )", "0", "Familias con alguna configuracion dentro del rango del notebook [0.78, 0.95]."),
        ("Comp Config Finalistas", "CALCULATE ( COUNTROWS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ), REMOVEFILTERS ( 'Dim_Comparacion_Target' ), 'Fact_Comparacion'[Finalista] = TRUE () )", "0", "Modelos con R2 dentro del rango valido del notebook [0.78, 0.95], diferente de la meta empresarial 0.80."),
        ("Comp Descartados", "[Comp Experimentos] - [Comp Config Finalistas]", "0", "Modelos con metricas cuyo R2 quedo fuera del rango valido [0.78, 0.95]; no incluye el fallo sin metricas."),
        ("Comp Optimizadas", "CALCULATE ( COUNTROWS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ), REMOVEFILTERS ( 'Dim_Comparacion_Target' ), 'Fact_Comparacion'[Version] = \"Optimizado\" )", "0", "Configuraciones finales optimizadas; excluye ajustes internos de busqueda."),
        ("Comp Mejor R2", "CALCULATE ( [Comp R2], REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ), REMOVEFILTERS ( 'Dim_Comparacion_Target' ) )", "0.0000", "Mejor R2 publicado en el protocolo comparable de la salida maestra."),
        ("Comp Elegido", """CALCULATE (
    SELECTEDVALUE ( 'Fact_Comparacion'[Variante] ) & " | " & SELECTEDVALUE ( 'Fact_Comparacion'[Version] ),
    REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ),
    REMOVEFILTERS ( 'Dim_Comparacion_Target' ), 'Fact_Comparacion'[Seleccionado] = TRUE ()
)""", "@", "Modelo seleccionado por el notebook; permanece visible aun al filtrar otras alternativas."),
        ("Comp Ganador RMSE", "CALCULATE ( [Comp RMSE], REMOVEFILTERS ( 'Fact_Comparacion' ), REMOVEFILTERS ( 'Dim_Comparacion_Variante' ), REMOVEFILTERS ( 'Dim_Comparacion_Target' ), 'Fact_Comparacion'[Seleccionado] = TRUE () )", "#,0.00", "RMSE en toneladas del ganador, del mismo hold-out que su R2."),
        ("Comp Panel", '[Comp Elegido] & " | R2 " & FORMAT ( [Comp Mejor R2], "0.0000", "en-US" ) & " | RMSE " & FORMAT ( [Comp Ganador RMSE] / 1000000, "0.00", "en-US" ) & " Mt"', "@", "Identificacion y metricas del elegido, independientes de filtros de exploracion."),
        ("Comp Celda", """IF (
    ISBLANK ( [Comp Valor] ),
    IF ( COUNTROWS ( 'Fact_Comparacion' ) > 0, "Fallo sin metricas", "No evaluado" ),
    FORMAT (
        [Comp Valor],
        IF ( ABS ( [Comp Valor] ) >= 1000000000, "0.00E+00", IF ( [Comp Metrica] = "R2", "0.0000", "#,0.00" ) ),
        "en-US"
    )
)""", "@", "Mejor resultado por celda: max R2 o min RMSE. Ausencia no es cero; un fallo se distingue de no evaluado."),
        ("Comp Celda Color", """VAR _value = [Comp Valor]
VAR _peers = ADDCOLUMNS (
    CALCULATETABLE ( 'Fact_Comparacion', ALLSELECTED ( 'Dim_Comparacion_Variante' ), ALLSELECTED ( 'Dim_Comparacion_Target' ) ),
    "@Score", IF ( [Comp Metrica] = "R2", 'Fact_Comparacion'[R2], -'Fact_Comparacion'[RMSE] )
)
VAR _score = IF ( [Comp Metrica] = "R2", _value, -_value )
VAR _rank = COUNTROWS ( FILTER ( _peers, NOT ISBLANK ( 'Fact_Comparacion'[R2] ) && [@Score] > _score ) )
RETURN IF ( ISBLANK ( _value ), "#F4F7F5", SWITCH ( TRUE (), _rank < 3, "#B3CEB5", _rank < 6, "#F4DDA6", "#F2C9C9" ) )""", "@", "Intensidad por posicion competitiva; mayor R2 o menor RMSE obtiene verde. Neutro para ausencia."),
        ("Comp Detalle", """CONCATENATEX (
    'Fact_Comparacion',
    'Fact_Comparacion'[Etiqueta] & " | " & 'Fact_Comparacion'[Estado] & " | " & 'Fact_Comparacion'[Parametros],
    UNICHAR ( 10 ), 'Fact_Comparacion'[Experimento], ASC
)""", "@", "Configuraciones reales de la celda/punto; no mezcla hiperparametros de otra ejecucion."),
        ("Comp R2 Texto", """VAR _r2 = [Comp R2]
RETURN IF ( NOT ISBLANK ( _r2 ), FORMAT ( _r2, IF ( ABS ( _r2 ) >= 1000000, "0.00E+00", "0.0000" ), "en-US" ) )""", "@", "R2 tal como lo publica el notebook; extremos en notacion cientifica para que se puedan leer."),
        ("Comp RMSE Texto", """VAR _rmse = [Comp RMSE]
RETURN IF (
    NOT ISBLANK ( _rmse ),
    IF ( _rmse >= 1000000000000, FORMAT ( _rmse, "0.00E+00", "en-US" ) & " t", FORMAT ( _rmse / 1000000, "#,0.00", "en-US" ) & " Mt" )
)""", "@", "RMSE en millones de toneladas (Mt); errores extremos en toneladas con notacion cientifica."),
        ("Comp Estado", """IF (
    NOT ISBLANK ( [Comp R2] ),
    IF (
        SELECTEDVALUE ( 'Fact_Comparacion'[Seleccionado], FALSE () ), "✔ Elegido · válido",
        IF ( SELECTEDVALUE ( 'Fact_Comparacion'[Finalista], FALSE () ), "Válido [0.78, 0.95]", "Inválido" )
    )
)""", "@", "Estado del notebook: valido si R2 esta en [0.78, 0.95]; el elegido es el mayor R2 valido."),
        ("Comp Estado Color", """IF (
    SELECTEDVALUE ( 'Fact_Comparacion'[Seleccionado], FALSE () ), "#B3CEB5",
    IF ( SELECTEDVALUE ( 'Fact_Comparacion'[Finalista], FALSE () ), "#E6F1E8", "#F7E1E1" )
)""", "@", "Fondo de fila: verde intenso elegido, verde claro validos, rojo claro invalidos."),
        ("Comp R2 Base", 'CALCULATE ( [Comp R2], REMOVEFILTERS ( \'Fact_Comparacion\'[Version] ), \'Fact_Comparacion\'[Version] = "Base" )', "0.0000", "R2 base; el grafico de tuning compara las dos versiones independientemente del segmentador de version."),
        ("Comp R2 Optimizado", 'CALCULATE ( [Comp R2], REMOVEFILTERS ( \'Fact_Comparacion\'[Version] ), \'Fact_Comparacion\'[Version] = "Optimizado" )', "0.0000", "R2 optimizado sobre exactamente el mismo hold-out."),
        ("Comp Delta R2", "IF ( NOT ISBLANK ( [Comp R2 Base] ) && NOT ISBLANK ( [Comp R2 Optimizado] ), [Comp R2 Optimizado] - [Comp R2 Base] )", "+0.0000;-0.0000;0.0000", "Diferencia absoluta optimizado menos base; no es porcentaje relativo."),
        ("Comp Delta RMSE", """VAR _base = CALCULATE ( [Comp RMSE], REMOVEFILTERS ( 'Fact_Comparacion'[Version] ), 'Fact_Comparacion'[Version] = "Base" )
VAR _tuned = CALCULATE ( [Comp RMSE], REMOVEFILTERS ( 'Fact_Comparacion'[Version] ), 'Fact_Comparacion'[Version] = "Optimizado" )
RETURN IF ( NOT ISBLANK ( _base ) && NOT ISBLANK ( _tuned ), _tuned - _base )""", "+#,0.00;-#,0.00;0.00", "Cambio RMSE en toneladas; negativo implica mejora. No se calculan errores no publicados."),
        ("Comp RMSE Base Mt", 'CALCULATE ( [Comp RMSE], REMOVEFILTERS ( \'Fact_Comparacion\'[Version] ), \'Fact_Comparacion\'[Version] = "Base" ) / 1000000', "0.00", "RMSE base en millones de toneladas, mismo hold-out."),
        ("Comp RMSE Optimizado Mt", 'CALCULATE ( [Comp RMSE], REMOVEFILTERS ( \'Fact_Comparacion\'[Version] ), \'Fact_Comparacion\'[Version] = "Optimizado" ) / 1000000', "0.00", "RMSE optimizado en millones de toneladas, mismo hold-out."),
    ]
    for name, dax, fmt, desc in specs:
        text += measure(name, dax, fmt, desc) + "\n"
    types = ",\n".join(
        f'{{"{field}", type {"number" if field in ("R2", "RMSE") else "logical" if field in ("Finalista", "Seleccionado") else "text"}}}'
        for field in FIELDS
    )
    text += f"""\tpartition Fact_Comparacion = m
\t\tmode: import
\t\tsource = ```
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents(pRutaProyecto & "\\Outputs\\comparison_experiments.csv"), [Delimiter=",", Columns={len(FIELDS)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
\t\t\t    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
\t\t\t    Types = Table.TransformColumnTypes(Headers, {{
\t\t\t{types}
\t\t\t    }}, "en-US")
\t\t\tin
\t\t\t    Types
\t\t\t```
"""
    write_text(MODEL / "tables" / f"{FACT}.tmdl", text)
    import_table("Dim_Comparacion_Variante", ["Variante", "Familia"], 'Table.Distinct(Table.SelectColumns(Fact_Comparacion, {"Variante", "Familia"}))')
    import_table("Dim_Comparacion_Target", ["Target"], '#table(type table [Target = text], { {"Original"}, {"Log"}, {"Raíz"}, {"Yeo-Johnson"} })')
    for name, values in [("Metrica", ["R2", "RMSE (t)"])]:
        literal = ", ".join(f'{{ "{value}", {index} }}' for index, value in enumerate(values))
        table_name = f"Param_Comparacion_{name}"
        import_table(table_name, ["Valor"], f'#table(type table [Valor = text, Orden = Int64.Type], {{ {literal} }})')
        path = MODEL / "tables" / f"{table_name}.tmdl"
        text = path.read_text(encoding="utf-8")
        text = text.replace("\tcolumn Valor\n", "\tcolumn Valor\n\t\tsortByColumn: Orden\n")
        text = text.replace("\tpartition ", column("Orden", "int64", True) + "\n\tpartition ", 1)
        write_text(path, text)
    model_file = MODEL / "model.tmdl"
    model = model_file.read_text(encoding="utf-8")
    for table in REMOVED_TABLES:
        # Selector tables from the previous ranking/map design are no longer referenced.
        model = model.replace(f"\nref table {table}\n", "\n")
        (MODEL / "tables" / f"{table}.tmdl").unlink(missing_ok=True)
    for table in [FACT, "Dim_Comparacion_Variante", "Dim_Comparacion_Target", "Param_Comparacion_Metrica"]:
        if f"ref table {table}\n" not in model:
            model += f"\nref table {table}\n"
    write_text(model_file, model)
    relations_file = MODEL / "relationships.tmdl"
    relations = relations_file.read_text(encoding="utf-8")
    for field in ("Variante", "Target"):
        name = f"Comparacion_{field}"
        if f"relationship {name}\n" not in relations:
            relations += f"\nrelationship {name}\n\tfromColumn: {FACT}.{field}\n\ttoColumn: Dim_Comparacion_{field}.{field}\n"
    write_text(relations_file, relations)


def metric_filter(name: str, measure_name: str) -> dict:
    return {"filters": [{
        "name": br.filter_id(name), "field": br.meas_proj(FACT, measure_name)["field"],
        "type": "Advanced", "filter": {
            "Version": 2, "From": [{"Name": "c", "Entity": FACT, "Type": 0}],
            "Where": [{"Condition": {"Comparison": {
                "ComparisonKind": 0,
                "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": measure_name}},
                "Right": {"Literal": {"Value": "1L"}},
            }}}],
        },
    }]}


def selector(field: str, value: str) -> dict:
    return {"data": [{"scopeId": {"Comparison": {
        "ComparisonKind": 0, "Left": br.col_proj(FACT, field)["field"],
        "Right": {"Literal": {"Value": "'" + value.replace("'", "''") + "'"}},
    }}}]}


def measure_color(name: str) -> dict:
    return {"solid": {"color": {"expr": br.meas_proj(FACT, name)["field"]}}}


def props(values: dict) -> list[dict]:
    return [{"properties": values}]


def card(name: str, x: float, y: float, w: float, h: float, measure_name: str, label: str, size: int = 20,
         value_color: str | None = None) -> dict:
    visual = br.make_kpi_card(name, x, y, w, h, 400, measure_name, label, C["accent"], size, value_color=value_color or C["text"], compact=True)
    visual["visual"]["query"]["queryState"]["Data"]["projections"] = [br.meas_proj(FACT, measure_name, label)]
    visual["visual"]["objects"]["value"][0]["properties"].update({
        "labelDisplayUnits": br.lit_str("1"), "textWrap": br.lit_bool(True),
    })
    return visual


def chart(name: str, kind: str, x: int, y: int, w: int, h: int, title: str, subtitle: str, query: dict, objects: dict | None = None, tooltip: bool = True) -> dict:
    return br.make_visual(name, kind, x, y, w, h, 500, query_state=query, objects=objects,
                          vco=br.card_container_style(title, subtitle, bg=C["surface"], tooltip_page="tt_comparison" if tooltip else None))


def nav(page: str) -> list[dict]:
    entries = [
        ("v1_overview", "01", "Panorama"), ("v2_risk", "02", "Riesgo"),
        ("v3_drivers", "03", "Factores"), ("v4_model", "04", "Modelo"),
        (PAGE, "05", "Comparar"), ("v5_decision", "06", "Decisión"),
    ]
    result = []
    for index, (target, number, label) in enumerate(entries):
        result.append(br.make_nav_button(
            f"nav_{target}", 10, 110 + index * 82, 72, 68, 9000,
            f"{number}\n{label}", target_page=target, active=page == target,
            fill_hex=C["accent"] if page == target else C["nav_idle"],
            text_color=C["surface"], border_hex=C["nav_border"], font_size=8,
        ))
    return result


def page_metadata(name: str, display: str, width: int = 1280, height: int = 720) -> dict:
    return {
        "$schema": br.SCHEMA_PAGE, "name": name, "displayName": display,
        "displayOption": "FitToPage", "height": height, "width": width,
        "objects": {"background": props({"color": br.solid_color(C["canvas"]), "transparency": br.lit_num(0)})},
    }


def write_page(name: str, metadata: dict, visuals: list[dict]) -> None:
    folder = REPORT / "definition" / "pages" / name
    if (folder / "visuals").exists():
        shutil.rmtree(folder / "visuals")
    write_json(folder / "page.json", metadata)
    for visual in visuals:
        normalize_fonts(visual)
        write_json(folder / "visuals" / visual["name"] / "visual.json", visual)


def bar_pair(name: str, x: int, y: int, w: int, h: int, title: str, subtitle: str,
             base: str, tuned: str, precision: int) -> dict:
    """Base vs optimized per family; only families with both results (the 6 valid models)."""
    label_props = {
        "show": br.lit_bool(True), "fontSize": br.lit_num(9), "color": br.solid_color(C["text"]),
        "labelDisplayUnits": br.lit_num(1), "labelPrecision": br.lit_int(precision),
    }
    visual = chart(name, "clusteredBarChart", x, y, w, h, title, subtitle,
                   {"Category": {"projections": [br.col_proj("Dim_Comparacion_Variante", "Familia", "Familia", True)]},
                    "Y": {"projections": [br.meas_proj(FACT, base, "Base"), br.meas_proj(FACT, tuned, "Optimizado")]},
                    "Tooltips": {"projections": [br.meas_proj(FACT, "Comp Delta R2"), br.meas_proj(FACT, "Comp Delta RMSE")]}},
                   {"labels": props(label_props),
                    "legend": props({"show": br.lit_bool(True), "position": br.lit_str("Top"), "fontSize": br.lit_num(8)}),
                    "categoryAxis": props({"fontSize": br.lit_num(9)}),
                    "valueAxis": props({"show": br.lit_bool(False)}),
                    "dataPoint": [
                        {"properties": {"fill": br.solid_color(C["accent"])}, "selector": {"metadata": f"{FACT}.{base}"}},
                        {"properties": {"fill": br.solid_color(C["slate"])}, "selector": {"metadata": f"{FACT}.{tuned}"}},
                    ]}, tooltip=False)
    visual["filterConfig"] = metric_filter(f"{name}_pairs", "Comp Tiene Par")
    visual["visual"]["query"]["sortDefinition"] = {"sort": [{"field": br.meas_proj(FACT, "Comp R2 Base")["field"], "direction": "Descending"}]}
    return visual


def build_page() -> None:
    visuals = [
        br.make_shape("comp_rail", 0, 0, 92, 720, 100, C["primary"]),
        br.make_textbox("comp_brand", 8, 24, 76, 50, 200, "AGRI\nDECIDE", 11, C["surface"], align="center"),
        br.make_shape("comp_header", 92, 0, 1188, 80, 100, C["surface"]),
        br.make_textbox("comp_section", 112, 10, 760, 20, 200, "05 | COMPARACIÓN", 9, C["accent"]),
        br.make_textbox("comp_title", 112, 32, 810, 40, 200, "¿Por qué elegimos este modelo?", 22, C["text"]),
        br.make_textbox("comp_scope", 942, 18, 316, 50, 200, "FUENTE: NOTEBOOK V2 (SALIDA DE MODELOS)\nMismo hold-out aleatorio 20 % · seed 42", 9, C["muted"], align="right"),
    ] + nav(PAGE)
    # The KPI row reads as the selection arithmetic: 17 − 11 = 6 → best → chosen.
    kpis = [
        ("Comp Experimentos", "MODELOS EVALUADOS", 24, C["text"]),
        ("Comp Descartados", "INVÁLIDOS · R² FUERA DE [0.78, 0.95]", 24, C["risk"]),
        ("Comp Config Finalistas", "VÁLIDOS · R² DENTRO DE [0.78, 0.95]", 24, C["accent"]),
        ("Comp Mejor R2", "MEJOR R² ENTRE LOS VÁLIDOS", 24, C["text"]),
        ("Comp Elegido", "MODELO ELEGIDO", 13, C["accent"]),
    ]
    for index, (name, label, size, color) in enumerate(kpis):
        visuals.append(card(f"comp_kpi_{index}", 112 + index * 232, 90, 212, 70, name, label, size, color))
        if index < 4:
            visuals.append(br.make_textbox(f"comp_arrow_{index}", 324 + index * 232, 108, 20, 32, 600,
                                           ["−", "=", "→", "→"][index], 16, C["muted"], align="center"))
    table = chart("comp_table", "tableEx", 112, 170, 600, 420,
                  "Contrastación de los 17 modelos evaluados",
                  "Mismo hold-out · Válido = R² dentro de [0.78, 0.95] (criterio del notebook) · RMSE en Mt",
                  {"Values": {"projections": [
                      br.col_proj(FACT, "Experimento", "#"), br.col_proj(FACT, "Etiqueta", "Modelo | target | versión"),
                      br.meas_proj(FACT, "Comp R2 Texto", "R²"), br.meas_proj(FACT, "Comp RMSE Texto", "RMSE"),
                      br.meas_proj(FACT, "Comp Estado", "Estado"),
                  ]}}, tooltip=False)
    refs = [f"{FACT}.Experimento", f"{FACT}.Etiqueta", f"{FACT}.Comp R2 Texto", f"{FACT}.Comp RMSE Texto", f"{FACT}.Comp Estado"]
    table["visual"]["query"]["sortDefinition"] = {"sort": [{"field": br.col_proj(FACT, "Experimento")["field"], "direction": "Ascending"}]}
    table["visual"]["objects"] = {
        "values": [{"properties": {"backColor": measure_color("Comp Estado Color"), "fontColor": br.solid_color(C["text"]), "fontSize": br.lit_num(8)},
                    "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": ref}} for ref in refs],
        "columnHeaders": props({"fontSize": br.lit_num(8), "bold": br.lit_bool(True), "fontColor": br.solid_color(C["text"])}),
        "total": props({"totals": br.lit_bool(False)}),
        "columnWidth": [{"properties": {"value": br.lit_num(width)}, "selector": {"metadata": ref}}
                        for ref, width in zip(refs, (34, 232, 92, 100, 112))],
    }
    visuals.append(table)
    visuals.append(bar_pair("comp_r2_valid", 724, 170, 536, 206,
                            "Los 6 válidos: el Árbol de Decisión base tiene el mayor R²",
                            "R² en hold-out · mayor es mejor · meta del proyecto 0.80",
                            "Comp R2 Base", "Comp R2 Optimizado", 4))
    visuals[-1]["visual"]["objects"]["xAxisReferenceLine"] = [{"properties": {
        "show": br.lit_bool(True), "value": br.lit_num(0.80), "displayName": br.lit_str("Meta 0.80"),
        "lineColor": br.solid_color(C["warning"]), "style": br.lit_str("dashed"),
        "dataLabelShow": br.lit_bool(True), "dataLabelText": br.lit_str("Name"),
    }, "selector": {"id": "comp_goal"}}]
    visuals.append(bar_pair("comp_rmse_valid", 724, 384, 536, 206,
                            "…y también el menor error; optimizar no lo superó",
                            "RMSE en millones de toneladas (Mt) · menor es mejor",
                            "Comp RMSE Base Mt", "Comp RMSE Optimizado Mt", 2))
    visuals += [
        card("comp_panel", 112, 596, 700, 52, "Comp Panel", "ELEGIDO · MAYOR R² Y MENOR RMSE DE LOS 6 VÁLIDOS", 12, C["accent"]),
        br.make_nav_button("comp_view_detail", 824, 596, 210, 52, 850, "Ver heatmap y detalle", target_page="comp_detail",
                           fill_hex=C["nav_idle"], text_color=C["surface"], font_size=10),
        br.make_nav_button("comp_next", 1046, 596, 214, 52, 850, "06 | Decisión →", target_page="v5_decision",
                           fill_hex=C["primary"], text_color=C["surface"], font_size=11),
        br.make_textbox("comp_reasons", 112, 651, 1148, 40, 800,
                        "Por qué: 1 · Mayor R² de los 6 válidos   2 · Menor RMSE   3 · Las versiones optimizadas no lo superan (solo XGBoost mejoró: +0.0118)\n"
                        "Límite: error >10 Mt en todos los válidos; validación aleatoria, no temporal; uso antes de la cosecha no demostrado.",
                        9, C["text"], False),
        br.make_textbox("comp_evidence_note", 112, 694, 1148, 20, 800,
                        "17 modelos con métricas + 1 fallo sin métricas (Polinómica G3 | Log) · Válido [0.78, 0.95] = criterio del notebook ≠ meta del proyecto 0.80 · MAE/WAPE no publicados",
                        8, C["muted"], False),
    ]
    metadata = page_metadata(PAGE, "05 | Comparación")
    write_page(PAGE, metadata, visuals)
    build_secondary_pages()
    remove_bookmarks()
    update_navigation()


def build_secondary_pages() -> None:
    tooltip = page_metadata("tt_comparison", "Detalle de experimento", 520, 360)
    tooltip.update({"type": "Tooltip", "visibility": "HiddenInViewMode"})
    visuals = [
        card("comp_tt_r2", 12, 12, 242, 66, "Comp R2 Texto", "R² HOLD-OUT", 18),
        card("comp_tt_rmse", 266, 12, 242, 66, "Comp RMSE Texto", "RMSE", 16),
        card("comp_tt_detail", 12, 88, 496, 216, "Comp Detalle", "CONFIGURACIONES Y PARÁMETROS", 9),
        br.make_textbox("comp_tt_missing", 12, 314, 496, 38, 600, "MAE / WAPE / folds: no publicados en esta salida.\nMejor por celda: máx. R² o mín. RMSE; no es un promedio.", 9, C["muted"], False),
    ]
    write_page("tt_comparison", tooltip, visuals)
    details = page_metadata("comp_detail", "05 | Comparación · Detalle", 1280, 720)
    details["visibility"] = "HiddenInViewMode"
    visuals = [
        br.make_textbox("comp_detail_title", 20, 14, 1000, 40, 600, "05 | Comparación · todos los experimentos", 20, C["text"]),
    ]
    slicers = [
        ("metric", "Param_Comparacion_Metrica", "Valor", "Métrica del heatmap"),
        ("family", "Dim_Comparacion_Variante", "Familia", "Familia"),
        ("target", "Dim_Comparacion_Target", "Target", "Target"),
        ("version", FACT, "Version", "Versión"),
    ]
    for index, (name, table, field, title) in enumerate(slicers):
        visual = br.make_slicer(f"comp_filter_{name}", 20 + index * 205, 80, 195, 48, 700, table, field, title)
        visual["visual"]["objects"]["header"] = props({"show": br.lit_bool(False)})
        if table.startswith("Param_"):
            visual["visual"]["objects"]["selection"] = props({"strictSingleSelect": br.lit_bool(True)})
        visuals += [br.make_textbox(f"comp_filter_label_{name}", 20 + index * 205, 60, 195, 18, 710, title, 8, C["muted"]), visual]
    heat = chart("comp_heatmap", "pivotTable", 20, 140, 600, 300,
                 "Dónde funcionaron las transformaciones del target",
                 "Mejor por celda: máx. R² / mín. RMSE · «No evaluado» = combinación no ejecutada",
                 {"Rows": {"projections": [br.col_proj("Dim_Comparacion_Variante", "Variante")]},
                  "Columns": {"projections": [br.col_proj("Dim_Comparacion_Target", "Target")]},
                  "Values": {"projections": [br.meas_proj(FACT, "Comp Celda")]}})
    heat["visual"]["objects"] = {
        "values": [{"properties": {"fontSize": br.lit_num(8), "backColor": measure_color("Comp Celda Color"), "fontColor": br.solid_color(C["text"])},
                    "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{FACT}.Comp Celda"}}],
        "rowHeaders": props({"fontSize": br.lit_num(8)}),
        "columnHeaders": props({"fontSize": br.lit_num(8)}),
        "subTotals": props({"rowSubtotals": br.lit_bool(False), "columnSubtotals": br.lit_bool(False)}),
    }
    table = chart("comp_detail_table", "tableEx", 640, 140, 620, 500,
                  "Configuraciones, incluidos descartados y el fallo",
                  "Salida del notebook; sin mezclar con los CSV de la ejecución local",
                  {"Values": {"projections": [
                      br.col_proj(FACT, "Experimento", "#"), br.col_proj(FACT, "Etiqueta", "Modelo | target | versión"),
                      br.meas_proj(FACT, "Comp R2 Texto", "R²"), br.meas_proj(FACT, "Comp RMSE Texto", "RMSE"),
                      br.col_proj(FACT, "Parametros", "Parámetros"),
                  ]}}, tooltip=False)
    table["visual"]["query"]["sortDefinition"] = {"sort": [{"field": br.col_proj(FACT, "Experimento")["field"], "direction": "Ascending"}]}
    table["visual"]["objects"] = {"total": props({"totals": br.lit_bool(False)}),
                                  "values": props({"fontSize": br.lit_num(8)})}
    visuals += [
        heat, table,
        br.make_textbox("comp_stability", 20, 450, 600, 150, 900,
                        "GENERALIZACIÓN · EVIDENCIA DISPONIBLE\nKFold: 5 folds mezclados, no validación temporal. No se publicaron scores por fold ni R² de entrenamiento.\n"
                        "La selección usa un hold-out aleatorio del 20 %; no es una prueba externa independiente.\n"
                        "Correlaciones y selección de variables se calculan antes del split: riesgo de optimismo.",
                        9, C["text"], False, bg=C["surface"]),
        br.make_nav_button("comp_detail_back", 20, 620, 260, 50, 700, "← Volver a Comparación", target_page=PAGE,
                           fill_hex=C["primary"], text_color=C["surface"]),
    ]
    write_page("comp_detail", details, visuals)


def remove_bookmarks() -> None:
    """The former view-switching bookmarks targeted visuals that no longer exist."""
    folder = REPORT / "definition" / "bookmarks"
    index = folder / "bookmarks.json"
    if not index.exists():
        return
    metadata = json.loads(index.read_text(encoding="utf-8"))
    metadata["items"] = [item for item in metadata["items"] if not item["name"].startswith("comp_")]
    for path in folder.glob("comp_*.bookmark.json"):
        path.unlink()
    if metadata["items"]:
        write_json(index, metadata)
    else:
        index.unlink()
        folder.rmdir()


def update_navigation() -> None:
    pages_dir = REPORT / "definition" / "pages"
    index_path = pages_dir / "pages.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    if PAGE not in index["pageOrder"]:
        index["pageOrder"].insert(index["pageOrder"].index("v5_decision"), PAGE)
    for page in ("tt_comparison", "comp_detail"):
        if page not in index["pageOrder"]:
            index["pageOrder"].append(page)
    index["activePageName"] = PAGE
    write_json(index_path, index)
    for name in ("v1_overview", "v2_risk", "v3_drivers", "v4_model", "v5_decision"):
        # Preserve existing buttons, styles and coordinates. Only add the new item
        # and move Decision down one slot.
        folder = pages_dir / name / "visuals"
        decision = folder / "nav_v5_decision" / "visual.json"
        current = json.loads(decision.read_text(encoding="utf-8"))
        current["position"]["y"] = 520
        for obj in current["visual"]["objects"].get("text", []):
            if "text" in obj.get("properties", {}):
                obj["properties"]["text"] = br.lit_str("06\nDecisión")
        write_json(decision, current)
        button = next(v for v in nav(name) if v["name"] == f"nav_{PAGE}")
        normalize_fonts(button)
        write_json(folder / button["name"] / "visual.json", button)
    decision_page = pages_dir / "v5_decision" / "page.json"
    metadata = json.loads(decision_page.read_text(encoding="utf-8"))
    metadata["displayName"] = "06 | Decisión"
    write_json(decision_page, metadata)
    eyebrow = pages_dir / "v5_decision" / "visuals" / "eyebrow" / "visual.json"
    value = json.loads(eyebrow.read_text(encoding="utf-8"))
    for obj in value["visual"]["objects"]["general"]:
        for paragraph in obj["properties"]["paragraphs"]:
            for run in paragraph["textRuns"]:
                if run["value"].startswith("05"):
                    run["value"] = "06" + run["value"][2:]
    write_json(eyebrow, value)


def build_comparison() -> None:
    with DATA.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or sum(row["Seleccionado"] == "true" for row in rows) != 1:
        raise ValueError("Comparison source must contain exactly one selected experiment.")
    build_model()
    # Additional measures for sorting and restricting tuning to complete pairs.
    path = MODEL / "tables" / f"{FACT}.tmdl"
    text = path.read_text(encoding="utf-8")
    extra = measure("Comp Tiene Par", "IF ( NOT ISBLANK ( [Comp R2 Base] ) && NOT ISBLANK ( [Comp R2 Optimizado] ), 1, 0 )", "0", "Solo familias con resultado base y optimizado sobre el mismo protocolo.") + "\n"
    text = text.replace("\tpartition Fact_Comparacion = m", extra + "\tpartition Fact_Comparacion = m")
    write_text(path, text)
    build_page()
    print(f"Saved {len(rows)} attempted configurations; {sum(bool(row['R2']) for row in rows)} published results. Page: {PAGE}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook-output", type=Path, help="Read-only VS Code exported notebook output JSON.")
    args = parser.parse_args()
    if args.notebook_output:
        save_results(extract_output(args.notebook_output))
    build_comparison()


if __name__ == "__main__":
    main()
