"""Genera el proyecto Power BI Desktop completo (PBIP + TMDL + PBIR) en powerbi/.

Reutiliza los CSV generados por train.py/predict.py sin modificar la lógica ML:
  - outputs/predictions.csv
  - outputs/model_metrics.csv
  - outputs/model_candidates.csv
  - outputs/feature_importance.csv
  - outputs/df_consolidado_limpiado.csv

Uso:
    python build_powerbi_project.py
"""
import json
import shutil
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PBI_ROOT = BASE_DIR / "powerbi"
PROJECT_NAME = "BPA_Executive"
SM_DIR = PBI_ROOT / f"{PROJECT_NAME}.SemanticModel"
RPT_DIR = PBI_ROOT / f"{PROJECT_NAME}.Report"

# Colores corporativos (estándar Microsoft Fabric / Big Four)
NAVY = "#0F2744"
NAVY_LIGHT = "#1A3A5C"
TEAL = "#0D7C66"
BLUE = "#2563EB"
AMBER = "#D97706"
CRIMSON = "#C81E1E"
CANVAS_BG = "#F4F6F9"
SURFACE = "#FFFFFF"
PANEL_BG = "#EEF2F7"
BORDER = "#E2E8F0"
TEXT_MAIN = "#1E293B"
TEXT_MUTED = "#64748B"


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"bpa-pbi::{seed}"))


def write_text(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    # UTF-8 sin BOM, CRLF (recomendación oficial de Power BI Projects)
    normalized = content.replace("\r\n", "\n").replace("\n", "\r\n")
    path.write_bytes(normalized.encode("utf-8"))


def write_json(path: Path, obj: dict):
    write_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


# =====================================================================
# 1. SEMANTIC MODEL (TMDL)
# =====================================================================

def _quote_tmdl(name: str) -> str:
    if any(ch in name for ch in (" ", ".", "=", ":", "'", "-", "(", ")", "%", "+", "/", "°")):
        return "'" + name.replace("'", "''") + "'"
    return name


_COL_SEQ = 0


def _tmdl_col(name: str, dtype: str, source_col: str, fmt: str = None,
              summarize: str = "none", hidden: bool = False,
              sort_by: str = None, data_cat: str = None) -> str:
    global _COL_SEQ
    _COL_SEQ += 1
    lines = [f"\tcolumn {_quote_tmdl(name)}"]
    lines.append(f"\t\tdataType: {dtype}")
    if hidden:
        lines.append("\t\tisHidden")
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    if data_cat:
        lines.append(f"\t\tdataCategory: {data_cat}")
    lines.append(f"\t\tlineageTag: {det_uuid(f'col::{_COL_SEQ}::{name}')}")
    lines.append(f"\t\tsummarizeBy: {summarize}")
    if sort_by:
        lines.append(f"\t\tsortByColumn: {_quote_tmdl(sort_by)}")
    lines.append(f"\t\tsourceColumn: {source_col}")
    lines.append("")
    lines.append("\t\tannotation SummarizationSetBy = Automatic")
    return "\n".join(lines)


def _spaces_to_tabs(text: str) -> str:
    out = []
    for line in text.strip().splitlines():
        if not line.strip():
            out.append("")
            continue
        lead = len(line) - len(line.lstrip(" "))
        tabs = "\t" * (lead // 4)
        out.append(tabs + line.lstrip(" "))
    return "\n".join(out)


def _tmdl_measure(name: str, expr: str, fmt: str = None, folder: str = None, desc: str = None) -> str:
    lines = []
    if desc:
        lines.append(f"\t/// {desc}")
    expr_lines = _spaces_to_tabs(expr).splitlines()
    if len(expr_lines) == 1:
        lines.append(f"\tmeasure {_quote_tmdl(name)} = {expr_lines[0]}")
    else:
        lines.append(f"\tmeasure {_quote_tmdl(name)} = ```")
        for el in expr_lines:
            lines.append(f"\t\t\t{el}" if el.strip() else "")
        lines.append("\t\t\t```")
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    if folder:
        lines.append(f"\t\tdisplayFolder: {folder}")
    lines.append(f"\t\tlineageTag: {det_uuid('measure::' + name)}")
    return "\n".join(lines)


def _tmdl_m_partition(name: str, m_code: str) -> str:
    indented = "\n".join(f"\t\t\t{line}" if line.strip() else "" for line in _spaces_to_tabs(m_code).splitlines())
    return (
        f"\tpartition {_quote_tmdl(name)} = m\n"
        f"\t\tmode: import\n"
        f"\t\tsource = ```\n"
        f"{indented}\n"
        f"\t\t\t```"
    )


def _tmdl_calc_partition(name: str, dax_code: str) -> str:
    indented = "\n".join(f"\t\t\t{line}" if line.strip() else "" for line in _spaces_to_tabs(dax_code).splitlines())
    return (
        f"\tpartition {_quote_tmdl(name)} = calculated\n"
        f"\t\tmode: import\n"
        f"\t\tsource = ```\n"
        f"{indented}\n"
        f"\t\t\t```"
    )


def build_semantic_model():
    def_dir = SM_DIR / "definition"
    tables_dir = def_dir / "tables"

    write_json(SM_DIR / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2",
        "settings": {},
    })

    write_text(def_dir / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n")

    table_names = [
        "Fact_Predicciones",
        "Fact_Factores",
        "Fact_Metricas_Modelo",
        "Fact_Candidatos_Modelo",
        "Fact_Feature_Importance",
        "Dim_Pais",
        "Dim_Cultivo",
        "Dim_Anio",
        "Dim_Ejecucion",
        "Dim_Horizonte_Futuro",
        "Param_Var_Area",
        "Param_Var_Insumos",
        "Param_Shock_Climatico",
        "Tabla_Medidas",
    ]
    m_queries = [
        "pRutaProyecto",
        "Fact_Predicciones",
        "Fact_Factores",
        "Fact_Metricas_Modelo",
        "Fact_Candidatos_Modelo",
        "Fact_Feature_Importance",
        "Dim_Pais",
        "Dim_Cultivo",
        "Dim_Ejecucion",
    ]

    model_lines = [
        "model Model",
        "\tculture: es-ES",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        f'\tannotation PBI_QueryOrder = {json.dumps(m_queries)}',
        "\tannotation __PBI_TimeIntelligenceEnabled = 0",
        "",
    ]
    for tn in table_names:
        model_lines.append(f"ref table {tn}")
    model_lines.append("")
    write_text(def_dir / "model.tmdl", "\n".join(model_lines))

    # Parámetro Power Query (ruta local al proyecto)
    ruta_escaped = str(BASE_DIR).replace('"', '""')
    write_text(
        def_dir / "expressions.tmdl",
        f'expression pRutaProyecto = "{ruta_escaped}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f'\tlineageTag: {det_uuid("expr::pRutaProyecto")}\n'
        f'\n'
        f'\tannotation PBI_ResultType = Text\n',
    )

    # --- Fact_Predicciones ---
    fact_pred_cols = [
        _tmdl_col("Pais", "string", "Pais"),
        _tmdl_col("Anio", "int64", "Anio", fmt="0"),
        _tmdl_col("Cultivo", "string", "Cultivo"),
        _tmdl_col("Produccion_Real_t", "double", "Produccion_Real_t", fmt="#,0.00", summarize="sum"),
        _tmdl_col("Produccion_Predicha_t", "double", "Produccion_Predicha_t", fmt="#,0.00", summarize="sum"),
        _tmdl_col("Error_t", "double", "Error_t", fmt="#,0.00", summarize="sum"),
        _tmdl_col("Error_Abs_t", "double", "Error_Abs_t", fmt="#,0.00", summarize="sum"),
        _tmdl_col("Error_Pct", "double", "Error_Pct", fmt="0.00", summarize="average"),
        _tmdl_col("Conjunto_Seleccion", "string", "Conjunto_Seleccion"),
        _tmdl_col("Fecha_Ejecucion", "dateTime", "Fecha_Ejecucion", fmt="yyyy-MM-dd HH:mm:ss"),
    ]
    fact_pred_m = """
let
    Origen = Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\predictions.csv"), [Delimiter=",", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),
    SinGrupo = Table.RemoveColumns(Encabezados, {"Grupo"}),
    Tipos = Table.TransformColumnTypes(SinGrupo, {
        {"Pais", type text},
        {"Anio", Int64.Type},
        {"Cultivo", type text},
        {"Produccion_Real_t", type number},
        {"Produccion_Predicha_t", type number},
        {"Error_t", type number},
        {"Error_Abs_t", type number},
        {"Error_Pct", type number},
        {"Conjunto_Seleccion", type text},
        {"Fecha_Ejecucion", type datetime}
    }, "en-US")
in
    Tipos
"""
    write_text(
        tables_dir / "Fact_Predicciones.tmdl",
        f"table Fact_Predicciones\n\tlineageTag: {det_uuid('tbl::Fact_Predicciones')}\n\n"
        + "\n\n".join(fact_pred_cols)
        + "\n\n"
        + _tmdl_m_partition("Fact_Predicciones", fact_pred_m)
        + "\n",
    )

    # --- Fact_Factores ---
    fact_factores_cols = [
        _tmdl_col("Pais", "string", "Pais"),
        _tmdl_col("Anio", "int64", "Anio", fmt="0"),
        _tmdl_col("Cultivo", "string", "Cultivo"),
        _tmdl_col("Area_Cosechada_ha", "double", "Area_Cosechada_ha", fmt="#,0", summarize="sum"),
        _tmdl_col("Area_Total_1000ha", "double", "Area_Total_1000ha", fmt="#,0.00", summarize="average"),
        _tmdl_col("Rendimiento_t_ha", "double", "Rendimiento_t_ha", fmt="#,0.00", summarize="average"),
        _tmdl_col("Cambio_Temp_C", "double", "Cambio_Temp_C", fmt="0.00", summarize="average"),
        _tmdl_col("MAP", "double", "MAP", fmt="#,0.00", summarize="sum"),
        _tmdl_col("DAP", "double", "DAP", fmt="#,0.00", summarize="sum"),
        _tmdl_col("Urea", "double", "Urea", fmt="#,0.00", summarize="sum"),
        _tmdl_col("SOP", "double", "SOP", fmt="#,0.00", summarize="sum"),
        _tmdl_col("AN", "double", "AN", fmt="#,0.00", summarize="sum"),
        _tmdl_col("MOP", "double", "MOP", fmt="#,0.00", summarize="sum"),
        _tmdl_col("Insecticides", "double", "Insecticides", fmt="#,0.00", summarize="sum"),
        _tmdl_col("Herbicides", "double", "Herbicides", fmt="#,0.00", summarize="sum"),
        _tmdl_col("Fungicides_Bactericides", "double", "Fungicides_Bactericides", fmt="#,0.00", summarize="sum"),
    ]
    fact_factores_m = """
let
    Origen = Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\df_consolidado_limpiado.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),
    Seleccion = Table.SelectColumns(Encabezados, {
        "Pais", "Year", "Cultivo",
        "Area Cosechada (ha)", "Area Total (1000 ha)", "Rendimiento (t/ha)", "Cambio Temp. (C°)",
        "Monoammonium phosphate (MAP)", "Diammonium phosphate (DAP)", "Urea",
        "Potassium sulphate (sulphate of potash) (SOP)", "Ammonium nitrate (AN)",
        "Potassium chloride (muriate of potash) (MOP)",
        "Insecticides", "Herbicides", "Fungicides and Bactericides"
    }),
    Renombrado = Table.RenameColumns(Seleccion, {
        {"Year", "Anio"},
        {"Area Cosechada (ha)", "Area_Cosechada_ha"},
        {"Area Total (1000 ha)", "Area_Total_1000ha"},
        {"Rendimiento (t/ha)", "Rendimiento_t_ha"},
        {"Cambio Temp. (C°)", "Cambio_Temp_C"},
        {"Monoammonium phosphate (MAP)", "MAP"},
        {"Diammonium phosphate (DAP)", "DAP"},
        {"Potassium sulphate (sulphate of potash) (SOP)", "SOP"},
        {"Ammonium nitrate (AN)", "AN"},
        {"Potassium chloride (muriate of potash) (MOP)", "MOP"},
        {"Fungicides and Bactericides", "Fungicides_Bactericides"}
    }),
    Tipos = Table.TransformColumnTypes(Renombrado, {
        {"Pais", type text},
        {"Anio", Int64.Type},
        {"Cultivo", type text},
        {"Area_Cosechada_ha", type number},
        {"Area_Total_1000ha", type number},
        {"Rendimiento_t_ha", type number},
        {"Cambio_Temp_C", type number},
        {"MAP", type number},
        {"DAP", type number},
        {"Urea", type number},
        {"SOP", type number},
        {"AN", type number},
        {"MOP", type number},
        {"Insecticides", type number},
        {"Herbicides", type number},
        {"Fungicides_Bactericides", type number}
    }, "en-US")
in
    Tipos
"""
    write_text(
        tables_dir / "Fact_Factores.tmdl",
        f"table Fact_Factores\n\tlineageTag: {det_uuid('tbl::Fact_Factores')}\n\n"
        + "\n\n".join(fact_factores_cols)
        + "\n\n"
        + _tmdl_m_partition("Fact_Factores", fact_factores_m)
        + "\n",
    )

    # --- Fact_Metricas_Modelo ---
    fm_cols = [
        _tmdl_col("Fecha_Ejecucion", "dateTime", "Fecha_Ejecucion", fmt="yyyy-MM-dd HH:mm:ss"),
        _tmdl_col("Modelo", "string", "Modelo"),
        _tmdl_col("Parametros", "string", "Parametros"),
        _tmdl_col("Conjunto", "string", "Conjunto"),
        _tmdl_col("N_Registros", "int64", "N_Registros", fmt="#,0"),
        _tmdl_col("R2", "double", "R2", fmt="0.00%"),
        _tmdl_col("RMSE", "double", "RMSE", fmt="#,0.00"),
        _tmdl_col("MAE", "double", "MAE", fmt="#,0.00"),
        _tmdl_col("WAPE_Pct", "double", "WAPE_Pct", fmt="0.00"),
    ]
    fm_m = """
let
    Origen = Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\model_metrics.csv"), [Delimiter=",", Columns=9, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {
        {"Fecha_Ejecucion", type datetime},
        {"Modelo", type text},
        {"Parametros", type text},
        {"Conjunto", type text},
        {"N_Registros", Int64.Type},
        {"R2", type number},
        {"RMSE", type number},
        {"MAE", type number},
        {"WAPE_Pct", type number}
    }, "en-US")
in
    Tipos
"""
    write_text(
        tables_dir / "Fact_Metricas_Modelo.tmdl",
        f"table Fact_Metricas_Modelo\n\tlineageTag: {det_uuid('tbl::Fact_Metricas_Modelo')}\n\n"
        + "\n\n".join(fm_cols)
        + "\n\n"
        + _tmdl_m_partition("Fact_Metricas_Modelo", fm_m)
        + "\n",
    )

    # --- Fact_Candidatos_Modelo ---
    fc_cols = [
        _tmdl_col("Fecha_Ejecucion", "dateTime", "Fecha_Ejecucion", fmt="yyyy-MM-dd HH:mm:ss"),
        _tmdl_col("Modelo", "string", "Modelo"),
        _tmdl_col("R2", "double", "R2", fmt="0.00%", summarize="average"),
        _tmdl_col("RMSE", "double", "RMSE", fmt="#,0.00", summarize="average"),
        _tmdl_col("R2_En_Rango_078_095", "boolean", "R2_En_Rango_078_095"),
        _tmdl_col("Seleccionado", "boolean", "Seleccionado"),
        _tmdl_col("Parametros", "string", "Parametros"),
    ]
    fc_m = """
let
    Origen = Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\model_candidates.csv"), [Delimiter=",", Columns=7, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {
        {"Fecha_Ejecucion", type datetime},
        {"Modelo", type text},
        {"R2", type number},
        {"RMSE", type number},
        {"R2_En_Rango_078_095", type logical},
        {"Seleccionado", type logical},
        {"Parametros", type text}
    }, "en-US")
in
    Tipos
"""
    write_text(
        tables_dir / "Fact_Candidatos_Modelo.tmdl",
        f"table Fact_Candidatos_Modelo\n\tlineageTag: {det_uuid('tbl::Fact_Candidatos_Modelo')}\n\n"
        + "\n\n".join(fc_cols)
        + "\n\n"
        + _tmdl_m_partition("Fact_Candidatos_Modelo", fc_m)
        + "\n",
    )

    # --- Fact_Feature_Importance ---
    fi_cols = [
        _tmdl_col("Fecha_Ejecucion", "dateTime", "Fecha_Ejecucion", fmt="yyyy-MM-dd HH:mm:ss"),
        _tmdl_col("Modelo", "string", "Modelo"),
        _tmdl_col("Feature", "string", "Feature"),
        _tmdl_col("Importancia", "double", "Importancia", fmt="0.0%", summarize="sum"),
        _tmdl_col("Ranking", "int64", "Ranking", fmt="0"),
    ]
    fi_m = """
let
    Origen = Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\feature_importance.csv"), [Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {
        {"Fecha_Ejecucion", type datetime},
        {"Modelo", type text},
        {"Feature", type text},
        {"Importancia", type number},
        {"Ranking", Int64.Type}
    }, "en-US")
in
    Tipos
"""
    write_text(
        tables_dir / "Fact_Feature_Importance.tmdl",
        f"table Fact_Feature_Importance\n\tlineageTag: {det_uuid('tbl::Fact_Feature_Importance')}\n\n"
        + "\n\n".join(fi_cols)
        + "\n\n"
        + _tmdl_m_partition("Fact_Feature_Importance", fi_m)
        + "\n",
    )

    # --- Dim_Pais ---
    dp_cols = [
        _tmdl_col("Pais", "string", "Pais", data_cat="Country"),
        _tmdl_col("Subregion", "string", "Subregion"),
        _tmdl_col("Codigo_ISO3", "string", "Codigo_ISO3", data_cat="Country"),
    ]
    dp_m = """
let
    Origen = Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\predictions.csv"), [Delimiter=",", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),
    SoloPais = Table.Distinct(Table.SelectColumns(Encabezados, {"Pais"})),
    ConSubregion = Table.AddColumn(SoloPais, "Subregion", each if [Pais] = "United States of America" or [Pais] = "Mexico" then "Norteamérica" else "Sudamérica", type text),
    ConISO = Table.AddColumn(ConSubregion, "Codigo_ISO3", each
        if [Pais] = "Brazil" then "BRA"
        else if [Pais] = "United States of America" then "USA"
        else if [Pais] = "Mexico" then "MEX"
        else if [Pais] = "Colombia" then "COL"
        else if [Pais] = "Peru" then "PER"
        else if [Pais] = "Ecuador" then "ECU"
        else [Pais], type text),
    Tipos = Table.TransformColumnTypes(ConISO, {{"Pais", type text}, {"Subregion", type text}, {"Codigo_ISO3", type text}})
in
    Tipos
"""
    write_text(
        tables_dir / "Dim_Pais.tmdl",
        f"table Dim_Pais\n\tlineageTag: {det_uuid('tbl::Dim_Pais')}\n\n"
        + "\n\n".join(dp_cols)
        + "\n\n"
        + _tmdl_m_partition("Dim_Pais", dp_m)
        + "\n",
    )

    # --- Dim_Cultivo ---
    dc_cols = [
        _tmdl_col("Cultivo", "string", "Cultivo"),
        _tmdl_col("Grupo", "string", "Grupo"),
    ]
    dc_m = """
let
    Origen = Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\predictions.csv"), [Delimiter=",", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars=true]),
    Distintos = Table.Distinct(Table.SelectColumns(Encabezados, {"Cultivo", "Grupo"}), {"Cultivo"}),
    Tipos = Table.TransformColumnTypes(Distintos, {{"Cultivo", type text}, {"Grupo", type text}})
in
    Tipos
"""
    write_text(
        tables_dir / "Dim_Cultivo.tmdl",
        f"table Dim_Cultivo\n\tlineageTag: {det_uuid('tbl::Dim_Cultivo')}\n\n"
        + "\n\n".join(dc_cols)
        + "\n\n"
        + _tmdl_m_partition("Dim_Cultivo", dc_m)
        + "\n",
    )

    # --- Dim_Ejecucion (union de fechas de predictions y model_metrics para 0 huérfanos) ---
    de_cols = [
        _tmdl_col("Fecha_Ejecucion", "dateTime", "Fecha_Ejecucion", fmt="yyyy-MM-dd HH:mm:ss"),
    ]
    de_m = """
let
    P = Table.SelectColumns(Table.PromoteHeaders(Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\predictions.csv"), [Delimiter=",", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.Csv]), [PromoteAllScalars=true]), {"Fecha_Ejecucion"}),
    M = Table.SelectColumns(Table.PromoteHeaders(Csv.Document(File.Contents(pRutaProyecto & "\\outputs\\model_metrics.csv"), [Delimiter=",", Columns=9, Encoding=65001, QuoteStyle=QuoteStyle.Csv]), [PromoteAllScalars=true]), {"Fecha_Ejecucion"}),
    Unido = Table.Distinct(Table.Combine({P, M})),
    Tipos = Table.TransformColumnTypes(Unido, {{"Fecha_Ejecucion", type datetime}}, "en-US")
in
    Tipos
"""
    write_text(
        tables_dir / "Dim_Ejecucion.tmdl",
        f"table Dim_Ejecucion\n\tlineageTag: {det_uuid('tbl::Dim_Ejecucion')}\n\n"
        + "\n\n".join(de_cols)
        + "\n\n"
        + _tmdl_m_partition("Dim_Ejecucion", de_m)
        + "\n",
    )

    # --- Dim_Anio (tabla calculada DAX 2002..2024) ---
    da_cols = [
        _tmdl_col("Anio", "int64", "[Anio]", fmt="0"),
        _tmdl_col("Fecha_Inicio_Anio", "dateTime", "[Fecha_Inicio_Anio]", fmt="yyyy-MM-dd"),
        _tmdl_col("Decada", "string", "[Decada]"),
        _tmdl_col("Periodo_Analisis", "string", "[Periodo_Analisis]"),
    ]
    da_dax = """
SELECTCOLUMNS(
    GENERATESERIES(2002, 2024, 1),
    "Anio", [Value],
    "Fecha_Inicio_Anio", DATE([Value], 1, 1),
    "Decada", FORMAT(INT([Value] / 10) * 10, "0000") & "s",
    "Periodo_Analisis", IF([Value] >= 2020, "Reciente (2020-2024)", "Histórico (2002-2019)")
)
"""
    write_text(
        tables_dir / "Dim_Anio.tmdl",
        f"table Dim_Anio\n\tlineageTag: {det_uuid('tbl::Dim_Anio')}\n\n"
        + "\n\n".join(da_cols)
        + "\n\n"
        + _tmdl_calc_partition("Dim_Anio", da_dax)
        + "\n",
    )

    # --- Dim_Horizonte_Futuro (2025..2030 para escenarios) ---
    dh_cols = [_tmdl_col("Anio", "int64", "[Anio]", fmt="0")]
    dh_dax = 'SELECTCOLUMNS(GENERATESERIES(2025, 2030, 1), "Anio", [Value])'
    write_text(
        tables_dir / "Dim_Horizonte_Futuro.tmdl",
        f"table Dim_Horizonte_Futuro\n\tlineageTag: {det_uuid('tbl::Dim_Horizonte_Futuro')}\n\n"
        + "\n\n".join(dh_cols)
        + "\n\n"
        + _tmdl_calc_partition("Dim_Horizonte_Futuro", dh_dax)
        + "\n",
    )

    # --- Tablas What-If (desconectadas) ---
    whatif_specs = [
        ("Param_Var_Area", "Var_Area", "GENERATESERIES(-0.30, 0.30, 0.05)", "0%"),
        ("Param_Var_Insumos", "Var_Insumos", "GENERATESERIES(-0.30, 0.30, 0.05)", "0%"),
        ("Param_Shock_Climatico", "Shock_Climatico", "GENERATESERIES(-0.25, 0.10, 0.05)", "0%"),
    ]
    for tbl, col, gen_expr, fmt in whatif_specs:
        dax = f'SELECTCOLUMNS({gen_expr}, "{col}", ROUND([Value], 2))'
        write_text(
            tables_dir / f"{tbl}.tmdl",
            f"table {tbl}\n\tlineageTag: {det_uuid('tbl::' + tbl)}\n\n"
            + _tmdl_col(col, "double", f"[{col}]", fmt=fmt)
            + "\n\n"
            + _tmdl_calc_partition(tbl, dax)
            + "\n",
        )

    # --- Tabla_Medidas (todas las medidas DAX en carpetas) ---
    measures = [
        # 01_Produccion
        ("Produccion Real (t)", "SUM ( Fact_Predicciones[Produccion_Real_t] )", "#,0", "01_Produccion", "Suma de producción real en toneladas."),
        ("Produccion Predicha (t)", "SUM ( Fact_Predicciones[Produccion_Predicha_t] )", "#,0", "01_Produccion", "Suma de producción predicha por el modelo ML."),
        ("Produccion Real LY (t)", """
VAR AnioActual = MAX ( Dim_Anio[Anio] )
RETURN
    CALCULATE (
        [Produccion Real (t)],
        REMOVEFILTERS ( Dim_Anio ),
        Dim_Anio[Anio] = AnioActual - 1
    )
""", "#,0", "01_Produccion", None),
        ("Produccion Real YoY %", "DIVIDE ( [Produccion Real (t)] - [Produccion Real LY (t)], [Produccion Real LY (t)] )", "+0.0%;-0.0%;0.0%", "01_Produccion", None),
        ("Share Produccion %", "DIVIDE ( [Produccion Real (t)], CALCULATE ( [Produccion Real (t)], ALLSELECTED ( Fact_Predicciones ) ) )", "0.0%", "01_Produccion", None),
        ("Produccion Acumulada Pareto %", """
VAR ProdActual = [Produccion Real (t)]
VAR ProdTotal = CALCULATE ( [Produccion Real (t)], ALLSELECTED ( Dim_Cultivo ) )
VAR ProdAcum =
    SUMX (
        FILTER (
            ALLSELECTED ( Dim_Cultivo[Cultivo] ),
            [Produccion Real (t)] >= ProdActual
        ),
        [Produccion Real (t)]
    )
RETURN
    DIVIDE ( ProdAcum, ProdTotal )
""", "0.0%", "01_Produccion", None),

        # 02_Precision_y_Error
        ("Error Neto (t)", "[Produccion Predicha (t)] - [Produccion Real (t)]", "#,0", "02_Precision_y_Error", None),
        ("Error Absoluto (t)", "SUM ( Fact_Predicciones[Error_Abs_t] )", "#,0", "02_Precision_y_Error", None),
        ("Sesgo Neto %", "DIVIDE ( [Error Neto (t)], [Produccion Real (t)] )", "+0.0%;-0.0%;0.0%", "02_Precision_y_Error", None),
        ("WAPE %", "DIVIDE ( [Error Absoluto (t)], [Produccion Real (t)] )", "0.0%", "02_Precision_y_Error", "Weighted Absolute Percentage Error, robusto frente a registros con Real = 0."),
        ("Precision Modelo %", "1 - [WAPE %]", "0.0%", "02_Precision_y_Error", "Precisión global (1 - WAPE)."),
        ("MAE (t)", "AVERAGE ( Fact_Predicciones[Error_Abs_t] )", "#,0", "02_Precision_y_Error", None),
        ("RMSE (t)", "SQRT ( DIVIDE ( SUMX ( Fact_Predicciones, Fact_Predicciones[Error_t] ^ 2 ), COUNTROWS ( Fact_Predicciones ) ) )", "#,0", "02_Precision_y_Error", None),
        ("R2 Dinamico", """
VAR MediaReal = AVERAGE ( Fact_Predicciones[Produccion_Real_t] )
VAR SS_Res = SUMX ( Fact_Predicciones, ( Fact_Predicciones[Produccion_Real_t] - Fact_Predicciones[Produccion_Predicha_t] ) ^ 2 )
VAR SS_Tot = SUMX ( Fact_Predicciones, ( Fact_Predicciones[Produccion_Real_t] - MediaReal ) ^ 2 )
RETURN
    1 - DIVIDE ( SS_Res, SS_Tot )
""", "0.0%", "02_Precision_y_Error", None),
        ("Registros Evaluados", "COUNTROWS ( Fact_Predicciones )", "#,0", "02_Precision_y_Error", None),
        ("Cobertura +-20%", """
VAR ConRealPos = CALCULATE ( COUNTROWS ( Fact_Predicciones ), NOT ISBLANK ( Fact_Predicciones[Error_Pct] ) )
VAR DentroBanda =
    CALCULATE (
        COUNTROWS ( Fact_Predicciones ),
        FILTER (
            Fact_Predicciones,
            NOT ISBLANK ( Fact_Predicciones[Error_Pct] ) && ABS ( Fact_Predicciones[Error_Pct] ) <= 20
        )
    )
RETURN
    DIVIDE ( DentroBanda, ConRealPos )
""", "0.0%", "02_Precision_y_Error", None),
        ("% Sobreestimacion", "DIVIDE ( CALCULATE ( COUNTROWS ( Fact_Predicciones ), Fact_Predicciones[Error_t] > 0 ), [Registros Evaluados] )", "0.0%", "02_Precision_y_Error", None),

        # 03_Gobierno_ML
        ("Ultima Ejecucion", "MAX ( Fact_Predicciones[Fecha_Ejecucion] )", "yyyy-MM-dd HH:mm", "03_Gobierno_ML", None),
        ("Modelo Ganador", """
VAR UltMet = CALCULATE ( MAX ( Fact_Metricas_Modelo[Fecha_Ejecucion] ), ALL ( Dim_Ejecucion ) )
RETURN
    CALCULATE (
        MAX ( Fact_Metricas_Modelo[Modelo] ),
        ALL ( Dim_Ejecucion ),
        Fact_Metricas_Modelo[Fecha_Ejecucion] = UltMet,
        Fact_Metricas_Modelo[Conjunto] = "Validacion_holdout_seleccion"
    )
""", None, "03_Gobierno_ML", None),
        ("R2 Holdout Oficial", """
VAR UltMet = CALCULATE ( MAX ( Fact_Metricas_Modelo[Fecha_Ejecucion] ), ALL ( Dim_Ejecucion ) )
RETURN
    CALCULATE (
        MAX ( Fact_Metricas_Modelo[R2] ),
        ALL ( Dim_Ejecucion ),
        Fact_Metricas_Modelo[Fecha_Ejecucion] = UltMet,
        Fact_Metricas_Modelo[Conjunto] = "Validacion_holdout_seleccion"
    )
""", "0.0%", "03_Gobierno_ML", "Métrica honesta de selección en validación hold-out (20%)."),
        ("RMSE Holdout Oficial (t)", """
VAR UltMet = CALCULATE ( MAX ( Fact_Metricas_Modelo[Fecha_Ejecucion] ), ALL ( Dim_Ejecucion ) )
RETURN
    CALCULATE (
        MAX ( Fact_Metricas_Modelo[RMSE] ),
        ALL ( Dim_Ejecucion ),
        Fact_Metricas_Modelo[Fecha_Ejecucion] = UltMet,
        Fact_Metricas_Modelo[Conjunto] = "Validacion_holdout_seleccion"
    )
""", "#,0", "03_Gobierno_ML", None),
        ("Candidatos Evaluados", "CALCULATE ( COUNTROWS ( Fact_Candidatos_Modelo ), ALL ( Dim_Ejecucion ) )", "0", "03_Gobierno_ML", None),
        ("Candidatos en Rango Valido", "CALCULATE ( COUNTROWS ( Fact_Candidatos_Modelo ), ALL ( Dim_Ejecucion ), Fact_Candidatos_Modelo[R2_En_Rango_078_095] = TRUE () )", "0", "03_Gobierno_ML", None),
        ("R2 Candidato", "AVERAGE ( Fact_Candidatos_Modelo[R2] )", "0.0%", "03_Gobierno_ML", None),
        ("Importancia Feature %", "SUM ( Fact_Feature_Importance[Importancia] )", "0.0%", "03_Gobierno_ML", None),

        # 04_Tendencias_Historicas
        ("CAGR Historico %", """
VAR AnioIni = CALCULATE ( MIN ( Dim_Anio[Anio] ), ALLSELECTED ( Dim_Anio ) )
VAR AnioFin = CALCULATE ( MAX ( Dim_Anio[Anio] ), ALLSELECTED ( Dim_Anio ) )
VAR N_Anios = AnioFin - AnioIni
VAR ValIni = CALCULATE ( [Produccion Real (t)], REMOVEFILTERS ( Dim_Anio ), Dim_Anio[Anio] = AnioIni )
VAR ValFin = CALCULATE ( [Produccion Real (t)], REMOVEFILTERS ( Dim_Anio ), Dim_Anio[Anio] = AnioFin )
RETURN
    IF ( N_Anios > 0 && ValIni > 0 && ValFin > 0, ( ValFin / ValIni ) ^ ( 1 / N_Anios ) - 1, BLANK () )
""", "+0.0%;-0.0%;0.0%", "04_Tendencias_Historicas", None),

        # 05_Factores_Produccion
        ("Area Cosechada (ha)", "SUM ( Fact_Factores[Area_Cosechada_ha] )", "#,0", "05_Factores_Produccion", None),
        ("Rendimiento Efectivo (t/ha)", "DIVIDE ( [Produccion Real (t)], [Area Cosechada (ha)] )", "#,0.00", "05_Factores_Produccion", None),
        ("Anomalia Termica Media (C)", "AVERAGE ( Fact_Factores[Cambio_Temp_C] )", "+0.00;-0.00;0.00", "05_Factores_Produccion", None),
        ("Fertilizantes Clave Total", "SUMX ( Fact_Factores, Fact_Factores[MAP] + Fact_Factores[DAP] + Fact_Factores[Urea] + Fact_Factores[SOP] + Fact_Factores[AN] + Fact_Factores[MOP] )", "#,0", "05_Factores_Produccion", None),
        ("Pesticidas Clave Total", "SUMX ( Fact_Factores, Fact_Factores[Insecticides] + Fact_Factores[Herbicides] + Fact_Factores[Fungicides_Bactericides] )", "#,0", "05_Factores_Produccion", None),
        ("Intensidad Insumos por ha", "DIVIDE ( [Fertilizantes Clave Total] + [Pesticidas Clave Total], [Area Cosechada (ha)] )", "#,0.000", "05_Factores_Produccion", None),

        # 06_Escenarios_Futuros
        ("Produccion Base Ultimo Anio (t)", """
VAR UltAnio = CALCULATE ( MAX ( Dim_Anio[Anio] ), ALL ( Dim_Anio ) )
RETURN
    CALCULATE (
        [Produccion Predicha (t)],
        REMOVEFILTERS ( Dim_Anio ),
        Dim_Anio[Anio] = UltAnio
    )
""", "#,0", "06_Escenarios_Futuros", None),
        ("Produccion Proyectada Base (t)", """
VAR AnioBase = CALCULATE ( MAX ( Dim_Anio[Anio] ), ALL ( Dim_Anio ) )
VAR TasaBase = MIN ( MAX ( COALESCE ( [CAGR Historico %], 0.02 ), -0.05 ), 0.08 )
RETURN
    SUMX (
        VALUES ( Dim_Horizonte_Futuro[Anio] ),
        VAR H = Dim_Horizonte_Futuro[Anio] - AnioBase
        RETURN IF ( H > 0, [Produccion Base Ultimo Anio (t)] * ( 1 + TasaBase ) ^ H, 0 )
    )
""", "#,0", "06_Escenarios_Futuros", None),
        ("Produccion Escenario Simulado (t)", """
VAR DeltaArea = COALESCE ( SELECTEDVALUE ( Param_Var_Area[Var_Area] ), 0 )
VAR DeltaInsumos = COALESCE ( SELECTEDVALUE ( Param_Var_Insumos[Var_Insumos] ), 0 )
VAR ShockClima = COALESCE ( SELECTEDVALUE ( Param_Shock_Climatico[Shock_Climatico] ), 0 )
VAR Factor = ( 1 + DeltaArea * 0.65 ) * ( 1 + DeltaInsumos * 0.35 ) * ( 1 + ShockClima )
RETURN
    [Produccion Proyectada Base (t)] * Factor
""", "#,0", "06_Escenarios_Futuros", None),
        ("Banda Inferior Escenario (t)", "[Produccion Escenario Simulado (t)] * ( 1 - [WAPE %] )", "#,0", "06_Escenarios_Futuros", None),
        ("Banda Superior Escenario (t)", "[Produccion Escenario Simulado (t)] * ( 1 + [WAPE %] )", "#,0", "06_Escenarios_Futuros", None),
        ("Impacto Escenario vs Base (t)", "[Produccion Escenario Simulado (t)] - [Produccion Proyectada Base (t)]", "+#,0;-#,0;0", "06_Escenarios_Futuros", None),
        ("Impacto Escenario vs Base %", "DIVIDE ( [Impacto Escenario vs Base (t)], [Produccion Proyectada Base (t)] )", "+0.0%;-0.0%;0.0%", "06_Escenarios_Futuros", None),

        # 07_UI_Dinamica
        ("Color Semaforo WAPE", """
SWITCH (
    TRUE (),
    ISBLANK ( [WAPE %] ), "#64748B",
    [WAPE %] <= 0.12, "#0D7C66",
    [WAPE %] <= 0.20, "#D97706",
    "#C81E1E"
)
""", None, "07_UI_Dinamica", None),
        ("Titulo Dinamico Contexto", """
VAR PaisSel = COALESCE ( SELECTEDVALUE ( Dim_Pais[Pais] ), "Américas (6 países)" )
VAR GrupoSel = COALESCE ( SELECTEDVALUE ( Dim_Cultivo[Grupo] ), "Todos los grupos" )
VAR RangoAnios = MIN ( Dim_Anio[Anio] ) & "–" & MAX ( Dim_Anio[Anio] )
RETURN
    PaisSel & "  |  " & GrupoSel & "  |  " & RangoAnios
""", None, "07_UI_Dinamica", None),
        ("Badge Gobierno ML", """
"Modelo: " & [Modelo Ganador]
    & "  •  R² Hold-out: " & FORMAT ( [R2 Holdout Oficial], "0.0%" )
    & "  •  Actualizado: " & FORMAT ( [Ultima Ejecucion], "yyyy-MM-dd HH:mm" )
""", None, "07_UI_Dinamica", None),
    ]

    tm_body = [
        f"table Tabla_Medidas\n\tlineageTag: {det_uuid('tbl::Tabla_Medidas')}",
        "",
        *[_tmdl_measure(*m) + "\n" for m in measures],
        _tmdl_col("_Placeholder", "int64", "[_Placeholder]", hidden=True),
        "",
        _tmdl_calc_partition("Tabla_Medidas", 'ROW("_Placeholder", 1)'),
        "",
    ]
    write_text(tables_dir / "Tabla_Medidas.tmdl", "\n".join(tm_body))

    # --- relationships.tmdl ---
    rels = [
        ("Fact_Predicciones", "Pais", "Dim_Pais", "Pais"),
        ("Fact_Predicciones", "Cultivo", "Dim_Cultivo", "Cultivo"),
        ("Fact_Predicciones", "Anio", "Dim_Anio", "Anio"),
        ("Fact_Predicciones", "Fecha_Ejecucion", "Dim_Ejecucion", "Fecha_Ejecucion"),
        ("Fact_Factores", "Pais", "Dim_Pais", "Pais"),
        ("Fact_Factores", "Cultivo", "Dim_Cultivo", "Cultivo"),
        ("Fact_Factores", "Anio", "Dim_Anio", "Anio"),
        ("Fact_Metricas_Modelo", "Fecha_Ejecucion", "Dim_Ejecucion", "Fecha_Ejecucion"),
        ("Fact_Candidatos_Modelo", "Fecha_Ejecucion", "Dim_Ejecucion", "Fecha_Ejecucion"),
        ("Fact_Feature_Importance", "Fecha_Ejecucion", "Dim_Ejecucion", "Fecha_Ejecucion"),
    ]
    rel_blocks = []
    for ft, fc, tt, tc in rels:
        rid = det_uuid(f"rel::{ft}.{fc}->{tt}.{tc}")
        rel_blocks.append(
            f"relationship {rid}\n"
            f"\tfromColumn: {ft}.{fc}\n"
            f"\ttoColumn: {tt}.{tc}\n"
        )
    write_text(def_dir / "relationships.tmdl", "\n".join(rel_blocks))


# =====================================================================
# 2. REPORT (PBIR)
# =====================================================================

SCHEMA_REPORT = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/2.1.0/schema.json"
SCHEMA_VERSION = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json"
SCHEMA_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.1.0/schema.json"
SCHEMA_BOOKMARKS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json"
SCHEMA_BOOKMARK = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/1.4.0/schema.json"


def lit_str(v: str) -> dict:
    return {"expr": {"Literal": {"Value": f"'{v}'"}} }


def lit_bool(v: bool) -> dict:
    return {"expr": {"Literal": {"Value": "true" if v else "false"}}}


def lit_num(v) -> dict:
    return {"expr": {"Literal": {"Value": f"{v}D"}}}


def lit_int(v: int) -> dict:
    return {"expr": {"Literal": {"Value": f"{v}L"}}}


def solid_color(hex_color: str) -> dict:
    return {"solid": {"color": lit_str(hex_color)}}


def col_proj(entity: str, prop: str, display: str = None) -> dict:
    p = {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if display:
        p["displayName"] = display
    return p


def meas_proj(entity: str, prop: str, display: str = None) -> dict:
    p = {
        "field": {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if display:
        p["displayName"] = display
    return p


def card_container_style(title: str = None, subtitle: str = None,
                         bg: str = SURFACE, show_border: bool = True,
                         tooltip_page: str = None) -> dict:
    vco = {
        "background": [{"properties": {"show": lit_bool(True), "color": solid_color(bg), "transparency": lit_num(0)}}],
        "border": [{"properties": {"show": lit_bool(show_border), "color": solid_color(BORDER), "radius": lit_num(8)}}],
        "dropShadow": [{"properties": {
            "show": lit_bool(show_border),
            "color": solid_color(NAVY),
            "transparency": lit_num(92),
            "position": lit_str("Outer"),
            "preset": lit_str("Bottom"),
        }}],
    }
    if title is not None:
        vco["title"] = [{"properties": {
            "show": lit_bool(True),
            "text": lit_str(title),
            "fontColor": solid_color(NAVY),
            "fontSize": lit_num(11),
            "bold": lit_bool(True),
            "fontFamily": lit_str("Segoe UI Semibold"),
        }}]
    else:
        vco["title"] = [{"properties": {"show": lit_bool(False)}}]
    if subtitle:
        vco["subTitle"] = [{"properties": {
            "show": lit_bool(True),
            "text": lit_str(subtitle),
            "fontColor": solid_color(TEXT_MUTED),
            "fontSize": lit_num(9),
        }}]
    if tooltip_page:
        vco["visualTooltip"] = [{"properties": {
            "show": lit_bool(True),
            "type": lit_str("ReportPage"),
            "section": lit_str(tooltip_page),
        }}]
    return vco


def make_visual(name: str, vtype: str, x: float, y: float, w: float, h: float,
                z: int = 1000, query_state: dict = None, sort_def: dict = None,
                objects: dict = None, vco: dict = None, filter_config: dict = None,
                sync_group: dict = None) -> dict:
    visual_body = {"visualType": vtype}
    if query_state is not None:
        q = {"queryState": query_state}
        if sort_def:
            q["sortDefinition"] = sort_def
        visual_body["query"] = q
    if objects:
        visual_body["objects"] = objects
    if vco:
        visual_body["visualContainerObjects"] = vco
    if sync_group:
        visual_body["syncGroup"] = sync_group

    vc = {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": visual_body,
    }
    if filter_config:
        vc["filterConfig"] = filter_config
    return vc


def make_shape(name: str, x: float, y: float, w: float, h: float, z: int,
               fill_hex: str, border_hex: str = None, radius: int = 0) -> dict:
    objs = {
        "shape": [{"properties": {"tileShape": lit_str("rectangle"), "roundEdge": lit_int(radius)}}],
        "fill": [{"properties": {"show": lit_bool(True), "fillColor": solid_color(fill_hex), "transparency": lit_num(0)}}],
        "outline": [{"properties": {
            "show": lit_bool(border_hex is not None),
            "lineColor": solid_color(border_hex or fill_hex),
            "weight": lit_num(1),
        }}],
    }
    vco = {
        "background": [{"properties": {"show": lit_bool(False)}}],
        "border": [{"properties": {"show": lit_bool(False)}}],
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(name, "shape", x, y, w, h, z=z, objects=objs, vco=vco)


def make_textbox(name: str, x: float, y: float, w: float, h: float, z: int,
                 text: str, font_size: int = 14, color: str = NAVY, bold: bool = True,
                 bg: str = None) -> dict:
    objs = {
        "general": [{
            "properties": {
                "paragraphs": [{
                    "textRuns": [{
                        "value": text,
                        "textStyle": {
                            "fontFamily": "Segoe UI Semibold" if bold else "Segoe UI",
                            "fontSize": f"{font_size}pt",
                            "fontWeight": "bold" if bold else "normal",
                            "color": color,
                        },
                    }]
                }]
            }
        }]
    }
    vco = {
        "background": [{"properties": {"show": lit_bool(bg is not None), "color": solid_color(bg or SURFACE)}}],
        "border": [{"properties": {"show": lit_bool(False)}}],
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(name, "textbox", x, y, w, h, z=z, objects=objs, vco=vco)


def make_nav_button(name: str, x: float, y: float, w: float, h: float, z: int,
                    label: str, target_page: str, active: bool = False) -> dict:
    fill_color = TEAL if active else NAVY
    objs = {
        "icon": [{"properties": {"shapeType": lit_str("blank")}}],
        "text": [{"properties": {
            "show": lit_bool(True),
            "text": lit_str(label),
            "fontColor": solid_color("#FFFFFF" if active else "#CBD5E1"),
            "fontSize": lit_num(9),
            "bold": lit_bool(active),
            "fontFamily": lit_str("Segoe UI Semibold"),
            "horizontalAlignment": lit_str("center"),
        }}],
        "fill": [{"properties": {"show": lit_bool(True), "fillColor": solid_color(fill_color), "transparency": lit_num(0)}}],
        "outline": [{"properties": {"show": lit_bool(False)}}],
    }
    vco = {
        "background": [{"properties": {"show": lit_bool(False)}}],
        "border": [{"properties": {"show": lit_bool(False)}}],
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
        "visualLink": [{"properties": {
            "show": lit_bool(True),
            "type": lit_str("PageNavigation"),
            "navigationSection": lit_str(target_page),
        }}],
    }
    return make_visual(name, "actionButton", x, y, w, h, z=z, objects=objs, vco=vco)


def make_kpi_card(name: str, x: float, y: float, w: float, h: float, z: int,
                  measure_name: str, label: str, accent: str = NAVY,
                  font_size: int = 22) -> list:
    accent_bar = make_shape(f"{name}_bar", x, y, w, 4, z + 1, accent, radius=0)
    card = make_visual(
        name, "card", x, y, w, h, z=z,
        query_state={"Values": {"projections": [meas_proj("Tabla_Medidas", measure_name, display=label)]}},
        objects={
            "labels": [{"properties": {
                "color": solid_color(NAVY),
                "fontSize": lit_num(font_size),
                "bold": lit_bool(True),
                "fontFamily": lit_str("DIN"),
            }}],
            "categoryLabels": [{"properties": {
                "show": lit_bool(True),
                "color": solid_color(TEXT_MUTED),
                "fontSize": lit_num(9),
                "fontFamily": lit_str("Segoe UI Semibold"),
            }}],
        },
        vco=card_container_style(title=None, bg=SURFACE, show_border=True),
    )
    return [card, accent_bar]


def make_slicer(name: str, x: float, y: float, w: float, h: float, z: int,
                entity: str, prop: str, header: str, mode: str = "Dropdown",
                sync_name: str = None, bg: str = SURFACE) -> dict:
    objs = {
        "data": [{"properties": {"mode": lit_str(mode)}}],
        "header": [{"properties": {
            "show": lit_bool(True),
            "text": lit_str(header),
            "fontColor": solid_color(NAVY),
            "textSize": lit_num(9),
            "bold": lit_bool(True),
        }}],
        "items": [{"properties": {"fontColor": solid_color(TEXT_MAIN), "textSize": lit_num(9)}}],
    }
    vco = card_container_style(title=None, bg=bg, show_border=True)
    sync = {"groupName": sync_name, "fieldChanges": True, "filterChanges": True} if sync_name else None
    return make_visual(
        name, "slicer", x, y, w, h, z=z,
        query_state={"Values": {"projections": [col_proj(entity, prop)]}},
        objects=objs, vco=vco, sync_group=sync,
    )


def make_chrome(page_id: str, page_title: str, include_global_slicers: bool = True) -> list:
    """Construye la barra lateral Navy + cabecera ejecutiva + slicers sincronizados."""
    visuals = []
    # Sidebar Navy
    visuals.append(make_shape("nav_bg", 0, 0, 84, 720, 100, NAVY))
    visuals.append(make_textbox("nav_brand", 4, 14, 76, 36, 110, "BPA\nAGRI-AI", font_size=11, color="#FFFFFF", bold=True))

    nav_items = [
        ("p01_exec", "Executive"),
        ("p02_model", "Model ML"),
        ("p03_crops", "Cultivos"),
        ("p04_country", "Países"),
        ("p05_drivers", "Factores"),
        ("p06_scenarios", "Escenarios"),
    ]
    for idx, (pid, lbl) in enumerate(nav_items):
        visuals.append(make_nav_button(
            f"nav_{pid}", 6, 72 + idx * 54, 72, 44, 120 + idx,
            lbl, pid, active=(pid == page_id),
        ))

    # Top Header Bar
    visuals.append(make_shape("hdr_bg", 84, 0, 1196, 58, 100, SURFACE, border_hex=BORDER))
    visuals.append(make_textbox("hdr_title", 100, 6, 360, 26, 110, page_title, font_size=14, color=NAVY, bold=True))
    # Dynamic badge (Modelo + R2 + Fecha)
    visuals.append(make_visual(
        "hdr_badge", "card", 100, 30, 560, 24, z=115,
        query_state={"Values": {"projections": [meas_proj("Tabla_Medidas", "Badge Gobierno ML")]}},
        objects={
            "labels": [{"properties": {"color": solid_color(TEXT_MUTED), "fontSize": lit_num(9), "fontFamily": lit_str("Segoe UI")}}],
            "categoryLabels": [{"properties": {"show": lit_bool(False)}}],
        },
        vco={"background": [{"properties": {"show": lit_bool(False)}}], "border": [{"properties": {"show": lit_bool(False)}}],
             "visualHeader": [{"properties": {"show": lit_bool(False)}}]},
    ))

    if include_global_slicers:
        visuals.append(make_slicer("slc_pais", 760, 4, 165, 50, 200, "Dim_Pais", "Pais", "País", "Dropdown", "sync_pais"))
        visuals.append(make_slicer("slc_grupo", 935, 4, 165, 50, 201, "Dim_Cultivo", "Grupo", "Grupo", "Dropdown", "sync_grupo"))
        visuals.append(make_slicer("slc_anio", 1110, 4, 158, 50, 202, "Dim_Anio", "Anio", "Año", "Dropdown", "sync_anio"))

    return visuals


def write_page(page_id: str, display_name: str, visuals: list, width: int = 1280, height: int = 720,
               page_type: str = None, visibility: str = None, page_binding: dict = None):
    pdir = RPT_DIR / "definition" / "pages" / page_id
    page_obj = {
        "$schema": SCHEMA_PAGE,
        "name": page_id,
        "displayName": display_name,
        "displayOption": "FitToPage",
        "height": height,
        "width": width,
        "objects": {
            "background": [{"properties": {"color": solid_color(CANVAS_BG), "transparency": lit_num(0)}}],
        },
    }
    if page_type:
        page_obj["type"] = page_type
    if visibility:
        page_obj["visibility"] = visibility
    if page_binding:
        page_obj["pageBinding"] = page_binding

    write_json(pdir / "page.json", page_obj)
    for v in visuals:
        write_json(pdir / "visuals" / v["name"] / "visual.json", v)


def build_report():
    # definition.pbir
    write_json(RPT_DIR / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {
            "byPath": {"path": f"../{PROJECT_NAME}.SemanticModel"}
        },
    })

    # BaseTheme (copiado desde la instalación local de Power BI Desktop)
    base_theme_dst = RPT_DIR / "StaticResources" / "SharedResources" / "BaseThemes" / "CY24SU10.json"
    base_theme_dst.parent.mkdir(parents=True, exist_ok=True)
    pbi_base_candidates = sorted(
        Path(r"C:\Program Files\WindowsApps").glob(
            "Microsoft.MicrosoftPowerBIDesktop_*/bin/WebView2Resources/minerva/sharedresources/BaseThemes/CY24SU10.json"
        )
    )
    if pbi_base_candidates:
        shutil.copyfile(pbi_base_candidates[-1], base_theme_dst)
    else:
        write_json(base_theme_dst, {"name": "CY24SU10"})

    # Custom corporate theme (100% schema-safe)
    theme = {
        "name": "BPA Executive Agri-AI",
        "dataColors": [NAVY, TEAL, BLUE, AMBER, TEXT_MUTED, "#0891B2", "#7C3AED", CRIMSON],
        "background": SURFACE,
        "foreground": TEXT_MAIN,
        "tableAccent": NAVY,
        "good": TEAL,
        "neutral": AMBER,
        "bad": CRIMSON,
        "textClasses": {
            "callout": {"fontSize": 22, "fontFace": "DIN", "color": NAVY},
            "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": NAVY},
            "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": NAVY},
            "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": TEXT_MUTED},
        },
    }
    write_json(RPT_DIR / "StaticResources" / "RegisteredResources" / "theme_bpa_executive.json", theme)

    # definition/version.json
    write_json(RPT_DIR / "definition" / "version.json", {
        "$schema": SCHEMA_VERSION,
        "version": "2.0.0",
    })

    # definition/report.json
    write_json(RPT_DIR / "definition" / "report.json", {
        "$schema": SCHEMA_REPORT,
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": "5.59",
                "type": "SharedResources",
            },
            "customTheme": {
                "name": "theme_bpa_executive",
                "reportVersionAtImport": "5.59",
                "type": "RegisteredResources",
            },
        },
        "resourcePackages": [
            {
                "name": "SharedResources",
                "type": "SharedResources",
                "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}],
            },
            {
                "name": "RegisteredResources",
                "type": "RegisteredResources",
                "items": [{"name": "theme_bpa_executive", "path": "theme_bpa_executive.json", "type": "CustomTheme"}],
            },
        ],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "defaultFilterActionIsDataFilter": True,
            "useEnhancedTooltips": True,
            "exportDataMode": "AllowSummarized",
        },
    })

    # -----------------------------------------------------------------
    # PÁGINA 01: EXECUTIVE SUMMARY
    # -----------------------------------------------------------------
    p1 = make_chrome("p01_exec", "01 | Executive Summary — Predicción Agrícola")
    p1 += make_kpi_card("kpi_real", 100, 72, 224, 92, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", NAVY)
    p1 += make_kpi_card("kpi_pred", 336, 72, 224, 92, 302, "Produccion Predicha (t)", "PRODUCCIÓN PREDICHA (t)", TEAL)
    p1 += make_kpi_card("kpi_prec", 572, 72, 224, 92, 304, "Precision Modelo %", "PRECISIÓN GLOBAL (1 - WAPE)", TEAL)
    p1 += make_kpi_card("kpi_r2", 808, 72, 224, 92, 306, "R2 Holdout Oficial", "R² HOLD-OUT VALIDACIÓN", BLUE)
    p1 += make_kpi_card("kpi_cov", 1044, 72, 224, 92, 308, "Cobertura +-20%", "COBERTURA ERROR ±20%", AMBER)

    # Hero Line Chart: Real vs Predicha por Año
    p1.append(make_visual(
        "p1_line_hist", "lineChart", 100, 178, 760, 260, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Producción Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        vco=card_container_style("Evolución Histórica: Producción Real vs Predicha (2002–2024)",
                                 "Escala en toneladas • Comparativa anual agregada", tooltip_page="tt_resumen"),
    ))

    # Bar Chart: Producción por País
    p1.append(make_visual(
        "p1_bar_pais", "clusteredBarChart", 872, 178, 396, 260, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        vco=card_container_style("Producción Real por País", "Ordenado de mayor a menor volumen", tooltip_page="tt_resumen"),
    ))

    # Bottom Left: Top Cultivos Real vs Predicha
    p1.append(make_visual(
        "p1_bar_cult", "clusteredBarChart", 100, 450, 575, 256, z=402,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo", "Cultivo")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        vco=card_container_style("Principales Cultivos: Real vs Predicha (t)", "Clic derecho en un cultivo → Drill-through", tooltip_page="tt_resumen"),
    ))

    # Bottom Right: Tabla de Desviaciones / Resumen por Grupo
    p1.append(make_visual(
        "p1_tbl_alertas", "tableEx", 687, 450, 581, 256, z=403,
        query_state={
            "Values": {"projections": [
                col_proj("Dim_Pais", "Pais", "País"),
                col_proj("Dim_Cultivo", "Grupo", "Grupo"),
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
                meas_proj("Tabla_Medidas", "WAPE %", "WAPE %"),
                meas_proj("Tabla_Medidas", "Cobertura +-20%", "Cob. ±20%"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Error Absoluto (t)")["field"], "direction": "Descending"}]},
        vco=card_container_style("Control de Desviaciones por País y Grupo", "Ordenado por error absoluto acumulado"),
    ))
    write_page("p01_exec", "01 | Executive Summary", p1)

    # -----------------------------------------------------------------
    # PÁGINA 02: MODEL GOVERNANCE & PRECISION
    # -----------------------------------------------------------------
    p2 = make_chrome("p02_model", "02 | Model Governance & Precision — Calidad ML")
    p2 += make_kpi_card("p2_r2", 100, 72, 224, 90, 300, "R2 Holdout Oficial", "R² HOLD-OUT OFICIAL", TEAL)
    p2 += make_kpi_card("p2_rmse", 336, 72, 224, 90, 302, "RMSE Holdout Oficial (t)", "RMSE HOLD-OUT (t)", NAVY)
    p2 += make_kpi_card("p2_wape", 572, 72, 224, 90, 304, "WAPE %", "WAPE FILTRADO %", AMBER)
    p2 += make_kpi_card("p2_cands", 808, 72, 224, 90, 306, "Candidatos en Rango Valido", "CANDIDATOS EN RANGO [0.78–0.95]", BLUE)
    p2.append(make_slicer("p2_slc_conj", 1044, 72, 224, 90, 310, "Fact_Predicciones", "Conjunto_Seleccion", "Conjunto Selección", "Basic"))

    # Scatter: Real vs Predicha por Cultivo
    p2.append(make_visual(
        "p2_scatter", "scatterChart", 100, 174, 580, 265, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo")]},
            "X": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)")]},
            "Size": {"projections": [meas_proj("Tabla_Medidas", "Error Absoluto (t)")]},
            "Series": {"projections": [col_proj("Dim_Cultivo", "Grupo")]},
        },
        vco=card_container_style("Dispersión Real vs Predicha por Cultivo", "Tamaño = Error Absoluto • Color = Grupo"),
    ))

    # Benchmark de Candidatos ML (filtrado a R2 > 0)
    r2_pos_filter = {
        "filters": [{
            "name": "flt_r2_pos",
            "field": col_proj("Fact_Candidatos_Modelo", "R2")["field"],
            "type": "Advanced",
            "filter": {
                "Version": 2,
                "From": [{"Name": "f", "Entity": "Fact_Candidatos_Modelo", "Type": 0}],
                "Where": [{
                    "Condition": {
                        "Comparison": {
                            "ComparisonKind": 1,
                            "Left": {"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": "R2"}},
                            "Right": {"Literal": {"Value": "0D"}},
                        }
                    }
                }],
            },
        }]
    }
    p2.append(make_visual(
        "p2_bar_cands", "clusteredBarChart", 692, 174, 576, 265, z=401,
        query_state={
            "Category": {"projections": [col_proj("Fact_Candidatos_Modelo", "Modelo", "Modelo Candidato")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "R2 Candidato", "R² Validación")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "R2 Candidato")["field"], "direction": "Descending"}]},
        filter_config=r2_pos_filter,
        vco=card_container_style("Benchmark de Modelos Candidatos (R² > 0)", "Regla del pipeline: mejor R² en [0.78, 0.95]"),
    ))

    # Matrix Heatmap WAPE: Grupo x País
    p2.append(make_visual(
        "p2_mtx_wape", "pivotTable", 100, 451, 580, 255, z=402,
        query_state={
            "Rows": {"projections": [col_proj("Dim_Cultivo", "Grupo", "Grupo")]},
            "Columns": {"projections": [col_proj("Dim_Pais", "Pais", "País")]},
            "Values": {"projections": [meas_proj("Tabla_Medidas", "WAPE %", "WAPE %")]},
        },
        vco=card_container_style("Matriz de Error WAPE % — Grupo × País", "Identificación de focos de error por segmento"),
    ))

    # Tabla Gobierno ML: Métricas oficiales (Hold-out vs Completo)
    p2.append(make_visual(
        "p2_tbl_metrics", "tableEx", 692, 451, 576, 255, z=403,
        query_state={
            "Values": {"projections": [
                col_proj("Fact_Metricas_Modelo", "Modelo", "Modelo Ganador"),
                col_proj("Fact_Metricas_Modelo", "Conjunto", "Conjunto"),
                col_proj("Fact_Metricas_Modelo", "N_Registros", "N"),
                col_proj("Fact_Metricas_Modelo", "R2", "R²"),
                col_proj("Fact_Metricas_Modelo", "RMSE", "RMSE (t)"),
                col_proj("Fact_Metricas_Modelo", "WAPE_Pct", "WAPE %"),
            ]},
        },
        vco=card_container_style("Auditoría de Entrenamiento (Hold-out vs In-Sample)",
                                 "La métrica honesta es Validacion_holdout_seleccion (el modelo final se reentrena con el 100%)"),
    ))
    write_page("p02_model", "02 | Model Governance", p2)

    # -----------------------------------------------------------------
    # PÁGINA 03: CROP PORTFOLIO
    # -----------------------------------------------------------------
    p3 = make_chrome("p03_crops", "03 | Crop Portfolio — Análisis por Cultivo y Grupo")
    p3 += make_kpi_card("p3_real", 100, 72, 282, 88, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", NAVY)
    p3 += make_kpi_card("p3_rend", 394, 72, 282, 88, 302, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO MEDIO (t/ha)", TEAL)
    p3 += make_kpi_card("p3_wape", 688, 72, 282, 88, 304, "WAPE %", "WAPE PORTAFOLIO %", AMBER)
    p3 += make_kpi_card("p3_cov", 982, 72, 286, 88, 306, "Cobertura +-20%", "COBERTURA ±20%", BLUE)

    # Combo Chart Pareto por Cultivo
    p3.append(make_visual(
        "p3_pareto", "lineClusteredColumnComboChart", 100, 172, 720, 260, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo", "Cultivo")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)")]},
            "Y2": {"projections": [meas_proj("Tabla_Medidas", "Produccion Acumulada Pareto %", "% Acumulado")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        vco=card_container_style("Concentración Pareto de Producción por Cultivo", "Sugar cane, Maize y Soya beans lideran el volumen"),
    ))

    # Treemap por Grupo
    p3.append(make_visual(
        "p3_tree", "treemap", 832, 172, 436, 260, z=401,
        query_state={
            "Group": {"projections": [col_proj("Dim_Cultivo", "Grupo", "Grupo")]},
            "Values": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)")]},
        },
        vco=card_container_style("Composición por Grupo de Cultivos", "Nota: 'Others' incluye Sugar cane", tooltip_page="tt_resumen"),
    ))

    # Tabla Detallada de Cultivos
    p3.append(make_visual(
        "p3_tbl_crops", "tableEx", 100, 444, 1168, 262, z=402,
        query_state={
            "Values": {"projections": [
                col_proj("Dim_Cultivo", "Grupo", "Grupo"),
                col_proj("Dim_Cultivo", "Cultivo", "Cultivo"),
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Producción Predicha (t)"),
                meas_proj("Tabla_Medidas", "Rendimiento Efectivo (t/ha)", "Rendimiento (t/ha)"),
                meas_proj("Tabla_Medidas", "WAPE %", "WAPE %"),
                meas_proj("Tabla_Medidas", "Cobertura +-20%", "Cobertura ±20%"),
                meas_proj("Tabla_Medidas", "Share Produccion %", "Share %"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        vco=card_container_style("Detalle Ejecutivo por Cultivo (92 Cultivos)", "Clic derecho en una fila → Obtener detalles (Drill-through)"),
    ))
    write_page("p03_crops", "03 | Crop Portfolio", p3)

    # -----------------------------------------------------------------
    # PÁGINA 04: COUNTRY & REGIONAL
    # -----------------------------------------------------------------
    p4 = make_chrome("p04_country", "04 | Country & Regional — Desempeño Geográfico")
    p4 += make_kpi_card("p4_real", 100, 72, 282, 88, 300, "Produccion Real (t)", "PRODUCCIÓN REGIONAL (t)", NAVY)
    p4 += make_kpi_card("p4_prec", 394, 72, 282, 88, 302, "Precision Modelo %", "PRECISIÓN REGIONAL", TEAL)
    p4 += make_kpi_card("p4_rend", 688, 72, 282, 88, 304, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO MEDIO (t/ha)", BLUE)
    p4 += make_kpi_card("p4_cagr", 982, 72, 286, 88, 306, "CAGR Historico %", "CAGR HISTÓRICO", AMBER)

    # Clustered Bar: Real vs Predicha por País
    p4.append(make_visual(
        "p4_bar_ctry", "clusteredBarChart", 100, 172, 470, 262, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        vco=card_container_style("Ranking por País: Producción Real vs Predicha", "Brasil y EE. UU. concentran ~87% del volumen", tooltip_page="tt_resumen"),
    ))

    # Small Multiples Line Chart por País
    p4.append(make_visual(
        "p4_sm_ctry", "lineChart", 582, 172, 686, 262, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
            "Rows": {"projections": [col_proj("Dim_Pais", "Pais")]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        vco=card_container_style("Tendencia Histórica por País (Small Multiples 2002–2024)", "Comparativa temporal desagregada por mercado"),
    ))

    # Matrix País x Grupo
    p4.append(make_visual(
        "p4_mtx_ctry", "pivotTable", 100, 446, 1168, 260, z=402,
        query_state={
            "Rows": {"projections": [col_proj("Dim_Pais", "Subregion", "Subregión"), col_proj("Dim_Pais", "Pais", "País")]},
            "Columns": {"projections": [col_proj("Dim_Cultivo", "Grupo", "Grupo")]},
            "Values": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "WAPE %", "WAPE %"),
            ]},
        },
        vco=card_container_style("Matriz Estratégica: Subregión / País × Grupo de Cultivo", "Producción Real (t) y precisión WAPE %"),
    ))
    write_page("p04_country", "04 | Country & Regional", p4)

    # -----------------------------------------------------------------
    # PÁGINA 05: PRODUCTION DRIVERS
    # -----------------------------------------------------------------
    p5 = make_chrome("p05_drivers", "05 | Production Drivers — Factores Agronómicos y ML")
    p5 += make_kpi_card("p5_area", 100, 72, 282, 88, 300, "Area Cosechada (ha)", "ÁREA COSECHADA (ha)", NAVY)
    p5 += make_kpi_card("p5_rend", 394, 72, 282, 88, 302, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO EFECTIVO (t/ha)", TEAL)
    p5 += make_kpi_card("p5_temp", 688, 72, 282, 88, 304, "Anomalia Termica Media (C)", "ANOMALÍA TÉRMICA MEDIA (°C)", CRIMSON)
    p5 += make_kpi_card("p5_ins", 982, 72, 286, 88, 306, "Intensidad Insumos por ha", "INTENSIDAD INSUMOS / ha", AMBER)

    # Importancia de Features (del modelo ganador)
    p5.append(make_visual(
        "p5_bar_fi", "clusteredBarChart", 100, 172, 540, 262, z=400,
        query_state={
            "Category": {"projections": [col_proj("Fact_Feature_Importance", "Feature", "Feature")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Importancia Feature %", "Peso en Modelo")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Importancia Feature %")["field"], "direction": "Descending"}]},
        vco=card_container_style("Importancia de Variables — Modelo Ganador (ML)",
                                 "MAP (43%), Insecticides (24%) y Área Cosechada (24%) concentran el 90%"),
    ))

    # Scatter: Área Cosechada vs Producción Real
    p5.append(make_visual(
        "p5_scat_area", "scatterChart", 652, 172, 616, 262, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo")]},
            "X": {"projections": [meas_proj("Tabla_Medidas", "Area Cosechada (ha)")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)")]},
            "Series": {"projections": [col_proj("Dim_Pais", "Pais")]},
        },
        vco=card_container_style("Relación Área Cosechada (ha) vs Producción Real (t)", "Dispersión por cultivo y país"),
    ))

    # Combo: Anomalía Térmica vs Rendimiento
    p5.append(make_visual(
        "p5_combo_clima", "lineClusteredColumnComboChart", 100, 446, 580, 260, z=402,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Anomalia Termica Media (C)", "Cambio Temp. (°C)")]},
            "Y2": {"projections": [meas_proj("Tabla_Medidas", "Rendimiento Efectivo (t/ha)", "Rendimiento (t/ha)")]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        vco=card_container_style("Anomalía Térmica (°C) vs Rendimiento Agrícola (t/ha)", "Tendencia climática anual 2002–2024"),
    ))

    # Bar: Fertilizantes vs Pesticidas Clave por País
    p5.append(make_visual(
        "p5_bar_ins", "clusteredBarChart", 692, 446, 576, 260, z=403,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Fertilizantes Clave Total", "Fertilizantes Clave"),
                meas_proj("Tabla_Medidas", "Pesticidas Clave Total", "Pesticidas Clave"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Fertilizantes Clave Total")["field"], "direction": "Descending"}]},
        vco=card_container_style("Uso Estándar de Fertilizantes y Pesticidas Clave por País", "Volumen ponderado al área cosechada"),
    ))
    write_page("p05_drivers", "05 | Production Drivers", p5)

    # -----------------------------------------------------------------
    # PÁGINA 06: FUTURE SCENARIOS (WHAT-IF 2025-2030)
    # -----------------------------------------------------------------
    p6 = make_chrome("p06_scenarios", "06 | Future Scenarios — Simulador What-If (2025–2030)")

    # Panel izquierdo What-If
    p6.append(make_shape("p6_panel", 100, 72, 270, 634, 150, PANEL_BG, border_hex=BORDER, radius=8))
    p6.append(make_textbox("p6_panel_hdr", 114, 84, 242, 28, 160, "PALANCAS DE SIMULACIÓN", font_size=11, color=NAVY, bold=True))
    p6.append(make_slicer("p6_slc_area", 114, 120, 242, 130, 210, "Param_Var_Area", "Var_Area", "Variación Área Cosechada (%)", "Dropdown", bg=SURFACE))
    p6.append(make_slicer("p6_slc_ins", 114, 264, 242, 130, 211, "Param_Var_Insumos", "Var_Insumos", "Variación Insumos Fert./Pest. (%)", "Dropdown", bg=SURFACE))
    p6.append(make_slicer("p6_slc_cli", 114, 408, 242, 130, 212, "Param_Shock_Climatico", "Shock_Climatico", "Shock Climático Rendimiento (%)", "Dropdown", bg=SURFACE))
    p6.append(make_textbox(
        "p6_note", 114, 554, 242, 138, 165,
        "Nota metodológica:\nSimulación paramétrica sobre la línea base del último año predicho + CAGR histórico.\nBanda de incertidumbre calculada con ±WAPE histórico.\nNo constituye predicción ML ex-ante.",
        font_size=8, color=TEXT_MUTED, bold=False, bg=SURFACE,
    ))

    # Derecha: KPIs + Proyección + Impacto por País
    p6 += make_kpi_card("p6_kpi_base", 384, 72, 286, 92, 300, "Produccion Proyectada Base (t)", "PROYECCIÓN BASE 2025–2030 (t)", NAVY)
    p6 += make_kpi_card("p6_kpi_sim", 682, 72, 286, 92, 302, "Produccion Escenario Simulado (t)", "ESCENARIO SIMULADO 2025–2030 (t)", TEAL)
    p6 += make_kpi_card("p6_kpi_imp", 980, 72, 288, 92, 304, "Impacto Escenario vs Base %", "IMPACTO ESCENARIO vs BASE %", AMBER)

    p6.append(make_visual(
        "p6_line_proj", "lineChart", 384, 178, 884, 268, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Horizonte_Futuro", "Anio", "Año Futuro")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Proyectada Base (t)", "Base CAGR (t)"),
                meas_proj("Tabla_Medidas", "Produccion Escenario Simulado (t)", "Escenario Simulado (t)"),
                meas_proj("Tabla_Medidas", "Banda Superior Escenario (t)", "Banda Superior (+WAPE)"),
                meas_proj("Tabla_Medidas", "Banda Inferior Escenario (t)", "Banda Inferior (-WAPE)"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Horizonte_Futuro", "Anio")["field"], "direction": "Ascending"}]},
        vco=card_container_style("Trayectoria Proyectada 2025–2030 con Banda de Incertidumbre (±WAPE)",
                                 "Ajusta los parámetros de la izquierda para simular escenarios"),
    ))

    p6.append(make_visual(
        "p6_bar_imp", "clusteredBarChart", 384, 458, 884, 248, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Proyectada Base (t)", "Base (t)"),
                meas_proj("Tabla_Medidas", "Produccion Escenario Simulado (t)", "Simulado (t)"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Escenario Simulado (t)")["field"], "direction": "Descending"}]},
        vco=card_container_style("Impacto del Escenario por País (2025–2030 Acumulado)", "Comparativa Base vs Simulado"),
    ))
    write_page("p06_scenarios", "06 | Future Scenarios", p6)

    # -----------------------------------------------------------------
    # TOOLTIP PERSONALIZADO: TT_ResumenEntidad (320 x 210)
    # -----------------------------------------------------------------
    tt = []
    tt += make_kpi_card("tt_real", 8, 8, 98, 64, 100, "Produccion Real (t)", "Real (t)", NAVY, font_size=12)
    tt += make_kpi_card("tt_pred", 111, 8, 98, 64, 102, "Produccion Predicha (t)", "Predicha (t)", TEAL, font_size=12)
    tt += make_kpi_card("tt_wape", 214, 8, 98, 64, 104, "WAPE %", "WAPE %", AMBER, font_size=12)
    tt.append(make_visual(
        "tt_spark", "lineChart", 8, 78, 304, 124, z=110,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        vco=card_container_style("Tendencia 2002–2024", bg=SURFACE, show_border=True),
    ))
    write_page(
        "tt_resumen", "TT_Resumen_Entidad", tt, width=320, height=210,
        page_type="Tooltip", visibility="HiddenInViewMode",
        page_binding={"name": det_uuid("pb::tt_resumen"), "type": "Tooltip"},
    )

    # -----------------------------------------------------------------
    # DRILL-THROUGH: DT_DetalleCultivoPais
    # -----------------------------------------------------------------
    dt = make_chrome("dt_detalle", "Detalle Drill-Through — Cultivo / País", include_global_slicers=False)
    dt.append(make_visual(
        "dt_back", "actionButton", 1150, 10, 114, 38, z=250,
        objects={
            "icon": [{"properties": {"shapeType": lit_str("back")}}],
            "text": [{"properties": {"show": lit_bool(True), "text": lit_str("Volver"), "fontColor": solid_color("#FFFFFF"), "fontSize": lit_num(10)}}],
            "fill": [{"properties": {"show": lit_bool(True), "fillColor": solid_color(NAVY), "transparency": lit_num(0)}}],
        },
        vco={"background": [{"properties": {"show": lit_bool(False)}}], "border": [{"properties": {"show": lit_bool(False)}}],
             "visualLink": [{"properties": {"show": lit_bool(True), "type": lit_str("Back")}}]},
    ))
    dt += make_kpi_card("dt_real", 100, 72, 282, 88, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", NAVY)
    dt += make_kpi_card("dt_pred", 394, 72, 282, 88, 302, "Produccion Predicha (t)", "PRODUCCIÓN PREDICHA (t)", TEAL)
    dt += make_kpi_card("dt_wape", 688, 72, 282, 88, 304, "WAPE %", "WAPE %", AMBER)
    dt += make_kpi_card("dt_rend", 982, 72, 286, 88, 306, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO (t/ha)", BLUE)
    dt.append(make_visual(
        "dt_line", "lineChart", 100, 174, 1168, 250, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año")]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        vco=card_container_style("Serie Histórica Anual (Real vs Predicha)"),
    ))
    dt.append(make_visual(
        "dt_tbl", "tableEx", 100, 436, 1168, 270, z=401,
        query_state={
            "Values": {"projections": [
                col_proj("Dim_Anio", "Anio", "Año"),
                col_proj("Dim_Pais", "Pais", "País"),
                col_proj("Dim_Cultivo", "Cultivo", "Cultivo"),
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
                meas_proj("Tabla_Medidas", "Error Neto (t)", "Error (t)"),
                meas_proj("Tabla_Medidas", "WAPE %", "WAPE %"),
                meas_proj("Tabla_Medidas", "Area Cosechada (ha)", "Área (ha)"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Descending"}]},
        vco=card_container_style("Registro Anual Detallado"),
    ))
    write_page(
        "dt_detalle", "Detalle Cultivo-País", dt,
        page_type="Drillthrough", visibility="HiddenInViewMode",
        page_binding={
            "name": det_uuid("pb::dt_detalle"),
            "type": "Drillthrough",
            "parameters": [
                {"name": "param_cultivo", "fieldExpr": col_proj("Dim_Cultivo", "Cultivo")["field"]},
                {"name": "param_pais", "fieldExpr": col_proj("Dim_Pais", "Pais")["field"]},
            ],
        },
    )

    # pages.json
    write_json(RPT_DIR / "definition" / "pages" / "pages.json", {
        "$schema": SCHEMA_PAGES,
        "pageOrder": [
            "p01_exec", "p02_model", "p03_crops", "p04_country",
            "p05_drivers", "p06_scenarios", "tt_resumen", "dt_detalle",
        ],
        "activePageName": "p01_exec",
    })

    # Bookmarks ejecutivos
    bm_dir = RPT_DIR / "definition" / "bookmarks"
    write_json(bm_dir / "bookmarks.json", {
        "$schema": SCHEMA_BOOKMARKS,
        "items": [
            {"name": "bm_vista_ejecutiva"},
            {"name": "bm_calidad_modelo"},
            {"name": "bm_escenarios_futuros"},
        ],
    })
    for bname, bdisp, sec in [
        ("bm_vista_ejecutiva", "Vista Ejecutiva (Reset)", "p01_exec"),
        ("bm_calidad_modelo", "Gobierno ML (Validación)", "p02_model"),
        ("bm_escenarios_futuros", "Escenarios Futuros 2025-2030", "p06_scenarios"),
    ]:
        write_json(bm_dir / f"{bname}.bookmark.json", {
            "$schema": SCHEMA_BOOKMARK,
            "displayName": bdisp,
            "name": bname,
            "options": {"suppressDisplay": True},
            "explorationState": {
                "version": "1.3",
                "activeSection": sec,
                "sections": {sec: {"visualContainers": {}}},
            },
        })


def build_pbip():
    if PBI_ROOT.exists():
        shutil.rmtree(PBI_ROOT)
    PBI_ROOT.mkdir(parents=True, exist_ok=True)

    write_json(PBI_ROOT / f"{PROJECT_NAME}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{PROJECT_NAME}.Report"}}],
        "settings": {"enableAutoRecovery": True},
    })

    build_semantic_model()
    build_report()
    print(f"Proyecto Power BI generado correctamente en: {PBI_ROOT / (PROJECT_NAME + '.pbip')}")


if __name__ == "__main__":
    build_pbip()
