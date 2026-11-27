"""Crea una copia independiente del proyecto Power BI (V2 · AgriDecide) con cinco páginas
y un sistema de diseño propio. El proyecto original no se modifica.

Las cifras escritas en las fundamentaciones provienen de Outputs/*.csv
(ver docs/design_system.md, sección «Trazabilidad de cifras»).
"""
import importlib.util
import json
import shutil
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
SRC_POWERBI = BASE_DIR / "powerbi"
V2_DIR = BASE_DIR / "BPA_PowerBI_V2"
V2_POWERBI = V2_DIR / "powerbi"

# =====================================================================
# DESIGN TOKENS · AgriDecide
# =====================================================================
C = {
    "primary": "#153E35",     # verde bosque: marca, navegación, serie "real"
    "accent": "#32845B",      # verde acción: estado activo, kicker de evidencia
    "mint": "#B3CEB5",
    "canvas": "#F4F7F5",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAF9",
    "text": "#17342D",
    "body": "#33493F",
    "muted": "#64776E",
    "border": "#DFE7E3",
    "grid": "#E6ECE8",
    "warning": "#D9A441",     # ámbar: límites, supuestos, serie "predicha"
    "warning_bg": "#FFFBF1",
    "warning_border": "#EEDDB0",
    "risk": "#C65353",        # rojo: solo caídas, riesgo y alertas
    "risk_bg": "#FFF7F7",
    "risk_border": "#EBCFCF",
    "ok_bg": "#F3F9F5",
    "ok_border": "#C5D8CB",
    "nav_idle": "#245B4F",
    "nav_border": "#4D756A",
    "slate": "#2B5B84",
}

# Pilas tipográficas completas: si una fuente no existe, cae a sans-serif (nunca a Times New Roman).
FONT_REG = "'Segoe UI', wf_segoe-ui_normal, helvetica, arial, sans-serif"
FONT_SEMI = "'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif"
FONT_BOLD = "'Segoe UI Bold', wf_segoe-ui_bold, helvetica, arial, sans-serif"
FONT_LIGHT = "'Segoe UI Light', wf_segoe-ui_light, helvetica, arial, sans-serif"
FONT_MAP = {
    "Segoe UI": FONT_REG,
    "Segoe UI Semibold": FONT_SEMI,
    "Segoe UI Bold": FONT_BOLD,
    "Segoe UI Light": FONT_LIGHT,
    "DIN": FONT_SEMI,
    "Georgia": FONT_SEMI,
}

# Escala tipográfica (pt) · versión ejecutiva: pocas palabras, cifras grandes
T = {
    "page_title": 22, "eyebrow": 8.5,
    "kpi_label": 8.5, "kpi_value": 22, "kpi_caption": 8.5,
    "card_title": 12, "card_subtitle": 9,
    "kicker": 8.5, "message": 15, "message_line": 10, "chip": 10, "source": 7.5,
}

# Retícula 1280 x 720: riel 92 px, márgenes 20 px, medianil 16 px
X0, X1, GUT = 112, 1260, 16
CONTENT_W = X1 - X0
Y_KPI, H_KPI = 108, 84
Y_CHART, H_CHART = 208, 372
Y_MSG, H_MSG = 596, 96
W_CHIP = 300
Y_SOURCE = 698


def cols(n, gutter=GUT, x0=X0, width=CONTENT_W):
    w = (width - gutter * (n - 1)) / n
    return [(x0 + i * (w + gutter), w) for i in range(n)]


def load_report_builder():
    spec = importlib.util.spec_from_file_location(
        "bpa_report_builder", BASE_DIR / "build_powerbi_report.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_json(path: Path, obj: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    path.write_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))


def normalize_fonts(node):
    """Sustituye nombres de fuente sueltos por pilas completas con respaldo sans-serif."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "fontFamily":
                if isinstance(value, str):
                    node[key] = FONT_MAP.get(value, value if "sans-serif" in value else FONT_REG)
                elif isinstance(value, dict):
                    literal = value.get("expr", {}).get("Literal")
                    if literal and isinstance(literal.get("Value"), str):
                        inner = literal["Value"][1:-1].replace("''", "'")
                        if "sans-serif" not in inner:
                            stack = FONT_MAP.get(inner, FONT_REG)
                            literal["Value"] = "'" + stack.replace("'", "''") + "'"
            else:
                normalize_fonts(value)
    elif isinstance(node, list):
        for item in node:
            normalize_fonts(item)


def build_theme():
    def solid(c):
        return {"solid": {"color": c}}

    return {
        "name": "agri_decision_theme.json",
        "dataColors": [C["primary"], C["warning"], C["accent"], C["slate"], C["risk"],
                       C["mint"], "#7A9E92", "#A3AAA5"],
        "background": C["surface"],
        "foreground": C["text"],
        "tableAccent": C["accent"],
        "good": C["accent"],
        "neutral": C["warning"],
        "bad": C["risk"],
        "maximum": C["primary"],
        "center": C["warning"],
        "minimum": C["risk"],
        "textClasses": {
            "callout": {"fontSize": T["kpi_value"], "fontFace": FONT_SEMI, "color": C["text"]},
            "title": {"fontSize": T["card_title"], "fontFace": FONT_SEMI, "color": C["text"]},
            "header": {"fontSize": 10, "fontFace": FONT_SEMI, "color": C["text"]},
            "label": {"fontSize": 9, "fontFace": FONT_REG, "color": C["muted"]},
        },
        "visualStyles": {
            "*": {
                "*": {
                    "title": [{"fontFamily": FONT_SEMI, "fontSize": T["card_title"], "fontColor": solid(C["text"])}],
                    "subTitle": [{"fontFamily": FONT_REG, "fontSize": T["card_subtitle"], "fontColor": solid(C["muted"])}],
                    "legend": [{"show": True, "position": "Top", "fontFamily": FONT_REG, "fontSize": 9,
                                "labelColor": solid(C["text"])}],
                    "categoryAxis": [{"fontFamily": FONT_REG, "fontSize": 9, "labelColor": solid(C["muted"]),
                                      "showAxisTitle": False, "gridlineShow": False}],
                    "valueAxis": [{"fontFamily": FONT_REG, "fontSize": 9, "labelColor": solid(C["muted"]),
                                   "showAxisTitle": False, "gridlineShow": True, "gridlineStyle": "dotted",
                                   "gridlineColor": solid(C["grid"])}],
                    "labels": [{"fontFamily": FONT_REG, "fontSize": 9, "color": solid(C["text"])}],
                    "categoryLabels": [{"fontFamily": FONT_REG, "fontSize": 9}],
                }
            },
            "slicer": {
                "*": {
                    "header": [{"fontFamily": FONT_SEMI, "textSize": 9, "fontColor": solid(C["text"])}],
                    "items": [{"fontFamily": FONT_REG, "textSize": 9, "fontColor": solid(C["body"])}],
                }
            },
            "cardVisual": {
                "*": {
                    "value": [{"fontFamily": FONT_SEMI}],
                    "label": [{"fontFamily": FONT_SEMI}],
                }
            },
            "actionButton": {"*": {"text": [{"fontFamily": FONT_SEMI}]}},
        },
    }


# =====================================================================
# TABLAS RESUMEN EJECUTIVAS (cifras fijas verificadas en Outputs/*.csv)
# Etiquetas en español y orden controlado para que cada gráfico se lea solo.
# =====================================================================
EXEC_TABLES = {
    "Exec_Pais": {
        "columns": [("Pais", "string"), ("Orden", "int64"), ("Participacion", "double"),
                    ("Volatilidad", "double"), ("Error", "double")],
        "rows": [  # country_summary / production_risk / predictions (Validacion)
            ("Brasil", 1, 0.506, 0.218, 0.168),
            ("EE. UU.", 2, 0.362, 0.113, 0.354),
            ("México", 3, 0.069, 0.107, 0.309),
            ("Colombia", 4, 0.033, 0.082, 0.900),
            ("Perú", 5, 0.017, 0.190, 0.906),
            ("Ecuador", 6, 0.012, 0.146, 1.042),
        ],
        "sort_by": {"Pais": "Orden"},
        "measures": [
            ("Participacion Pais %", "SUM ( Exec_Pais[Participacion] )", "0.0%"),
            ("Volatilidad Pais %", "SUM ( Exec_Pais[Volatilidad] )", "0.0%"),
            ("Error Prediccion Pais %", "SUM ( Exec_Pais[Error] )", "0%"),
        ],
    },
    "Exec_Cultivo": {
        "columns": [("Cultivo", "string"), ("Orden", "int64"), ("Participacion", "double")],
        "rows": [
            ("Caña de azúcar", 1, 0.432),
            ("Maíz", 2, 0.235),
            ("Soya", 3, 0.101),
            ("Otros cultivos", 4, 0.232),
        ],
        "sort_by": {"Cultivo": "Orden"},
        "measures": [("Participacion Cultivo %", "SUM ( Exec_Cultivo[Participacion] )", "0%")],
    },
    "Exec_Factor_Peso": {
        "columns": [("Factor", "string"), ("Orden", "int64"), ("Peso", "double")],
        "rows": [  # feature_importance.csv
            ("Fertilizante MAP", 1, 0.431),
            ("Insecticidas", 2, 0.237),
            ("Área cosechada", 3, 0.236),
            ("Otros 9 insumos", 4, 0.096),
        ],
        "sort_by": {"Factor": "Orden"},
        "measures": [("Peso Factor %", "SUM ( Exec_Factor_Peso[Peso] )", "0%")],
    },
    "Exec_Factor_Relacion": {
        "columns": [("Factor", "string"), ("Orden", "int64"), ("Relacion", "double")],
        "rows": [  # correlations_spearman.csv
            ("Área cosechada", 1, 0.89),
            ("Fertilizante DAP", 2, 0.82),
            ("Urea", 3, 0.81),
            ("Insecticidas", 4, 0.77),
            ("Temperatura", 5, 0.08),
        ],
        "sort_by": {"Factor": "Orden"},
        "measures": [("Relacion Produccion", "SUM ( Exec_Factor_Relacion[Relacion] )", "0.00")],
    },
    "Exec_Escenario": {
        "columns": [("Escenario", "string"), ("Orden", "int64"), ("Cambio", "double")],
        "rows": [  # scenario_predictions.csv · base 2024 = 2,121 Mt
            ("−10% área e insumos", 1, -0.515),
            ("+5% área e insumos", 2, 0.142),
            ("+10% área e insumos", 3, -0.373),
        ],
        "sort_by": {"Escenario": "Orden"},
        "measures": [
            ("Escenario Sube %", "VAR x = SUM ( Exec_Escenario[Cambio] ) RETURN IF ( x >= 0, x )", "+0.0%;-0.0%"),
            ("Escenario Baja %", "VAR x = SUM ( Exec_Escenario[Cambio] ) RETURN IF ( x < 0, x )", "+0.0%;-0.0%"),
        ],
    },
}

EXTRA_MEASURES = [
    ("Produccion Real (Mt)", "DIVIDE ( [Produccion Real (t)], 1000000 )", "#,0"),
    ("Produccion Predicha (Mt)", "DIVIDE ( [Produccion Predicha (t)], 1000000 )", "#,0"),
    ("Alza Anual %", "VAR x = [Produccion Real YoY %] RETURN IF ( x >= 0, x )", "+0.0%;-0.0%"),
    ("Caida Anual %", "VAR x = [Produccion Real YoY %] RETURN IF ( x < 0, x )", "+0.0%;-0.0%"),
]


def add_exec_model(model_dir: Path, uuid_fn):
    tables_dir = model_dir / "definition" / "tables"
    dax_types = {"string": "STRING", "int64": "INTEGER", "double": "DOUBLE"}

    def dax_value(v):
        return '"' + v.replace('"', '""') + '"' if isinstance(v, str) else repr(v)

    for name, spec in EXEC_TABLES.items():
        lines = [f"table {name}", f"\tlineageTag: {uuid_fn(name)}", ""]
        for m_name, expr, fmt in spec["measures"]:
            lines += [f"\tmeasure '{m_name}' = {expr}", f"\t\tformatString: {fmt}",
                      f"\t\tlineageTag: {uuid_fn(name + m_name)}", ""]
        for col, dtype in spec["columns"]:
            lines += [f"\tcolumn {col}", f"\t\tdataType: {dtype}"]
            if dtype == "int64":
                lines.append("\t\tformatString: 0")
            lines += [f"\t\tlineageTag: {uuid_fn(name + col)}", "\t\tsummarizeBy: none",
                      "\t\tisNameInferred", f"\t\tsourceColumn: [{col}]"]
            if col in spec.get("sort_by", {}):
                lines.append(f"\t\tsortByColumn: {spec['sort_by'][col]}")
            lines += ["", "\t\tannotation SummarizationSetBy = Automatic", ""]
        header = ", ".join(f'"{c}", {dax_types[t]}' for c, t in spec["columns"])
        rows = ", ".join("{ " + ", ".join(dax_value(v) for v in row) + " }" for row in spec["rows"])
        lines += [f"\tpartition {name} = calculated", "\t\tmode: import",
                  f"\t\tsource = DATATABLE ( {header}, {{ {rows} }} )", ""]
        (tables_dir / f"{name}.tmdl").write_text("\n".join(lines), encoding="utf-8")

    model_file = model_dir / "definition" / "model.tmdl"
    text = model_file.read_text(encoding="utf-8")
    refs = "".join(f"ref table {n}\n" for n in EXEC_TABLES)
    if "ref table Tabla_Medidas\n" not in text:
        raise RuntimeError("model.tmdl no contiene 'ref table Tabla_Medidas'")
    text = text.replace("ref table Tabla_Medidas\n", "ref table Tabla_Medidas\n" + refs, 1)
    model_file.write_text(text, encoding="utf-8")

    measures_file = tables_dir / "Tabla_Medidas.tmdl"
    text = measures_file.read_text(encoding="utf-8")
    block = "".join(
        f"\tmeasure '{n}' = {expr}\n\t\tformatString: {fmt}\n\t\tlineageTag: {uuid_fn('extra' + n)}\n\n"
        for n, expr, fmt in EXTRA_MEASURES
    )
    idx = text.index("\tmeasure ")
    measures_file.write_text(text[:idx] + block + text[idx:], encoding="utf-8")


def main():
    if V2_DIR.exists():
        shutil.rmtree(V2_DIR)
    V2_DIR.mkdir(parents=True)

    for folder in ["assets", "Outputs", "Logs", "docs", "models", "powerbi"]:
        src = BASE_DIR / folder
        if src.exists():
            shutil.copytree(src, V2_DIR / folder)

    for name in [
        "config.py", "bpa_pipeline.py", "train.py", "predict.py",
        "requirements.txt", "generate_executive_deliverables.py",
    ]:
        src = BASE_DIR / name
        if src.exists():
            shutil.copy2(src, V2_DIR / name)

    # La carpeta powerbi copiada contiene el proyecto original; V2 solo usa el nuevo.
    shutil.rmtree(V2_POWERBI)
    old_report = SRC_POWERBI / "BPA_Executive.Report"
    old_model = SRC_POWERBI / "BPA_Executive.SemanticModel"
    new_report = V2_POWERBI / "BPA_AgriDecision.Report"
    new_model = V2_POWERBI / "BPA_AgriDecision.SemanticModel"
    new_report.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(old_report, new_report)
    shutil.copytree(old_model, new_model)

    (V2_POWERBI / "BPA_AgriDecision.pbip").write_text(
        '{\n'
        '  "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",\n'
        '  "version": "1.0",\n'
        '  "artifacts": [\n'
        '    {\n'
        '      "report": {\n'
        '        "path": "BPA_AgriDecision.Report"\n'
        '      }\n'
        '    }\n'
        '  ],\n'
        '  "settings": {\n'
        '    "enableAutoRecovery": true\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )
    (new_report / "definition.pbir").write_text(
        '{\n'
        '  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",\n'
        '  "version": "4.0",\n'
        '  "datasetReference": {"byPath": {"path": "../BPA_AgriDecision.SemanticModel"}}\n'
        '}\n',
        encoding="utf-8",
    )

    br = load_report_builder()
    add_exec_model(new_model, lambda seed: br.det_uuid("agridecide_exec_" + seed))
    br.RPT_DIR = new_report
    br.PROJECT_NAME = "BPA_AgriDecision"
    br.BORDER = C["border"]
    br.CANVAS_BG = C["canvas"]
    br.SURFACE = C["surface"]
    br.CHARCOAL = C["text"]
    br.TEXT_MAIN = C["text"]
    br.TEXT_MUTED = C["muted"]

    pages_dir = new_report / "definition" / "pages"
    shutil.rmtree(pages_dir, ignore_errors=True)
    pages_dir.mkdir(parents=True)
    write_json(pages_dir / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": ["v1_overview", "v2_risk", "v3_drivers", "v4_model", "v5_decision"],
        "activePageName": "v1_overview",
    })
    shutil.rmtree(new_report / "definition" / "bookmarks", ignore_errors=True)

    theme_dir = new_report / "StaticResources" / "RegisteredResources"
    shutil.rmtree(theme_dir, ignore_errors=True)
    write_json(theme_dir / "agri_decision_theme.json", build_theme())

    write_json(new_report / "definition" / "report.json", {
        "$schema": br.SCHEMA_REPORT,
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"},
                "type": "SharedResources",
            },
            "customTheme": {
                "name": "agri_decision_theme.json",
                "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"},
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
                "items": [{"name": "agri_decision_theme.json", "path": "agri_decision_theme.json", "type": "CustomTheme"}],
            },
        ],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "exportDataMode": "AllowSummarized",
            "defaultFilterActionIsDataFilter": True,
            "useEnhancedTooltips": True,
        },
    })
    br.write_json(new_report / "definition" / "version.json", {"$schema": br.SCHEMA_VERSION, "version": "2.0.0"})

    # =================================================================
    # COMPONENTES
    # =================================================================
    nav = [
        ("v1_overview", "01", "Panorama"),
        ("v2_risk", "02", "Riesgo"),
        ("v3_drivers", "03", "Factores"),
        ("v4_model", "04", "Modelo"),
        ("v5_decision", "05", "Decisión"),
    ]

    def chrome(page_id, section, question):
        number = next(n for pid, n, _ in nav if pid == page_id)
        v = [br.make_shape("rail", 0, 0, 92, 720, 100, C["primary"])]
        v.append(br.make_rich_textbox("brand", 8, 20, 76, 54, 110, [
            ("AGRI", 12, C["surface"], True, "Segoe UI Bold", "center"),
            ("DECIDE", 8, C["mint"], True, "Segoe UI Semibold", "center"),
        ], bg=None, border_hex=None, pad=(0, 0, 0, 0)))
        for i, (pid, num, label) in enumerate(nav):
            active = pid == page_id
            v.append(br.make_nav_button(
                f"nav_{pid}", 10, 110 + i * 82, 72, 68, 120 + i,
                f"{num}\n{label}", target_page=pid, active=active,
                fill_hex=(C["accent"] if active else C["nav_idle"]),
                text_color=C["surface"], border_hex=C["nav_border"], font_size=8.5,
            ))
        v.append(br.make_shape("header", 92, 0, 1188, 92, 100, C["surface"], border_hex=C["border"]))
        v.append(br.make_textbox("eyebrow", X0, 14, 700, 20, 110,
                                 f"{number}  ·  {section.upper()}", T["eyebrow"],
                                 C["accent"], True, font_family="Segoe UI Semibold"))
        v.append(br.make_textbox("page_title", X0, 34, 790, 44, 111,
                                 question, T["page_title"], C["text"], True, font_family="Segoe UI Bold"))
        # Sin filtros País/Año: cada título y mensaje describe el total de 6 países y no debe
        # poder contradecirse con una vista filtrada. El alcance se declara de forma fija.
        v.append(br.make_rich_textbox("scope_badge", 1040, 22, 220, 48, 200, [
            ("ALCANCE", T["eyebrow"], C["muted"], True, "Segoe UI Semibold", "right"),
            ("6 países · 2002–2024", 11, C["primary"], True, "Segoe UI Semibold", "right"),
        ], bg=None, border_hex=None, pad=(0, 0, 0, 0)))
        return v

    def kpi(name, col, z, measure, label, accent):
        x, w = col
        return br.make_kpi_card(name, x, Y_KPI, w, H_KPI, z, measure, label, accent,
                                T["kpi_value"], label_size=T["kpi_label"], value_color=C["text"])

    def stat(name, col, z, label, value, caption, accent, value_color=None):
        """Tarjeta de cifra fija: etiqueta corta, cifra grande, máximo 5 palabras de contexto."""
        x, w = col
        card = br.make_rich_textbox(name, x, Y_KPI, w, H_KPI, z, [
            (label, T["kpi_label"], C["muted"], True, "Segoe UI Semibold"),
            (value, T["kpi_value"] - 2, value_color or C["text"], True, "Segoe UI Semibold"),
            (caption, T["kpi_caption"], C["muted"], False, "Segoe UI"),
        ], bg=C["surface"], border_hex=C["border"], radius=8, pad=(6, 4, 16, 10))
        bar = br.make_shape(f"{name}_accent", x, Y_KPI, 4, H_KPI, z + 50, accent)
        return [card, bar]

    def lit_color(hex_color):
        return {"Literal": {"Value": f"'{hex_color}'"}}

    def gradient_fill(query_ref, low, mid, high):
        """Semáforo por valor: cada parámetro es (valor, color)."""
        stop = lambda s: {"color": lit_color(s[1]), "value": {"Literal": {"Value": f"{s[0]}D"}}}
        return [{
            "properties": {"fill": {"solid": {"color": {"expr": {"FillRule": {
                "Input": {"SelectRef": {"ExpressionName": query_ref}},
                "FillRule": {"linearGradient3": {
                    "min": stop(low), "mid": stop(mid), "max": stop(high),
                    "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'noColor'"}}},
                }},
            }}}}}},
            "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": query_ref},
        }]

    def series_fill(pairs):
        return [{"properties": {"fill": br.solid_color(color)}, "selector": {"metadata": ref}}
                for ref, color in pairs]

    def labels(size=10, style=None):
        props = {"show": br.lit_bool(True), "color": br.solid_color(C["text"]), "fontSize": br.lit_num(size)}
        if style:
            props["labelStyle"] = br.lit_str(style)
        return [{"properties": props}]

    hide = [{"properties": {"show": br.lit_bool(False)}}]

    def chart(name, vtype, col, z, title, subtitle, query_state, objects=None, sort_def=None):
        x, w = col
        return br.make_visual(name, vtype, x, Y_CHART, w, H_CHART, z=z, query_state=query_state,
                              sort_def=sort_def, objects=objects,
                              vco=br.card_container_style(title, subtitle, bg=C["surface"], pad=(12, 10, 16, 16)))

    def bar_static(name, col, z, title, subtitle, table, category, measure, fill, sort_asc=False):
        sort_def = None
        if sort_asc:
            sort_def = {"sort": [{"field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}},
                                                        "Property": measure}},
                                  "direction": "Ascending"}], "isDefaultSort": False}
        return chart(name, "clusteredBarChart", col, z, title, subtitle, {
            "Category": {"projections": [br.col_proj(table, category, category, True)]},
            "Y": {"projections": [br.meas_proj(table, measure, measure)]},
        }, objects={"labels": labels(11), "valueAxis": hide, "legend": hide, "dataPoint": fill},
            sort_def=sort_def)

    def message(headline, line, caution):
        """Mensaje clave: una frase + una línea. Chip ámbar: la única advertencia de la página."""
        w_msg = CONTENT_W - GUT - W_CHIP
        return [
            br.make_rich_textbox("key_message", X0, Y_MSG, w_msg, H_MSG, 500, [
                ("MENSAJE CLAVE", T["kicker"], C["mint"], True, "Segoe UI Semibold"),
                (headline, T["message"], C["surface"], True, "Segoe UI Semibold"),
                (line, T["message_line"], "#DCE8E1", False, "Segoe UI"),
            ], bg=C["primary"], border_hex=C["primary"], radius=10, pad=(10, 10, 20, 20)),
            br.make_rich_textbox("caution_chip", X0 + w_msg + GUT, Y_MSG, W_CHIP, H_MSG, 501, [
                ("⚠  TENER EN CUENTA", T["kicker"], "#9A6E12", True, "Segoe UI Semibold"),
                (caution, T["chip"], C["text"], False, "Segoe UI"),
            ], bg=C["warning_bg"], border_hex=C["warning_border"], radius=10, pad=(10, 10, 16, 16)),
        ]

    def source(text):
        return br.make_textbox("source", X0, Y_SOURCE, CONTENT_W, 18, 600,
                               "Fuente: " + text, T["source"], C["muted"], False, font_family="Segoe UI")

    k4, k3, c2 = cols(4), cols(3), cols(2)
    c3 = [(X0, 500), (X0 + 500 + GUT, 308), (X0 + 500 + GUT + 308 + GUT, CONTENT_W - 500 - 308 - 2 * GUT)]
    green_amber_red = lambda lo, mid, hi: ((lo, C["accent"]), (mid, C["warning"]), (hi, C["risk"]))

    # =================================================================
    # 01 · PANORAMA
    # =================================================================
    v = chrome("v1_overview", "Panorama", "¿Cuánto producimos y de dónde viene?")
    v += stat("kpi_prod", k4[0], 300, "PRODUCCIÓN 2024", "2,128 Mt",
              "Total de los 6 países", C["primary"])
    v += stat("kpi_cagr", k4[1], 301, "CRECIMIENTO POR AÑO", "+2.3%",
              "Promedio 2002–2024", C["accent"], value_color=C["accent"])
    v += stat("kpi_growth", k4[2], 302, "CRECIMIENTO 2002–2024", "+66%",
              "De 1,285 a 2,128 Mt", C["accent"], value_color=C["accent"])
    v += stat("kpi_2024", k4[3], 303, "ÚLTIMO AÑO (2024)", "−2.5%",
              "La mayor caída de la serie", C["risk"], value_color=C["risk"])
    v += [
        chart("line_overview", "lineChart", c3[0], 400,
              "La producción total crece de forma sostenida",
              "Millones de toneladas por año · suma de los 6 países",
              {
                  "Category": {"projections": [br.col_proj("Dim_Anio", "Anio", "Año", True)]},
                  "Y": {"projections": [br.meas_proj("Tabla_Medidas", "Produccion Real (Mt)", "Producción (Mt)")]},
              },
              objects={"legend": hide,
                       "dataPoint": series_fill([("Tabla_Medidas.Produccion Real (Mt)", C["primary"])])}),
        bar_static("bar_country", c3[1], 401, "Brasil + EE. UU. = 87% del total",
                   "% de la producción 2002–2024", "Exec_Pais", "Pais", "Participacion Pais %",
                   series_fill([("Exec_Pais.Participacion Pais %", C["primary"])])),
        chart("donut_crop", "donutChart", c3[2], 402, "3 cultivos = 77% del volumen",
              "% de la producción 2002–2024",
              {
                  "Category": {"projections": [br.col_proj("Exec_Cultivo", "Cultivo", "Cultivo", True)]},
                  "Y": {"projections": [br.meas_proj("Exec_Cultivo", "Participacion Cultivo %", "Participación")]},
              },
              objects={"legend": [{"properties": {"show": br.lit_bool(True), "position": br.lit_str("Bottom")}}],
                       "labels": labels(10, "Data")}),
    ]
    v += message("Producimos cada vez más, pero dependemos de 2 países y 3 cultivos.",
                 "Brasil y EE. UU. aportan 87% del volumen; caña, maíz y soya, el 77%.",
                 "2024 cayó 2.5%: la mayor caída desde 2002.")
    v.append(source("FAOSTAT procesado · 6 países · 2002–2024."))
    br.write_page("v1_overview", "01 | Panorama", v, canvas_bg=C["canvas"])

    # =================================================================
    # 02 · RIESGO
    # =================================================================
    v = chrome("v2_risk", "Riesgo", "¿Dónde puede fallar el abastecimiento?")
    v += [kpi("kpi_last_yoy", k4[0], 300, "Produccion Real YoY %", "CAMBIO VS. AÑO ANTERIOR", C["primary"])]
    v += stat("kpi_country", k4[1], 301, "PAÍS MÁS INESTABLE", "Brasil",
              "Variación típica de 21.8%", C["risk"])
    v += stat("kpi_drop", k4[2], 302, "PEOR AÑO DE UN PAÍS", "−18.5%",
              "Colombia, 2017", C["risk"], value_color=C["risk"])
    v += stat("kpi_segment", k4[3], 303, "PUNTO MÁS CRÍTICO", "Oleaginosas Brasil",
              "Variación de 37.9% · 88 Mt/año", C["warning"])
    v += [
        chart("yoy_column", "columnChart", (X0, 620), 400,
              "En 8 de cada 22 años la producción total bajó",
              "Verde = sube · rojo = baja · clic en un año para ver su cambio",
              {
                  "Category": {"projections": [br.col_proj("Dim_Anio", "Anio", "Año", True)]},
                  "Y": {"projections": [
                      br.meas_proj("Tabla_Medidas", "Alza Anual %", "Sube"),
                      br.meas_proj("Tabla_Medidas", "Caida Anual %", "Baja"),
                  ]},
              },
              objects={"legend": hide, "dataPoint": series_fill([
                  ("Tabla_Medidas.Alza Anual %", C["accent"]),
                  ("Tabla_Medidas.Caida Anual %", C["risk"]),
              ])}),
        bar_static("risk_country", (X0 + 620 + GUT, CONTENT_W - 620 - GUT), 401,
                   "Brasil: el mayor volumen y la mayor variación",
                   "Variación típica anual · más alto = menos estable",
                   "Exec_Pais", "Pais", "Volatilidad Pais %",
                   gradient_fill("Exec_Pais.Volatilidad Pais %", *green_amber_red(0.08, 0.14, 0.22))),
    ]
    v += message("El riesgo de abastecimiento está en Brasil: mucho volumen y alta variación.",
                 "Prioridad: oleaginosas y cereales de Brasil. Los demás riesgos son locales.",
                 "Mide variación pasada; no es pérdida económica ni probabilidad futura.")
    v.append(source("FAOSTAT procesado · 2002–2024 · variación típica = desviación / promedio anual."))
    br.write_page("v2_risk", "02 | Riesgo", v, canvas_bg=C["canvas"])

    # =================================================================
    # 03 · FACTORES
    # =================================================================
    v = chrome("v3_drivers", "Factores", "¿Qué nos permite anticipar la producción?")
    v += stat("kpi_area", k3[0], 300, "SEÑAL MÁS FUERTE", "Área cosechada",
              "Relación de 0.89 con la producción", C["accent"])
    v += stat("kpi_top3", k3[1], 301, "CONCENTRACIÓN", "3 factores = 90%",
              "del peso en la predicción", C["primary"])
    v += stat("kpi_temp", k3[2], 302, "CLIMA (TEMPERATURA)", "Sin relación",
              "0.08 · excluida del modelo", C["warning"])
    v += [
        bar_static("feature_bar", c2[0], 400, "3 factores pesan 90% en la predicción",
                   "Peso de cada factor en el modelo", "Exec_Factor_Peso", "Factor", "Peso Factor %",
                   series_fill([("Exec_Factor_Peso.Peso Factor %", C["primary"])])),
        bar_static("relation_bar", c2[1], 401, "El área anticipa la producción; la temperatura no",
                   "Relación con la producción · 0 = ninguna · 1 = total",
                   "Exec_Factor_Relacion", "Factor", "Relacion Produccion",
                   gradient_fill("Exec_Factor_Relacion.Relacion Produccion",
                                 (0.1, C["risk"]), (0.5, C["warning"]), (0.85, C["accent"]))),
    ]
    v += message("Para anticipar el volumen, hay que saber antes cuántas hectáreas se cosecharán.",
                 "Fertilizantes e insecticidas acompañan al área: reflejan la misma escala productiva.",
                 "Es relación, no causa: no sirve para decidir dosis de insumos.")
    v.append(source("Correlación de Spearman y peso de variables del modelo (árbol de decisión)."))
    br.write_page("v3_drivers", "03 | Factores", v, canvas_bg=C["canvas"])

    # =================================================================
    # 04 · CONFIANZA EN EL MODELO
    # =================================================================
    v = chrome("v4_model", "Modelo", "¿Podemos confiar en la predicción?")
    v += stat("kpi_r2", k4[0], 300, "ACIERTO GLOBAL", "91%",
              "de la variación explicada (R² 0.907)", C["accent"], value_color=C["accent"])
    v += stat("kpi_wape", k4[1], 301, "ERROR TÍPICO", "29%",
              "del volumen real (WAPE)", C["warning"])
    v += stat("kpi_precision", k4[2], 302, "PREDICCIONES MUY PRECISAS", "1 de cada 5",
              "con error menor a 20%", C["risk"])
    v += stat("kpi_best", k4[3], 303, "MERCADO MÁS CONFIABLE", "Brasil",
              "Error de 16.8%", C["accent"])
    v += [
        bar_static("wape_country", c2[0], 400, "Confiable en Brasil; no en Colombia, Perú ni Ecuador",
                   "Error de predicción por país · más bajo = mejor", "Exec_Pais", "Pais",
                   "Error Prediccion Pais %",
                   gradient_fill("Exec_Pais.Error Prediccion Pais %", *green_amber_red(0.2, 0.35, 0.9)),
                   sort_asc=True),
        chart("real_vs_pred", "lineChart", c2[1], 401,
              "El total predicho de los 6 países sigue al real",
              "Millones de toneladas · desvío máximo de 24% (2002)",
              {
                  "Category": {"projections": [br.col_proj("Dim_Anio", "Anio", "Año", True)]},
                  "Y": {"projections": [
                      br.meas_proj("Tabla_Medidas", "Produccion Real (Mt)", "Real"),
                      br.meas_proj("Tabla_Medidas", "Produccion Predicha (Mt)", "Predicho"),
                  ]},
              },
              objects={"dataPoint": series_fill([
                  ("Tabla_Medidas.Produccion Real (Mt)", C["primary"]),
                  ("Tabla_Medidas.Produccion Predicha (Mt)", C["warning"]),
              ])}),
    ]
    v += message("Sirve para estimar el total de Brasil y México; aún no para países pequeños.",
                 "En Colombia, Perú y Ecuador el error iguala o supera al volumen real.",
                 "Probado con años mezclados, no con años futuros.")
    v.append(source("Evaluación del modelo sobre 20% de datos reservados · error por país en validación."))
    br.write_page("v4_model", "04 | Modelo", v, canvas_bg=C["canvas"])

    # =================================================================
    # 05 · DECISIÓN
    # =================================================================
    v = chrome("v5_decision", "Decisión", "¿Qué decidimos hoy?")
    v += stat("kpi_base", k3[0], 300, "PRODUCCIÓN BASE 2024 (MODELO)", "2,121 Mt",
              "Real 2024: 2,128 Mt", C["primary"])
    v += stat("kpi_pilot", k3[1], 301, "MERCADOS PARA EL PILOTO", "Brasil + México",
              "Menor error: 17% y 31%", C["accent"], value_color=C["accent"])
    v += stat("kpi_sim", k3[2], 302, "SIMULADOR DE ESCENARIOS", "En espera",
              "Resultados aún incoherentes", C["risk"], value_color=C["risk"])
    v += [
        chart("scenario_bar", "barChart", c2[0], 400,
              "En el simulador, más área no da más producción",
              "Cambio estimado vs. base 2024",
              {
                  "Category": {"projections": [br.col_proj("Exec_Escenario", "Escenario", "Escenario", True)]},
                  "Y": {"projections": [
                      br.meas_proj("Exec_Escenario", "Escenario Sube %", "Sube"),
                      br.meas_proj("Exec_Escenario", "Escenario Baja %", "Baja"),
                  ]},
              },
              objects={"legend": hide, "valueAxis": hide, "labels": labels(11),
                       "dataPoint": series_fill([
                           ("Exec_Escenario.Escenario Sube %", C["accent"]),
                           ("Exec_Escenario.Escenario Baja %", C["risk"]),
                       ])},
              sort_def={"sort": [{"field": {"Column": {"Expression": {"SourceRef": {"Entity": "Exec_Escenario"}},
                                                       "Property": "Escenario"}},
                                  "direction": "Ascending"}], "isDefaultSort": False}),
        br.make_rich_textbox("decision_panel", c2[1][0], Y_CHART, c2[1][1], H_CHART, 401, [
            ("DECISIÓN PROPUESTA", T["kicker"], C["accent"], True, "Segoe UI Semibold"),
            ("Piloto en 2 mercados", 18, C["text"], True, "Segoe UI Semibold"),
            ("", 6, C["body"], False, "Segoe UI"),
            ("1   Qué", 11, C["primary"], True, "Segoe UI Semibold"),
            ("Usar la producción base estimada en la planificación logística y comercial.",
             10.5, C["body"], False, "Segoe UI"),
            ("", 4, C["body"], False, "Segoe UI"),
            ("2   Dónde", 11, C["primary"], True, "Segoe UI Semibold"),
            ("Brasil y México: los mercados con menor error.", 10.5, C["body"], False, "Segoe UI"),
            ("", 4, C["body"], False, "Segoe UI"),
            ("3   Cuándo ampliar", 11, C["primary"], True, "Segoe UI Semibold"),
            ("Tras acertar con años futuros y lograr un simulador coherente.",
             10.5, C["body"], False, "Segoe UI"),
            ("", 6, C["body"], False, "Segoe UI"),
            ("No usar para: pronósticos comerciales · dosis de insumos · cálculo de ROI",
             9.5, C["risk"], True, "Segoe UI Semibold"),
        ], bg=C["surface"], border_hex=C["border"], radius=10, pad=(14, 14, 20, 20)),
    ]
    v += message("Decisión: aprobar el piloto en Brasil y México; el simulador queda en espera.",
                 "Ampliar a los mercados andinos solo después de validar con años futuros.",
                 "Los escenarios son hipotéticos: no son pronósticos comerciales.")
    v.append(source("Escenarios sobre 445 combinaciones país–cultivo (2024) · error de validación por país."))
    br.write_page("v5_decision", "05 | Decisión", v, canvas_bg=C["canvas"])

    # Tipografía consistente en todos los visuales
    for vf in pages_dir.rglob("visual.json"):
        obj = json.loads(vf.read_text(encoding="utf-8"))
        normalize_fonts(obj)
        write_json(vf, obj)

    design_src = BASE_DIR / "docs" / "design_system.md"
    if design_src.exists():
        shutil.copy2(design_src, V2_DIR / "docs" / "design_system.md")

    (V2_DIR / "README_V2.md").write_text(
        "# BPA Power BI V2 — AgriDecide\n\n"
        "Proyecto independiente creado sin modificar el proyecto Power BI original.\n\n"
        "- Archivo: `powerbi/BPA_AgriDecision.pbip`\n"
        "- Modelo: `powerbi/BPA_AgriDecision.SemanticModel`\n"
        "- Reporte: `powerbi/BPA_AgriDecision.Report`\n"
        "- Páginas principales: 6 si existe Outputs/comparison_experiments.csv; 5 sin esa fuente\n"
        "- Sistema de diseño: `docs/design_system.md` (tokens, tipografía Segoe UI, retícula, componentes)\n"
        "- Tema: `StaticResources/RegisteredResources/agri_decision_theme.json`\n"
        "- Lectura ejecutiva: pregunta de negocio → KPIs → gráficos con título-conclusión → Mensaje clave\n"
        "- Tablas resumen `Exec_*`: cifras fijas verificadas en `Outputs/*.csv`, con etiquetas en español\n"
        "- Simulador: resultados agregados de `Outputs/scenario_predictions.csv` (supuestos hipotéticos)\n",
        encoding="utf-8",
    )
    if (BASE_DIR / "Outputs" / "comparison_experiments.csv").exists():
        from build_comparison_page import build_comparison
        build_comparison()
    if (BASE_DIR / "Outputs" / "df_eda.csv").exists():
        from build_panorama_eda import build_panorama_eda
        build_panorama_eda()
    print(f"Proyecto nuevo creado: {V2_DIR}")


if __name__ == "__main__":
    main()
