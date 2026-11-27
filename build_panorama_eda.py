"""Add the EDA exploration and strategy to 01 | Panorama (AgriDecision).

The EDA charts are computed from Outputs/df_eda.csv (the notebook EDA dataset).
Panorama keeps its three overview charts; the static insight text boxes are
replaced by the EDA strategy strip and three exploration charts.
"""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import pandas as pd

import build_powerbi_report as br
from create_powerbi_v2 import C, normalize_fonts

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "Outputs" / "df_eda.csv"
PBI = ROOT / "BPA_PowerBI_V2" / "powerbi"
MODEL = PBI / "BPA_AgriDecision.SemanticModel" / "definition"
PAGE = PBI / "BPA_AgriDecision.Report" / "definition" / "pages" / "v1_overview"

GROUPS = {
    "Fruit": "Frutas", "Vegetables": "Hortalizas", "Others": "Otros", "Cereals": "Cereales",
    "Oilseeds": "Oleaginosas", "Pulses": "Legumbres", "Nuts": "Frutos secos", "Tobacco": "Tabaco",
    "Natural Rubber": "Caucho natural", "Textile Fibres": "Fibras textiles",
}
RANGES = ["<10 t", "10–100 t", "100 t–1 kt", "1–10 kt", "10–100 kt", "100 kt–1 Mt", "1–10 Mt", "10–100 Mt", "100 Mt–1 Gt"]
REMOVED_VISUALS = ["key_message", "caution_chip"]
Y_TOP, H_TOP = 200, 222
Y_STRIP, H_STRIP = 430, 40
Y_EDA, H_EDA = 478, 214
X0, CONTENT_W, GUT = 112, 1148, 16
STRATEGY = [
    ("1 · INTEGRACIÓN", "6 fuentes FAOSTAT por país-año"),
    ("2 · LIMPIEZA", "≥2002 · nulos ≥65 % · duplicados · cultivos raros"),
    ("3 · EXPLORACIÓN", "Distribuciones y dispersión vs. producción"),
    ("4 · CORRELACIÓN", "Pearson · Spearman · Kendall · Pearson-log"),
    ("5 · SELECCIÓN", "Spearman |ρ| ≥ 0.70 → 15 variables"),
]


def aggregates() -> dict[str, list[tuple]]:
    data = pd.read_csv(DATA, encoding="utf-8")
    groups = data["Agrupacion"].map(GROUPS)
    if groups.isna().any():
        raise ValueError(f"Agrupación sin traducción: {sorted(data.loc[groups.isna(), 'Agrupacion'].unique())}")
    counts = groups.value_counts()
    production = data["Produccion (t)"]
    bins = production.clip(lower=1).map(lambda v: min(max(int(math.floor(math.log10(v))), 0), len(RANGES) - 1))
    ranges = bins.value_counts().sort_index()
    crops = data.groupby("Cultivo")[["Area Cosechada (ha)", "Produccion (t)"]].sum()
    crops = crops[(crops > 0).all(axis=1)]
    return {
        "Exec_EDA_Grupo": [(name, order, int(value)) for order, (name, value) in enumerate(counts.items(), 1)],
        "Exec_EDA_Rango": [(RANGES[index], index + 1, int(ranges.get(index, 0))) for index in range(len(RANGES))],
        "Exec_EDA_Cultivo": [(str(name), round(float(row.iloc[0]), 2), round(float(row.iloc[1]), 2)) for name, row in crops.iterrows()],
    }


TABLES = {
    "Exec_EDA_Grupo": {
        "columns": [("Agrupacion", "string"), ("Orden", "int64"), ("Registros", "int64")],
        "sort_by": {"Agrupacion": "Orden"},
        "measures": [("EDA Registros", "SUM ( Exec_EDA_Grupo[Registros] )", "#,0",
                      "Registros pais-cultivo-año del dataset EDA por agrupacion de cultivo.")],
    },
    "Exec_EDA_Rango": {
        "columns": [("Rango", "string"), ("Orden", "int64"), ("Registros", "int64")],
        "sort_by": {"Rango": "Orden"},
        "measures": [("EDA Registros Rango", "SUM ( Exec_EDA_Rango[Registros] )", "#,0",
                      "Registros por orden de magnitud de la produccion; los ceros se cuentan en <10 t.")],
    },
    "Exec_EDA_Cultivo": {
        "columns": [("Cultivo", "string"), ("Area", "double"), ("Produccion", "double")],
        "sort_by": {},
        "measures": [
            ("EDA Area Cultivo (ha)", "SUM ( Exec_EDA_Cultivo[Area] )", "#,0",
             "Area cosechada acumulada 2002-2024 por cultivo, en hectareas."),
            ("EDA Produccion Cultivo (t)", "SUM ( Exec_EDA_Cultivo[Produccion] )", "#,0",
             "Produccion acumulada 2002-2024 por cultivo, en toneladas."),
        ],
    },
}


def write_tables(rows: dict[str, list[tuple]]) -> None:
    dax_types = {"string": "STRING", "int64": "INTEGER", "double": "DOUBLE"}

    def value(v: object) -> str:
        return '"' + v.replace('"', '""') + '"' if isinstance(v, str) else repr(v)

    for name, spec in TABLES.items():
        lines = [f"table {name}", f"\tlineageTag: {uuid(name)}", ""]
        for m_name, expr, fmt, description in spec["measures"]:
            lines += [f"\t/// {description}", f"\tmeasure '{m_name}' = {expr}", f"\t\tformatString: {fmt}",
                      f"\t\tlineageTag: {uuid(name + m_name)}", ""]
        for col, dtype in spec["columns"]:
            lines += [f"\tcolumn {col}", f"\t\tdataType: {dtype}"]
            if col == "Orden":
                lines.append("\t\tisHidden")
            if dtype == "int64":
                lines.append("\t\tformatString: 0")
            lines += [f"\t\tlineageTag: {uuid(name + col)}", "\t\tsummarizeBy: none",
                      "\t\tisNameInferred", f"\t\tsourceColumn: [{col}]"]
            if col in spec["sort_by"]:
                lines.append(f"\t\tsortByColumn: {spec['sort_by'][col]}")
            lines += ["", "\t\tannotation SummarizationSetBy = Automatic", ""]
        header = ", ".join(f'"{c}", {dax_types[t]}' for c, t in spec["columns"])
        body = ", ".join("{ " + ", ".join(value(v) for v in row) + " }" for row in rows[name])
        lines += [f"\tpartition {name} = calculated", "\t\tmode: import",
                  f"\t\tsource = DATATABLE ( {header}, {{ {body} }} )", ""]
        (MODEL / "tables" / f"{name}.tmdl").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    model_file = MODEL / "model.tmdl"
    model = model_file.read_text(encoding="utf-8")
    missing = "".join(f"ref table {name}\n" for name in TABLES if f"ref table {name}\n" not in model)
    if missing:
        anchor = "ref table Tabla_Medidas\n"
        if anchor not in model:
            raise RuntimeError("model.tmdl no contiene 'ref table Tabla_Medidas'")
        model_file.write_text(model.replace(anchor, anchor + missing, 1), encoding="utf-8", newline="\n")


def uuid(seed: str) -> str:
    import uuid as uuid_module
    return str(uuid_module.uuid5(uuid_module.NAMESPACE_URL, "bpa-eda/" + seed))


def chart(name: str, vtype: str, x: float, w: float, z: int, title: str, subtitle: str,
          query: dict, objects: dict, sort_def: dict | None = None) -> dict:
    return br.make_visual(name, vtype, x, Y_EDA, w, H_EDA, z=z, query_state=query, sort_def=sort_def, objects=objects,
                          vco=br.card_container_style(title, subtitle, bg=C["surface"], pad=(12, 10, 16, 16)))


def props(values: dict) -> list[dict]:
    return [{"properties": values}]


def labels(size: int = 8) -> list[dict]:
    return props({"show": br.lit_bool(True), "color": br.solid_color(C["text"]), "fontSize": br.lit_num(size),
                  "labelDisplayUnits": br.lit_num(1)})


def fill(ref: str, color: str) -> list[dict]:
    return [{"properties": {"fill": br.solid_color(color)}, "selector": {"metadata": ref}}]


def eda_visuals(rows: dict[str, list[tuple]]) -> list[dict]:
    hide = props({"show": br.lit_bool(False)})
    width = (CONTENT_W - 2 * GUT) / 3
    xs = [X0 + index * (width + GUT) for index in range(3)]
    total = sum(row[2] for row in rows["Exec_EDA_Grupo"])
    visuals = []
    chip_w = (CONTENT_W - 4 * 22) / 5
    for index, (head, text) in enumerate(STRATEGY):
        x = X0 + index * (chip_w + 22)
        visuals.append(br.make_rich_textbox(f"eda_step_{index + 1}", x, Y_STRIP, chip_w, H_STRIP, 520 + index, [
            (head, 8, C["accent"], True, "Segoe UI Semibold"),
            (text, 8, C["text"], False, "Segoe UI"),
        ], bg=C["surface"], border_hex=C["border"], radius=6, pad=(3, 3, 10, 8)))
        if index < len(STRATEGY) - 1:
            visuals.append(br.make_textbox(f"eda_arrow_{index + 1}", x + chip_w, Y_STRIP + 8, 22, 24, 530 + index,
                                           "→", 12, C["muted"], True, align="center"))
    visuals.append(chart(
        "eda_groups", "clusteredBarChart", xs[0], width, 540,
        "Qué se exploró: registros por agrupación",
        f"{total:,} registros país-cultivo-año · {len(rows['Exec_EDA_Cultivo'])} cultivos",
        {"Category": {"projections": [br.col_proj("Exec_EDA_Grupo", "Agrupacion", "Agrupación", True)]},
         "Y": {"projections": [br.meas_proj("Exec_EDA_Grupo", "EDA Registros", "Registros")]}},
        {"labels": labels(), "valueAxis": hide, "legend": hide,
         "categoryAxis": props({"fontSize": br.lit_num(8)}),
         "dataPoint": fill("Exec_EDA_Grupo.EDA Registros", C["primary"])},
        {"sort": [{"field": {"Column": {"Expression": {"SourceRef": {"Entity": "Exec_EDA_Grupo"}}, "Property": "Agrupacion"}},
                   "direction": "Ascending"}], "isDefaultSort": False}))
    visuals.append(chart(
        "eda_distribution", "clusteredColumnChart", xs[1], width, 541,
        "Distribución de la producción",
        "Registros por orden de magnitud (t) · base de las transformaciones del target",
        {"Category": {"projections": [br.col_proj("Exec_EDA_Rango", "Rango", "Rango", True)]},
         "Y": {"projections": [br.meas_proj("Exec_EDA_Rango", "EDA Registros Rango", "Registros")]}},
        {"labels": labels(), "valueAxis": hide, "legend": hide,
         "categoryAxis": props({"fontSize": br.lit_num(7), "showAxisTitle": br.lit_bool(False)}),
         "dataPoint": fill("Exec_EDA_Rango.EDA Registros Rango", C["slate"])},
        {"sort": [{"field": {"Column": {"Expression": {"SourceRef": {"Entity": "Exec_EDA_Rango"}}, "Property": "Rango"}},
                   "direction": "Ascending"}], "isDefaultSort": False}))
    log_axis = {"logAxisScale": br.lit_bool(True), "fontSize": br.lit_num(7), "showAxisTitle": br.lit_bool(True),
                "labelDisplayUnits": br.lit_num(0)}
    visuals.append(chart(
        "eda_scatter", "scatterChart", xs[2], width, 542,
        "Área cosechada vs. producción por cultivo",
        "Ejes logarítmicos · acumulado 2002–2024 · Spearman ρ = 0.89 (dataset)",
        {"Category": {"projections": [br.col_proj("Exec_EDA_Cultivo", "Cultivo", "Cultivo", True)]},
         "X": {"projections": [br.meas_proj("Exec_EDA_Cultivo", "EDA Area Cultivo (ha)", "Área cosechada (ha)")]},
         "Y": {"projections": [br.meas_proj("Exec_EDA_Cultivo", "EDA Produccion Cultivo (t)", "Producción (t)")]}},
        {"categoryAxis": props(log_axis), "valueAxis": props(log_axis), "legend": hide,
         "categoryLabels": hide,
         "dataPoint": props({"fill": br.solid_color(C["accent"])})}))
    return visuals


def spearman_area() -> float:
    data = pd.read_csv(DATA, encoding="utf-8")
    return float(data["Area Cosechada (ha)"].corr(data["Produccion (t)"], method="spearman"))


def patch_page(rows: dict[str, list[tuple]]) -> None:
    visuals = PAGE / "visuals"
    for name in REMOVED_VISUALS:
        if (visuals / name).exists():
            shutil.rmtree(visuals / name)
    for folder in visuals.glob("eda_*"):
        shutil.rmtree(folder)
    for name in ("line_overview", "bar_country", "donut_crop"):
        path = visuals / name / "visual.json"
        visual = json.loads(path.read_text(encoding="utf-8"))
        visual["position"].update({"y": Y_TOP, "height": H_TOP})
        br.write_json(path, visual)
    for visual in eda_visuals(rows):
        normalize_fonts(visual)
        br.write_json(visuals / visual["name"] / "visual.json", visual)


def build_panorama_eda() -> None:
    rows = aggregates()
    if sum(row[2] for row in rows["Exec_EDA_Grupo"]) != sum(row[2] for row in rows["Exec_EDA_Rango"]):
        raise ValueError("Los agregados del EDA no cuadran con el total de registros.")
    rho = spearman_area()
    if round(rho, 2) != 0.89:
        raise ValueError(f"Spearman área-producción cambió ({rho:.4f}); actualiza el subtítulo del scatter.")
    write_tables(rows)
    patch_page(rows)
    print(f"Panorama EDA: {sum(r[2] for r in rows['Exec_EDA_Grupo'])} registros, {len(rows['Exec_EDA_Cultivo'])} cultivos, rho={rho:.4f}")


if __name__ == "__main__":
    build_panorama_eda()
