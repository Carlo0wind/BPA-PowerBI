"""Genera y actualiza únicamente la capa visual PBIR (powerbi/BPA_Executive.Report).

No modifica powerbi/BPA_Executive.SemanticModel (conserva las 15 tablas, 50 medidas
y el parámetro de campo Param_Metrica_Selector).

Uso:
    python build_powerbi_report.py
"""
import hashlib
import json
import shutil
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PBI_ROOT = BASE_DIR / "powerbi"
PROJECT_NAME = "BPA_Executive"
RPT_DIR = PBI_ROOT / f"{PROJECT_NAME}.Report"

# Paleta corporativa Executive Clean (estándar Microsoft Fabric / Big Four)
NAVY = "#0F2744"
NAVY_DARK = "#0A1B30"
NAVY_LIGHT = "#1A3A5C"
TEAL = "#0D7C66"
TEAL_SOFT = "#E6F4F1"
BLUE = "#2563EB"
AMBER = "#D97706"
AMBER_SOFT = "#FEF3C7"
CRIMSON = "#C81E1E"
CRIMSON_SOFT = "#FEE2E2"
CANVAS_BG = "#F4F6F9"
SURFACE = "#FFFFFF"
PANEL_BG = "#EEF2F7"
BORDER = "#E2E8F0"
GRIDLINE = "#E2E8F0"
TEXT_MAIN = "#1E293B"
TEXT_MUTED = "#64748B"
ROW_ALT = "#F8FAFC"

# Preservar versiones de esquema actuales de Power BI Desktop en este proyecto
SCHEMA_REPORT = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.4.0/schema.json"
SCHEMA_VERSION = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json"
SCHEMA_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"
SCHEMA_BOOKMARKS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json"
SCHEMA_BOOKMARK = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/2.2.0/schema.json"

THEME_FILENAME = "theme_bpa_executive-f7a4c219.json"


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"bpa-pbi-v2::{seed}"))


def filter_id(seed: str) -> str:
    return "Filter" + hashlib.sha1(f"bpa-flt::{seed}".encode("utf-8")).hexdigest()[:24]


def write_json(path: Path, obj: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    path.write_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))


# =====================================================================
# HELPERS PBIR
# =====================================================================

def lit_str(v: str) -> dict:
    escaped = v.replace("'", "''")
    return {"expr": {"Literal": {"Value": f"'{escaped}'"}}}


def lit_bool(v: bool) -> dict:
    return {"expr": {"Literal": {"Value": "true" if v else "false"}}}


def lit_num(v) -> dict:
    return {"expr": {"Literal": {"Value": f"{v}D"}}}


def lit_int(v: int) -> dict:
    return {"expr": {"Literal": {"Value": f"{v}L"}}}


def solid_color(hex_color: str) -> dict:
    return {"solid": {"color": lit_str(hex_color)}}


def col_proj(entity: str, prop: str, display: str = None, active: bool = False) -> dict:
    p = {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if display:
        p["displayName"] = display
    if active:
        p["active"] = True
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


def vco_padding(top: int, bottom: int, left: int, right: int) -> list:
    return [{
        "properties": {
            "top": lit_num(top),
            "bottom": lit_num(bottom),
            "left": lit_num(left),
            "right": lit_num(right),
        }
    }]


def card_container_style(title: str = None, subtitle: str = None,
                         bg: str = SURFACE, show_border: bool = True,
                         tooltip_page: str = None, pad: tuple = (8, 8, 10, 10)) -> dict:
    vco = {
        "background": [{"properties": {"show": lit_bool(True), "color": solid_color(bg), "transparency": lit_num(0)}}],
        "border": [{"properties": {"show": lit_bool(show_border), "color": solid_color(BORDER), "radius": lit_num(8)}}],
        "padding": vco_padding(*pad),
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
            "fontFamily": lit_str("Segoe UI"),
        }}]
    if tooltip_page:
        vco["visualTooltip"] = [{"properties": {
            "show": lit_bool(True),
            "type": lit_str("Canvas"),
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
                 bg: str = None, align: str = "left") -> dict:
    paragraphs = []
    for line in text.split("\n"):
        paragraphs.append({
            "textRuns": [{
                "value": line,
                "textStyle": {
                    "fontFamily": "Segoe UI Semibold" if bold else "Segoe UI",
                    "fontSize": f"{font_size}pt",
                    "fontWeight": "bold" if bold else "normal",
                    "color": color,
                },
            }],
            "horizontalTextAlignment": align,
        })
    objs = {"general": [{"properties": {"paragraphs": paragraphs}}]}
    vco = {
        "background": [{"properties": {"show": lit_bool(bg is not None), "color": solid_color(bg or SURFACE)}}],
        "border": [{"properties": {"show": lit_bool(bg is not None), "color": solid_color(BORDER), "radius": lit_num(6)}}],
        "padding": vco_padding(0, 0, 4 if bg else 0, 4 if bg else 0),
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(name, "textbox", x, y, w, h, z=z, objects=objs, vco=vco)


def make_nav_button(name: str, x: float, y: float, w: float, h: float, z: int,
                    label: str, target_page: str = None, bookmark_name: str = None,
                    active: bool = False, fill_hex: str = None,
                    text_color: str = None, border_hex: str = None,
                    font_size: int = 9) -> dict:
    fill_color = fill_hex or (TEAL if active else NAVY)
    txt_color = text_color or ("#FFFFFF" if active else "#CBD5E1")
    objs = {
        "icon": [{"properties": {"shapeType": lit_str("blank")}}],
        "text": [{
            "properties": {
                "show": lit_bool(True),
                "text": lit_str(label),
                "fontColor": solid_color(txt_color),
                "fontSize": lit_num(font_size),
                "bold": lit_bool(active or fill_hex is not None),
                "fontFamily": lit_str("Segoe UI Semibold"),
                "horizontalAlignment": lit_str("center"),
            },
            "selector": {"id": "default"},
        }],
        "fill": [{
            "properties": {
                "show": lit_bool(True),
                "fillColor": solid_color(fill_color),
                "transparency": lit_num(0),
            },
            "selector": {"id": "default"},
        }],
        "outline": [{
            "properties": {
                "show": lit_bool(border_hex is not None),
                "lineColor": solid_color(border_hex or fill_color),
                "weight": lit_num(1),
            },
            "selector": {"id": "default"},
        }],
    }
    link_props = {"show": lit_bool(True)}
    if bookmark_name:
        link_props["type"] = lit_str("Bookmark")
        link_props["bookmark"] = lit_str(bookmark_name)
    elif target_page:
        link_props["type"] = lit_str("PageNavigation")
        link_props["navigationSection"] = lit_str(target_page)

    vco = {
        "background": [{"properties": {"show": lit_bool(False)}}],
        "border": [{"properties": {"show": lit_bool(False)}}],
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
        "visualLink": [{"properties": link_props}],
    }
    return make_visual(name, "actionButton", x, y, w, h, z=z, objects=objs, vco=vco)


def make_kpi_card(name: str, x: float, y: float, w: float, h: float, z: int,
                  measure_name: str, label: str, accent: str = NAVY,
                  font_size: int = 18, label_size: int = 9,
                  value_color: str = NAVY, show_label: bool = True,
                  compact: bool = False) -> dict:
    """Modern cardVisual with flush accent bar, zero inner chrome, no legacy card."""
    accent_pos = "Top" if compact else "Left"
    accent_w = 3 if compact else 4
    objs = {
        "value": [{
            "properties": {
                "fontColor": solid_color(value_color),
                "fontSize": lit_num(font_size),
                "bold": lit_bool(True),
                "fontFamily": lit_str("DIN"),
                "horizontalAlignment": lit_str("center" if compact else "left"),
            },
            "selector": {"id": "default"},
        }],
        "label": [{
            "properties": {
                "show": lit_bool(show_label),
                "text": lit_str(label),
                "fontColor": solid_color(TEXT_MUTED),
                "fontSize": lit_num(label_size),
                "bold": lit_bool(True),
                "fontFamily": lit_str("Segoe UI Semibold"),
                "position": lit_str("aboveValue"),
                "horizontalAlignment": lit_str("center" if compact else "left"),
            },
            "selector": {"id": "default"},
        }],
        "outline": [{
            "properties": {"show": lit_bool(False)},
            "selector": {"id": "default"},
        }],
        "accentBar": [{
            "properties": {
                "show": lit_bool(accent is not None),
                "position": lit_str(accent_pos),
                "width": lit_num(accent_w),
                "color": solid_color(accent or NAVY),
                "transparency": lit_num(0),
            },
            "selector": {"id": "default"},
        }],
        "padding": [{
            "properties": {"paddingUniform": lit_num(2 if compact else 8)},
            "selector": {"id": "default"},
        }],
        "layout": [{
            "properties": {
                "paddingUniform": lit_num(0),
                "backgroundShow": lit_bool(False),
            },
            "selector": {"id": "default"},
        }],
    }
    vco = {
        "background": [{"properties": {"show": lit_bool(True), "color": solid_color(SURFACE), "transparency": lit_num(0)}}],
        "border": [{"properties": {"show": lit_bool(True), "color": solid_color(BORDER), "radius": lit_num(8)}}],
        "dropShadow": [{"properties": {
            "show": lit_bool(not compact),
            "color": solid_color(NAVY),
            "transparency": lit_num(92),
            "position": lit_str("Outer"),
            "preset": lit_str("Bottom"),
        }}],
        "title": [{"properties": {"show": lit_bool(False)}}],
        "padding": vco_padding(0, 0, 0, 0),
        "spacing": [{
            "properties": {
                "customizeSpacing": lit_bool(True),
                "verticalSpacing": lit_num(1 if compact else 2),
            },
            "selector": {"id": "default"},
        }],
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(
        name, "cardVisual", x, y, w, h, z=z,
        query_state={"Data": {"projections": [meas_proj("Tabla_Medidas", measure_name, display=label)]}},
        objects=objs, vco=vco,
    )


def make_badge_card(name: str, x: float, y: float, w: float, h: float, z: int) -> dict:
    """Modern cardVisual used as a frameless single-line governance badge in header."""
    objs = {
        "value": [{
            "properties": {
                "fontColor": solid_color(TEXT_MUTED),
                "fontSize": lit_num(8),
                "bold": lit_bool(False),
                "fontFamily": lit_str("Segoe UI"),
                "horizontalAlignment": lit_str("left"),
                "textWrap": lit_bool(False),
            },
            "selector": {"id": "default"},
        }],
        "label": [{
            "properties": {"show": lit_bool(False)},
            "selector": {"id": "default"},
        }],
        "outline": [{
            "properties": {"show": lit_bool(False)},
            "selector": {"id": "default"},
        }],
        "accentBar": [{
            "properties": {"show": lit_bool(False)},
            "selector": {"id": "default"},
        }],
        "fillCustom": [{
            "properties": {"show": lit_bool(False)},
            "selector": {"id": "default"},
        }],
        "padding": [{
            "properties": {"paddingUniform": lit_num(0)},
            "selector": {"id": "default"},
        }],
        "layout": [{
            "properties": {"paddingUniform": lit_num(0), "backgroundShow": lit_bool(False)},
            "selector": {"id": "default"},
        }],
    }
    vco = {
        "background": [{"properties": {"show": lit_bool(False)}}],
        "border": [{"properties": {"show": lit_bool(False)}}],
        "title": [{"properties": {"show": lit_bool(False)}}],
        "padding": vco_padding(0, 0, 0, 0),
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(
        name, "cardVisual", x, y, w, h, z=z,
        query_state={"Data": {"projections": [meas_proj("Tabla_Medidas", "Badge Gobierno ML")]}},
        objects=objs, vco=vco,
    )


def make_slicer(name: str, x: float, y: float, w: float, h: float, z: int,
                entity: str, prop: str, header: str, mode: str = "Dropdown",
                sync_name: str = None, bg: str = SURFACE, pad: int = 8) -> dict:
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
    vco = {
        "background": [{"properties": {"show": lit_bool(True), "color": solid_color(bg), "transparency": lit_num(0)}}],
        "border": [{"properties": {"show": lit_bool(True), "color": solid_color(BORDER), "radius": lit_num(6)}}],
        "padding": vco_padding(pad, pad, pad, pad),
        "title": [{"properties": {"show": lit_bool(False)}}],
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    sync = {"groupName": sync_name, "fieldChanges": True, "filterChanges": True} if sync_name else None
    return make_visual(
        name, "slicer", x, y, w, h, z=z,
        query_state={"Values": {"projections": [col_proj(entity, prop)]}},
        objects=objs, vco=vco, sync_group=sync,
    )


def wape_fillrule_values(query_ref: str = "Tabla_Medidas.WAPE %") -> list:
    """3-stop divergent FillRule for WAPE % heatmap (low=teal, mid=amber, high=crimson)."""
    return [{
        "properties": {
            "backColor": {
                "solid": {
                    "color": {
                        "expr": {
                            "FillRule": {
                                "Input": {"SelectRef": {"ExpressionName": query_ref}},
                                "FillRule": {
                                    "linearGradient3": {
                                        "min": {
                                            "color": {"Literal": {"Value": f"'{TEAL_SOFT}'"}},
                                            "value": {"Literal": {"Value": "0.05D"}},
                                        },
                                        "mid": {
                                            "color": {"Literal": {"Value": f"'{AMBER_SOFT}'"}},
                                            "value": {"Literal": {"Value": "0.15D"}},
                                        },
                                        "max": {
                                            "color": {"Literal": {"Value": f"'{CRIMSON_SOFT}'"}},
                                            "value": {"Literal": {"Value": "0.35D"}},
                                        },
                                        "nullColoringStrategy": {
                                            "strategy": {"Literal": {"Value": "'noColor'"}}
                                        },
                                    }
                                },
                            }
                        }
                    }
                }
            }
        },
        "selector": {
            "data": [{"dataViewWildcard": {"matchingOption": 1}}],
            "metadata": query_ref,
        },
    }]


def make_chrome(page_id: str, page_title: str, include_global_slicers: bool = True) -> list:
    """Sidebar Navy + Top Header Bar (h=80) + 3 global dropdown slicers (h=76, zero clipping)."""
    visuals = []
    # Left Navigation Sidebar (84px)
    visuals.append(make_shape("nav_bg", 0, 0, 84, 720, 100, NAVY))
    visuals.append(make_textbox("nav_brand", 4, 12, 76, 46, 110, "BPA\nAGRI-AI", font_size=11, color="#FFFFFF", bold=True, align="center"))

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
            f"nav_{pid}", 6, 76 + idx * 54, 72, 44, 120 + idx,
            lbl, target_page=pid, active=(pid == page_id),
        ))

    # Bottom Reset Bookmark Button in Sidebar
    visuals.append(make_nav_button(
        "nav_reset", 6, 664, 72, 42, 130,
        "↺ Reset", bookmark_name="bm_vista_ejecutiva",
        fill_hex=NAVY_LIGHT, text_color="#FFFFFF", border_hex="#33557A", font_size=9,
    ))

    # Top Header Bar (80px tall so h=76 slicers fit with zero clipping)
    visuals.append(make_shape("hdr_bg", 84, 0, 1196, 80, 100, SURFACE, border_hex=BORDER))
    visuals.append(make_textbox("hdr_title", 100, 6, 646, 38, 110, page_title, font_size=14, color=NAVY, bold=True))
    visuals.append(make_badge_card("hdr_badge", 100, 42, 646, 34, 115))

    if include_global_slicers:
        visuals.append(make_slicer("slc_pais", 756, 2, 166, 76, 200, "Dim_Pais", "Pais", "País", "Dropdown", "sync_pais"))
        visuals.append(make_slicer("slc_grupo", 930, 2, 166, 76, 201, "Dim_Cultivo", "Grupo", "Grupo", "Dropdown", "sync_grupo"))
        visuals.append(make_slicer("slc_anio", 1104, 2, 164, 76, 202, "Dim_Anio", "Anio", "Año", "Dropdown", "sync_anio"))

    return visuals


def write_page(page_id: str, display_name: str, visuals: list, width: int = 1280, height: int = 720,
               page_type: str = None, visibility: str = None, page_binding: dict = None,
               filter_config: dict = None):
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
            "outspacePane": [{
                "properties": {
                    "backgroundColor": solid_color(SURFACE),
                    "foregroundColor": solid_color(NAVY),
                    "border": lit_bool(True),
                    "borderColor": solid_color(BORDER),
                }
            }],
        },
    }
    if page_type:
        page_obj["type"] = page_type
    if visibility:
        page_obj["visibility"] = visibility
    if page_binding:
        page_obj["pageBinding"] = page_binding
    if filter_config:
        page_obj["filterConfig"] = filter_config

    write_json(pdir / "page.json", page_obj)
    for v in visuals:
        write_json(pdir / "visuals" / v["name"] / "visual.json", v)


# =====================================================================
# BUILD REPORT
# =====================================================================

def build_report():
    if not RPT_DIR.exists():
        raise FileNotFoundError(f"No existe la carpeta del reporte: {RPT_DIR}")

    # Limpiar solo páginas, bookmarks y temas custom anteriores (conservar .platform, definition.pbir, BaseThemes)
    for sub in (RPT_DIR / "definition" / "pages", RPT_DIR / "definition" / "bookmarks"):
        if sub.exists():
            shutil.rmtree(sub)

    reg_dir = RPT_DIR / "StaticResources" / "RegisteredResources"
    reg_dir.mkdir(parents=True, exist_ok=True)
    for old_theme in reg_dir.glob("theme_bpa_executive*.json"):
        old_theme.unlink()

    # 1. Tema corporativo enriquecido (cache-busted GUID, .json en filename y en "name")
    theme = {
        "name": THEME_FILENAME,
        "dataColors": [NAVY, TEAL, BLUE, AMBER, TEXT_MUTED, "#0891B2", "#7C3AED", CRIMSON],
        "background": SURFACE,
        "foreground": TEXT_MAIN,
        "tableAccent": NAVY,
        "good": TEAL,
        "neutral": AMBER,
        "bad": CRIMSON,
        "maximum": CRIMSON,
        "center": AMBER,
        "minimum": TEAL,
        "textClasses": {
            "callout": {"fontSize": 20, "fontFace": "DIN", "color": NAVY},
            "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": NAVY},
            "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": NAVY},
            "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": TEXT_MUTED},
        },
        "visualStyles": {
            "*": {
                "*": {
                    "background": [{"color": {"solid": {"color": SURFACE}}, "transparency": 0}],
                    "border": [{"show": True, "color": {"solid": {"color": BORDER}}, "radius": 8}],
                    "title": [{"fontFamily": "Segoe UI Semibold", "fontSize": 11, "fontColor": {"solid": {"color": NAVY}}}],
                    "legend": [{"show": True, "position": "Top", "fontFamily": "Segoe UI", "fontSize": 9, "labelColor": {"solid": {"color": TEXT_MAIN}}}],
                    "categoryAxis": [{"showAxisTitle": False, "fontFamily": "Segoe UI", "fontSize": 9, "labelColor": {"solid": {"color": TEXT_MUTED}}}],
                    "valueAxis": [{"showAxisTitle": False, "fontFamily": "Segoe UI", "fontSize": 9, "labelColor": {"solid": {"color": TEXT_MUTED}}, "gridlineShow": True, "gridlineStyle": "dotted", "gridlineColor": {"solid": {"color": GRIDLINE}}}],
                }
            },
            "page": {
                "*": {
                    "background": [{"color": {"solid": {"color": CANVAS_BG}}, "transparency": 0}],
                    "outspace": [{"color": {"solid": {"color": CANVAS_BG}}, "transparency": 0}],
                }
            },
            "tableEx": {
                "*": {
                    "columnHeaders": [{"fontColor": {"solid": {"color": SURFACE}}, "backColor": {"solid": {"color": NAVY}}, "fontFamily": "Segoe UI Semibold", "fontSize": 9}],
                    "values": [{"fontColorPrimary": {"solid": {"color": TEXT_MAIN}}, "backColorPrimary": {"solid": {"color": SURFACE}}, "fontColorSecondary": {"solid": {"color": TEXT_MAIN}}, "backColorSecondary": {"solid": {"color": ROW_ALT}}, "fontFamily": "Segoe UI", "fontSize": 9}],
                    "total": [{"fontColor": {"solid": {"color": NAVY}}, "backColor": {"solid": {"color": PANEL_BG}}, "bold": True, "fontSize": 9}],
                }
            },
            "pivotTable": {
                "*": {
                    "columnHeaders": [{"fontColor": {"solid": {"color": SURFACE}}, "backColor": {"solid": {"color": NAVY}}, "fontFamily": "Segoe UI Semibold", "fontSize": 9}],
                    "rowHeaders": [{"fontColor": {"solid": {"color": NAVY}}, "fontFamily": "Segoe UI Semibold", "fontSize": 9}],
                    "values": [{"fontColorPrimary": {"solid": {"color": TEXT_MAIN}}, "backColorPrimary": {"solid": {"color": SURFACE}}, "fontColorSecondary": {"solid": {"color": TEXT_MAIN}}, "backColorSecondary": {"solid": {"color": ROW_ALT}}, "fontFamily": "Segoe UI", "fontSize": 9}],
                }
            },
        },
    }
    write_json(reg_dir / THEME_FILENAME, theme)

    # 2. definition/version.json y definition/report.json
    write_json(RPT_DIR / "definition" / "version.json", {
        "$schema": SCHEMA_VERSION,
        "version": "2.0.0",
    })
    write_json(RPT_DIR / "definition" / "report.json", {
        "$schema": SCHEMA_REPORT,
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"},
                "type": "SharedResources",
            },
            "customTheme": {
                "name": THEME_FILENAME,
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
                "items": [{"name": THEME_FILENAME, "path": THEME_FILENAME, "type": "CustomTheme"}],
            },
        ],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "exportDataMode": "AllowSummarized",
            "defaultFilterActionIsDataFilter": True,
            "useEnhancedTooltips": True,
        },
        "linguisticSchemaSyncVersion": 2,
    })

    # -----------------------------------------------------------------
    # PÁGINA 01: 01 | Executive Summary
    # -----------------------------------------------------------------
    p1 = make_chrome("p01_exec", "01 | Executive Summary — Predicción Agrícola")
    p1.append(make_kpi_card("kpi_real", 100, 88, 224, 84, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", NAVY, font_size=19))
    p1.append(make_kpi_card("kpi_pred", 336, 88, 224, 84, 302, "Produccion Predicha (t)", "PRODUCCIÓN PREDICHA (t)", TEAL, font_size=19))
    p1.append(make_kpi_card("kpi_prec", 572, 88, 224, 84, 304, "Precision Modelo %", "PRECISIÓN GLOBAL (1 - WAPE)", TEAL, font_size=20, value_color=TEAL))
    p1.append(make_kpi_card("kpi_r2", 808, 88, 224, 84, 306, "R2 Holdout Oficial", "R² HOLD-OUT VALIDACIÓN", BLUE, font_size=20))
    p1.append(make_kpi_card("kpi_cov", 1044, 88, 224, 84, 308, "Cobertura +-20%", "COBERTURA ERROR ±20%", AMBER, font_size=20))

    p1.append(make_visual(
        "p1_line_hist", "lineChart", 100, 182, 760, 258, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Producción Predicha (t)"),
                meas_proj("Tabla_Medidas", "Produccion Media Movil 3A (t)", "Media Móvil 3A"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
                {"properties": {"fill": solid_color("#94A3B8")}, "selector": {"metadata": "Tabla_Medidas.Produccion Media Movil 3A (t)"}},
            ],
            "lineStyles": [
                {"properties": {"strokeWidth": lit_num(2.5), "lineStyle": lit_str("solid")}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"strokeWidth": lit_num(2.5), "lineStyle": lit_str("dashed")}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
                {"properties": {"strokeWidth": lit_num(1.5), "lineStyle": lit_str("dotted")}, "selector": {"metadata": "Tabla_Medidas.Produccion Media Movil 3A (t)"}},
            ],
        },
        vco=card_container_style("Evolución Histórica: Producción Real vs Predicha (2002–2024)",
                                 "Toneladas agregadas • Línea punteada = predicción ML • Media móvil 3 años", tooltip_page="tt_resumen"),
    ))

    p1.append(make_visual(
        "p1_bar_pais", "clusteredBarChart", 872, 182, 396, 258, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        objects={
            "dataPoint": [{"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}}],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(9)}}],
            "legend": [{"properties": {"show": lit_bool(False)}}],
        },
        vco=card_container_style("Producción Real por País", "Brasil y EE. UU. concentran ~87% del volumen", tooltip_page="tt_resumen"),
    ))

    p1.append(make_visual(
        "p1_bar_cult", "clusteredBarChart", 100, 450, 575, 258, z=402,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo", "Cultivo", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
        },
        vco=card_container_style("Principales Cultivos: Real vs Predicha (t)", "Clic derecho en un cultivo → Obtener detalles (Drill-through)", tooltip_page="tt_resumen"),
    ))

    p1.append(make_visual(
        "p1_tbl_alertas", "tableEx", 687, 450, 581, 258, z=403,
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
        objects={"values": wape_fillrule_values("Tabla_Medidas.WAPE %")},
        vco=card_container_style("Control de Desviaciones por País y Grupo", "Semáforo WAPE % • Ordenado por error absoluto"),
    ))
    write_page("p01_exec", "01 | Executive Summary", p1)

    # -----------------------------------------------------------------
    # PÁGINA 02: 02 | Model Governance
    # -----------------------------------------------------------------
    p2 = make_chrome("p02_model", "02 | Model Governance & Precision — Calidad ML")
    p2.append(make_kpi_card("p2_r2", 100, 88, 224, 84, 300, "R2 Holdout Oficial", "R² HOLD-OUT OFICIAL", TEAL, font_size=20, value_color=TEAL))
    p2.append(make_kpi_card("p2_rmse", 336, 88, 224, 84, 302, "RMSE Holdout Oficial (t)", "RMSE HOLD-OUT (t)", NAVY, font_size=19))
    p2.append(make_kpi_card("p2_wape", 572, 88, 224, 84, 304, "WAPE Solo Validacion %", "WAPE VALIDACIÓN %", AMBER, font_size=20))
    p2.append(make_kpi_card("p2_cands", 808, 88, 224, 84, 306, "Candidatos en Rango Valido", "CANDIDATOS [0.78–0.95]", BLUE, font_size=20))

    # Toggle de Bookmark + Slicer Conjunto_Seleccion en columna derecha de la fila KPI
    p2.append(make_nav_button(
        "p2_btn_val", 1044, 88, 108, 38, 310, "Solo Validación",
        bookmark_name="bm_solo_validacion", fill_hex=TEAL, text_color="#FFFFFF", font_size=8,
    ))
    p2.append(make_nav_button(
        "p2_btn_all", 1158, 88, 110, 38, 311, "Vista Completa",
        bookmark_name="bm_vista_completa", fill_hex=SURFACE, text_color=NAVY, border_hex=BORDER, font_size=8,
    ))
    p2.append(make_textbox(
        "p2_info_val", 1044, 128, 224, 44, 312,
        "Modelo final reentrenado con 100%;\nmétrica oficial: R² Hold-out (20%).",
        font_size=7.5, color=TEXT_MUTED, bold=False,
    ))

    p2.append(make_visual(
        "p2_scatter", "scatterChart", 100, 182, 580, 258, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo")]},
            "X": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)")]},
            "Size": {"projections": [meas_proj("Tabla_Medidas", "Error Absoluto (t)")]},
            "Series": {"projections": [col_proj("Dim_Cultivo", "Grupo")]},
        },
        vco=card_container_style("Dispersión Real vs Predicha por Cultivo", "Tamaño = Error Absoluto • Color = Grupo"),
    ))

    r2_pos_filter = {
        "filters": [{
            "name": filter_id("p2_bar_cands_r2_pos"),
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
        "p2_bar_cands", "clusteredBarChart", 692, 182, 576, 258, z=401,
        query_state={
            "Category": {"projections": [col_proj("Fact_Candidatos_Modelo", "Modelo", "Modelo Candidato", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "R2 Candidato", "R² Validación")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "R2 Candidato")["field"], "direction": "Descending"}]},
        filter_config=r2_pos_filter,
        objects={
            "dataPoint": [{"properties": {"fill": solid_color(BLUE)}, "selector": {"metadata": "Tabla_Medidas.R2 Candidato"}}],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(9)}}],
            "legend": [{"properties": {"show": lit_bool(False)}}],
            "xAxisReferenceLine": [
                {
                    "properties": {
                        "show": lit_bool(True),
                        "displayName": lit_str("Mín 0.78"),
                        "value": lit_num(0.78),
                        "lineColor": solid_color(AMBER),
                        "style": lit_str("dashed"),
                        "width": lit_num(1.5),
                        "dataLabelShow": lit_bool(True),
                        "dataLabelText": lit_str("Name"),
                        "dataLabelColor": solid_color(AMBER),
                    },
                    "selector": {"id": "min_078"},
                },
                {
                    "properties": {
                        "show": lit_bool(True),
                        "displayName": lit_str("Máx 0.95"),
                        "value": lit_num(0.95),
                        "lineColor": solid_color(TEAL),
                        "style": lit_str("dashed"),
                        "width": lit_num(1.5),
                        "dataLabelShow": lit_bool(True),
                        "dataLabelText": lit_str("Name"),
                        "dataLabelColor": solid_color(TEAL),
                    },
                    "selector": {"id": "max_095"},
                },
            ],
        },
        vco=card_container_style("Benchmark de Candidatos ML (R² > 0)", "Banda de selección del pipeline: [0.78, 0.95] • Ganador: DecisionTree"),
    ))

    p2.append(make_visual(
        "p2_mtx_wape", "pivotTable", 100, 450, 580, 258, z=402,
        query_state={
            "Rows": {"projections": [col_proj("Dim_Cultivo", "Grupo", "Grupo")]},
            "Columns": {"projections": [col_proj("Dim_Pais", "Pais", "País")]},
            "Values": {"projections": [meas_proj("Tabla_Medidas", "WAPE %", "WAPE %")]},
        },
        objects={"values": wape_fillrule_values("Tabla_Medidas.WAPE %")},
        vco=card_container_style("Heatmap de Error WAPE % — Grupo × País", "Verde ≤5% • Ámbar 15% • Rojo ≥35%"),
    ))

    p2.append(make_visual(
        "p2_tbl_metrics", "tableEx", 692, 450, 576, 258, z=403,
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
        objects={"total": [{"properties": {"totals": lit_bool(False)}}]},
        vco=card_container_style("Auditoría de Entrenamiento (Hold-out vs In-Sample)",
                                 "Referencia oficial: Validacion_holdout_seleccion (20% estratificado)"),
    ))
    write_page("p02_model", "02 | Model Governance", p2)

    # -----------------------------------------------------------------
    # PÁGINA 03: 03 | Crop Portfolio
    # -----------------------------------------------------------------
    p3 = make_chrome("p03_crops", "03 | Crop Portfolio — Análisis por Cultivo y Grupo")
    p3.append(make_kpi_card("p3_real", 100, 88, 282, 84, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", NAVY, font_size=20))
    p3.append(make_kpi_card("p3_rend", 394, 88, 282, 84, 302, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO MEDIO (t/ha)", TEAL, font_size=20))
    p3.append(make_kpi_card("p3_wape", 688, 88, 282, 84, 304, "WAPE %", "WAPE PORTAFOLIO %", AMBER, font_size=20))
    p3.append(make_kpi_card("p3_cov", 982, 88, 286, 84, 306, "Cobertura +-20%", "COBERTURA ±20%", BLUE, font_size=20))

    p3.append(make_visual(
        "p3_pareto", "lineClusteredColumnComboChart", 100, 182, 720, 258, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo", "Cultivo", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)")]},
            "Y2": {"projections": [meas_proj("Tabla_Medidas", "Produccion Acumulada Pareto %", "% Acumulado")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(AMBER)}, "selector": {"metadata": "Tabla_Medidas.Produccion Acumulada Pareto %"}},
            ],
        },
        vco=card_container_style("Concentración Pareto de Producción por Cultivo", "Sugar cane, Maize y Soya beans lideran el portafolio"),
    ))

    p3.append(make_visual(
        "p3_tree", "treemap", 832, 182, 436, 258, z=401,
        query_state={
            "Group": {"projections": [col_proj("Dim_Cultivo", "Grupo", "Grupo")]},
            "Values": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)")]},
        },
        vco=card_container_style("Composición por Grupo de Cultivos", "Nota: 'Others' incluye Sugar cane", tooltip_page="tt_resumen"),
    ))

    p3.append(make_visual(
        "p3_tbl_crops", "tableEx", 100, 450, 1168, 258, z=402,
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
        objects={"values": wape_fillrule_values("Tabla_Medidas.WAPE %")},
        vco=card_container_style("Detalle Ejecutivo por Cultivo (92 Cultivos)", "Clic derecho en una fila → Obtener detalles (Drill-through)"),
    ))
    write_page("p03_crops", "03 | Crop Portfolio", p3)

    # -----------------------------------------------------------------
    # PÁGINA 04: 04 | Country & Regional (con Field Parameter dinámico)
    # -----------------------------------------------------------------
    p4 = make_chrome("p04_country", "04 | Country & Regional — Desempeño Geográfico")
    p4.append(make_kpi_card("p4_real", 100, 88, 282, 84, 300, "Produccion Real (t)", "PRODUCCIÓN REGIONAL (t)", NAVY, font_size=20))
    p4.append(make_kpi_card("p4_prec", 394, 88, 282, 84, 302, "Precision Modelo %", "PRECISIÓN REGIONAL", TEAL, font_size=20, value_color=TEAL))
    p4.append(make_kpi_card("p4_rend", 688, 88, 282, 84, 304, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO MEDIO (t/ha)", BLUE, font_size=20))
    p4.append(make_kpi_card("p4_cagr", 982, 88, 286, 84, 306, "CAGR Historico %", "CAGR HISTÓRICO", AMBER, font_size=20))

    p4.append(make_visual(
        "p4_bar_ctry", "clusteredBarChart", 100, 182, 470, 258, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(8)}}],
        },
        vco=card_container_style("Ranking por País: Producción Real vs Predicha", "Brasil y EE. UU. concentran ~87% del volumen", tooltip_page="tt_resumen"),
    ))

    # Small Multiples 2x3 con EJE Y INDEPENDIENTE (sharedAxis=false, scaleToFit=true)
    p4.append(make_visual(
        "p4_sm_ctry", "lineChart", 582, 182, 686, 258, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
            "Rows": {"projections": [col_proj("Dim_Pais", "Pais")]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        objects={
            "legend": [{"properties": {"show": lit_bool(False)}}],
            "smallMultiplesLayout": [{"properties": {"rowCount": lit_int(2), "columnCount": lit_int(3), "gridPadding": lit_num(2)}}],
            "valueAxis": [{"properties": {"sharedAxis": lit_bool(False), "scaleToFit": lit_bool(True)}}],
            "dataPoint": [
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
            "lineStyles": [
                {"properties": {"strokeWidth": lit_num(2), "lineStyle": lit_str("solid")}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"strokeWidth": lit_num(2), "lineStyle": lit_str("dashed")}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
        },
        vco=card_container_style("Tendencia Histórica por País (Eje Y Independiente)", "Azul sólido = Real • Verde punteado = Predicha • Escala propia por mercado"),
    ))

    # Selector de Métrica (Field Parameter Param_Metrica_Selector) + Matriz dinámica
    p4.append(make_slicer(
        "p4_slc_metric", 100, 450, 210, 258, 402,
        "Param_Metrica_Selector", "Param_Metrica_Selector", "Selector de Métrica",
        mode="Basic", bg=PANEL_BG, pad=8,
    ))
    p4.append(make_visual(
        "p4_mtx_ctry", "pivotTable", 322, 450, 946, 258, z=403,
        query_state={
            "Rows": {"projections": [col_proj("Dim_Pais", "Subregion", "Subregión"), col_proj("Dim_Pais", "Pais", "País")]},
            "Columns": {"projections": [col_proj("Dim_Cultivo", "Grupo", "Grupo")]},
            "Values": {
                "projections": [
                    meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)"),
                    meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Producción Predicha (t)"),
                    meas_proj("Tabla_Medidas", "WAPE %", "WAPE %"),
                    meas_proj("Tabla_Medidas", "Error Absoluto (t)", "Error Absoluto (t)"),
                ],
                "fieldParameters": [{
                    "parameterExpr": col_proj("Param_Metrica_Selector", "Param_Metrica_Selector")["field"],
                    "index": 0,
                    "length": 4,
                }],
            },
        },
        vco=card_container_style("Matriz Estratégica Dinámica: Subregión / País × Grupo", "Usa el selector izquierdo para cambiar la métrica en vivo"),
    ))
    write_page("p04_country", "04 | Country & Regional", p4)

    # -----------------------------------------------------------------
    # PÁGINA 05: 05 | Production Drivers
    # -----------------------------------------------------------------
    p5 = make_chrome("p05_drivers", "05 | Production Drivers — Factores Agronómicos y ML")
    p5.append(make_kpi_card("p5_area", 100, 88, 282, 84, 300, "Area Cosechada (ha)", "ÁREA COSECHADA (ha)", NAVY, font_size=20))
    p5.append(make_kpi_card("p5_rend", 394, 88, 282, 84, 302, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO EFECTIVO (t/ha)", TEAL, font_size=20))
    p5.append(make_kpi_card("p5_temp", 688, 88, 282, 84, 304, "Anomalia Termica Media (C)", "ANOMALÍA TÉRMICA (°C)", CRIMSON, font_size=20, value_color=CRIMSON))
    p5.append(make_kpi_card("p5_ins", 982, 88, 286, 84, 306, "Intensidad Insumos por ha", "INTENSIDAD INSUMOS / ha", AMBER, font_size=20))

    p5.append(make_visual(
        "p5_bar_fi", "clusteredBarChart", 100, 182, 540, 258, z=400,
        query_state={
            "Category": {"projections": [col_proj("Fact_Feature_Importance", "Feature", "Feature", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Importancia Feature %", "Peso en Modelo")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Importancia Feature %")["field"], "direction": "Descending"}]},
        objects={
            "categoryAxis": [{"properties": {"maxMarginFactor": lit_num(38), "fontSize": lit_num(8.5)}}],
            "dataPoint": [{"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Importancia Feature %"}}],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(9)}}],
            "legend": [{"properties": {"show": lit_bool(False)}}],
        },
        vco=card_container_style("Importancia de Variables — Modelo Ganador (ML)",
                                 "MAP (43%), Insecticides (24%) y Área Cosechada (24%) concentran el 90%"),
    ))

    p5.append(make_visual(
        "p5_scat_area", "scatterChart", 652, 182, 616, 258, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo")]},
            "X": {"projections": [meas_proj("Tabla_Medidas", "Area Cosechada (ha)")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)")]},
            "Series": {"projections": [col_proj("Dim_Pais", "Pais")]},
        },
        vco=card_container_style("Relación Área Cosechada (ha) vs Producción Real (t)", "Dispersión por cultivo y país"),
    ))

    p5.append(make_visual(
        "p5_combo_clima", "lineClusteredColumnComboChart", 100, 450, 580, 258, z=402,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Anomalia Termica Media (C)", "Cambio Temp. (°C)")]},
            "Y2": {"projections": [meas_proj("Tabla_Medidas", "Rendimiento Efectivo (t/ha)", "Rendimiento (t/ha)")]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(CRIMSON)}, "selector": {"metadata": "Tabla_Medidas.Anomalia Termica Media (C)"}},
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Rendimiento Efectivo (t/ha)"}},
            ],
        },
        vco=card_container_style("Anomalía Térmica (°C) vs Rendimiento Agrícola (t/ha)", "Tendencia climática anual 2002–2024"),
    ))

    p5.append(make_visual(
        "p5_bar_ins", "clusteredBarChart", 692, 450, 576, 258, z=403,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Fertilizantes Clave Total", "Fertilizantes Clave"),
                meas_proj("Tabla_Medidas", "Pesticidas Clave Total", "Pesticidas Clave"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Fertilizantes Clave Total")["field"], "direction": "Descending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Fertilizantes Clave Total"}},
                {"properties": {"fill": solid_color(AMBER)}, "selector": {"metadata": "Tabla_Medidas.Pesticidas Clave Total"}},
            ],
        },
        vco=card_container_style("Uso Estándar de Fertilizantes y Pesticidas Clave por País", "Volumen ponderado al área cosechada"),
    ))
    write_page("p05_drivers", "05 | Production Drivers", p5)

    # -----------------------------------------------------------------
    # PÁGINA 06: 06 | Future Scenarios (What-If 2025-2030)
    # -----------------------------------------------------------------
    p6 = make_chrome("p06_scenarios", "06 | Future Scenarios — Simulador What-If (2025–2030)")

    p6.append(make_shape("p6_panel", 100, 88, 270, 620, 150, PANEL_BG, border_hex=BORDER, radius=8))
    p6.append(make_textbox("p6_panel_hdr", 114, 98, 242, 34, 160, "PALANCAS WHAT-IF", font_size=11, color=NAVY, bold=True))
    p6.append(make_slicer("p6_slc_area", 114, 136, 242, 82, 210, "Param_Var_Area", "Var_Area", "Variación Área Cosechada (%)", "Dropdown", bg=SURFACE, pad=8))
    p6.append(make_slicer("p6_slc_ins", 114, 228, 242, 82, 211, "Param_Var_Insumos", "Var_Insumos", "Variación Insumos Fert./Pest. (%)", "Dropdown", bg=SURFACE, pad=8))
    p6.append(make_slicer("p6_slc_cli", 114, 320, 242, 82, 212, "Param_Shock_Climatico", "Shock_Climatico", "Shock Climático Rendimiento (%)", "Dropdown", bg=SURFACE, pad=8))
    p6.append(make_nav_button(
        "p6_btn_reset", 114, 414, 242, 36, 215, "↺ Restablecer Escenario Base",
        bookmark_name="bm_escenarios_futuros", fill_hex=NAVY, text_color="#FFFFFF", font_size=9,
    ))
    p6.append(make_textbox(
        "p6_note", 114, 460, 242, 236, 165,
        "Nota metodológica:\nSimulación paramétrica sobre la línea base del último año predicho + CAGR histórico acotado [-5%, +8%].\nElasticidades: Área 0.65 • Insumos 0.35 • Clima multiplicativo.\nBanda de incertidumbre: ±WAPE histórico. No sustituye un pronóstico ex-ante.",
        font_size=8, color=TEXT_MUTED, bold=False, bg=SURFACE,
    ))

    p6.append(make_kpi_card("p6_kpi_base", 384, 88, 286, 84, 300, "Produccion Proyectada Base (t)", "PROYECCIÓN BASE 2025–2030", NAVY, font_size=19))
    p6.append(make_kpi_card("p6_kpi_sim", 682, 88, 286, 84, 302, "Produccion Escenario Simulado (t)", "ESCENARIO SIMULADO 2025–2030", TEAL, font_size=19, value_color=TEAL))
    p6.append(make_kpi_card("p6_kpi_imp", 980, 88, 288, 84, 304, "Impacto Escenario vs Base %", "IMPACTO vs BASE %", AMBER, font_size=20))

    p6.append(make_visual(
        "p6_line_proj", "lineChart", 384, 182, 884, 258, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Horizonte_Futuro", "Anio", "Año Futuro", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Proyectada Base (t)", "Base CAGR (t)"),
                meas_proj("Tabla_Medidas", "Produccion Escenario Simulado (t)", "Escenario Simulado (t)"),
                meas_proj("Tabla_Medidas", "Banda Superior Escenario (t)", "Banda Superior (+WAPE)"),
                meas_proj("Tabla_Medidas", "Banda Inferior Escenario (t)", "Banda Inferior (-WAPE)"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Horizonte_Futuro", "Anio")["field"], "direction": "Ascending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(TEXT_MUTED)}, "selector": {"metadata": "Tabla_Medidas.Produccion Proyectada Base (t)"}},
                {"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Escenario Simulado (t)"}},
                {"properties": {"fill": solid_color("#94A3B8")}, "selector": {"metadata": "Tabla_Medidas.Banda Superior Escenario (t)"}},
                {"properties": {"fill": solid_color("#CBD5E1")}, "selector": {"metadata": "Tabla_Medidas.Banda Inferior Escenario (t)"}},
            ],
            "lineStyles": [
                {"properties": {"strokeWidth": lit_num(2), "lineStyle": lit_str("dashed")}, "selector": {"metadata": "Tabla_Medidas.Produccion Proyectada Base (t)"}},
                {"properties": {"strokeWidth": lit_num(3), "lineStyle": lit_str("solid")}, "selector": {"metadata": "Tabla_Medidas.Produccion Escenario Simulado (t)"}},
                {"properties": {"strokeWidth": lit_num(1.5), "lineStyle": lit_str("dotted")}, "selector": {"metadata": "Tabla_Medidas.Banda Superior Escenario (t)"}},
                {"properties": {"strokeWidth": lit_num(1.5), "lineStyle": lit_str("dotted")}, "selector": {"metadata": "Tabla_Medidas.Banda Inferior Escenario (t)"}},
            ],
        },
        vco=card_container_style("Trayectoria Proyectada 2025–2030 con Banda de Incertidumbre (±WAPE)",
                                 "Ajusta los selectores de la izquierda para evaluar sensibilidad"),
    ))

    p6.append(make_visual(
        "p6_bar_imp", "clusteredBarChart", 384, 450, 884, 258, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Proyectada Base (t)", "Base (t)"),
                meas_proj("Tabla_Medidas", "Produccion Escenario Simulado (t)", "Simulado (t)"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Escenario Simulado (t)")["field"], "direction": "Descending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Proyectada Base (t)"}},
                {"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Escenario Simulado (t)"}},
            ],
        },
        vco=card_container_style("Impacto del Escenario por País (2025–2030 Acumulado)", "Comparativa Base CAGR vs Escenario Simulado"),
    ))
    write_page("p06_scenarios", "06 | Future Scenarios", p6)

    # -----------------------------------------------------------------
    # TOOLTIP PERSONALIZADO: TT_Resumen_Entidad (320 x 210)
    # -----------------------------------------------------------------
    tt = [
        make_kpi_card("tt_real", 8, 8, 98, 64, 100, "Produccion Real (t)", "Real (t)", NAVY, font_size=10, label_size=8, compact=True),
        make_kpi_card("tt_pred", 111, 8, 98, 64, 102, "Produccion Predicha (t)", "Predicha (t)", TEAL, font_size=10, label_size=8, compact=True),
        make_kpi_card("tt_wape", 214, 8, 98, 64, 104, "WAPE %", "WAPE %", AMBER, font_size=11, label_size=8, compact=True),
        make_visual(
            "tt_spark", "lineChart", 8, 78, 304, 124, z=110,
            query_state={
                "Category": {"projections": [col_proj("Dim_Anio", "Anio", active=True)]},
                "Y": {"projections": [
                    meas_proj("Tabla_Medidas", "Produccion Real (t)"),
                    meas_proj("Tabla_Medidas", "Produccion Predicha (t)"),
                ]},
            },
            sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
            objects={
                "legend": [{"properties": {"show": lit_bool(False)}}],
                "dataPoint": [
                    {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                    {"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
                ],
            },
            vco=card_container_style("Tendencia 2002–2024", bg=SURFACE, show_border=True, pad=(4, 4, 6, 6)),
        ),
    ]
    write_page(
        "tt_resumen", "TT_Resumen_Entidad", tt, width=320, height=210,
        page_type="Tooltip", visibility="HiddenInViewMode",
        page_binding={"name": det_uuid("pb::tt_resumen"), "type": "Tooltip"},
    )

    # -----------------------------------------------------------------
    # DRILL-THROUGH: Detalle Cultivo-País (con boundFilter válido)
    # -----------------------------------------------------------------
    flt_cult = filter_id("dt_cultivo")
    flt_pais = filter_id("dt_pais")
    dt = make_chrome("dt_detalle", "Detalle Drill-Through — Cultivo / País", include_global_slicers=False)
    dt.append(make_visual(
        "dt_back", "actionButton", 1146, 20, 120, 40, z=250,
        objects={
            "icon": [{"properties": {"shapeType": lit_str("back")}, "selector": {"id": "default"}}],
            "text": [{"properties": {"show": lit_bool(True), "text": lit_str("Volver"), "fontColor": solid_color("#FFFFFF"), "fontSize": lit_num(10), "bold": lit_bool(True)}, "selector": {"id": "default"}}],
            "fill": [{"properties": {"show": lit_bool(True), "fillColor": solid_color(NAVY), "transparency": lit_num(0)}, "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}],
        },
        vco={
            "background": [{"properties": {"show": lit_bool(False)}}],
            "border": [{"properties": {"show": lit_bool(False)}}],
            "visualHeader": [{"properties": {"show": lit_bool(False)}}],
            "visualLink": [{"properties": {"show": lit_bool(True), "type": lit_str("Back")}}],
        },
    ))
    dt.append(make_kpi_card("dt_real", 100, 88, 282, 84, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", NAVY, font_size=20))
    dt.append(make_kpi_card("dt_pred", 394, 88, 282, 84, 302, "Produccion Predicha (t)", "PRODUCCIÓN PREDICHA (t)", TEAL, font_size=20))
    dt.append(make_kpi_card("dt_wape", 688, 88, 282, 84, 304, "WAPE %", "WAPE %", AMBER, font_size=20))
    dt.append(make_kpi_card("dt_rend", 982, 88, 286, 84, 306, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO (t/ha)", BLUE, font_size=20))
    dt.append(make_visual(
        "dt_line", "lineChart", 100, 182, 1168, 250, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(NAVY)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(TEAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
        },
        vco=card_container_style("Serie Histórica Anual (Real vs Predicha)"),
    ))
    dt.append(make_visual(
        "dt_tbl", "tableEx", 100, 442, 1168, 266, z=401,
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
        objects={"values": wape_fillrule_values("Tabla_Medidas.WAPE %")},
        vco=card_container_style("Registro Anual Detallado"),
    ))
    write_page(
        "dt_detalle", "Detalle Cultivo-País", dt,
        page_type="Drillthrough", visibility="HiddenInViewMode",
        filter_config={
            "filters": [
                {
                    "name": flt_cult,
                    "field": col_proj("Dim_Cultivo", "Cultivo")["field"],
                    "type": "Categorical",
                    "howCreated": "Drillthrough",
                },
                {
                    "name": flt_pais,
                    "field": col_proj("Dim_Pais", "Pais")["field"],
                    "type": "Categorical",
                    "howCreated": "Drillthrough",
                },
            ]
        },
        page_binding={
            "name": det_uuid("pb::dt_detalle"),
            "type": "Drillthrough",
            "parameters": [
                {
                    "name": f"Param_{flt_cult}",
                    "boundFilter": flt_cult,
                    "fieldExpr": col_proj("Dim_Cultivo", "Cultivo")["field"],
                },
                {
                    "name": f"Param_{flt_pais}",
                    "boundFilter": flt_pais,
                    "fieldExpr": col_proj("Dim_Pais", "Pais")["field"],
                },
            ],
        },
    )

    # 3. pages.json (activa en Executive Summary)
    write_json(RPT_DIR / "definition" / "pages" / "pages.json", {
        "$schema": SCHEMA_PAGES,
        "pageOrder": [
            "p01_exec", "p02_model", "p03_crops", "p04_country",
            "p05_drivers", "p06_scenarios", "tt_resumen", "dt_detalle",
        ],
        "activePageName": "p01_exec",
    })

    # 4. Bookmarks ejecutivos
    bm_dir = RPT_DIR / "definition" / "bookmarks"
    bm_items = [
        "bm_vista_ejecutiva",
        "bm_calidad_modelo",
        "bm_solo_validacion",
        "bm_vista_completa",
        "bm_escenarios_futuros",
    ]
    write_json(bm_dir / "bookmarks.json", {
        "$schema": SCHEMA_BOOKMARKS,
        "items": [{"name": b} for b in bm_items],
    })

    for bname, bdisp, sec, opts, sec_state in [
        ("bm_vista_ejecutiva", "Vista Ejecutiva (Reset)", "p01_exec",
         {"suppressData": False, "suppressDisplay": True, "suppressActiveSection": False},
         {"visualContainers": {}}),
        ("bm_calidad_modelo", "Gobierno ML", "p02_model",
         {"suppressData": True, "suppressDisplay": True, "suppressActiveSection": False},
         {"visualContainers": {}}),
        ("bm_solo_validacion", "Solo Validación (Hold-out)", "p02_model",
         {"suppressData": False, "suppressDisplay": True, "suppressActiveSection": False},
         {
             "filters": {
                 "byExpr": [{
                     "name": filter_id("bm_val_only"),
                     "type": "Categorical",
                     "expression": col_proj("Fact_Predicciones", "Conjunto_Seleccion")["field"],
                     "filter": {
                         "Version": 2,
                         "From": [{"Name": "f", "Entity": "Fact_Predicciones", "Type": 0}],
                         "Where": [{
                             "Condition": {
                                 "In": {
                                     "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": "Conjunto_Seleccion"}}],
                                     "Values": [[{"Literal": {"Value": "'Validacion'"}}]],
                                 }
                             }
                         }],
                     },
                 }]
             },
             "visualContainers": {},
         }),
        ("bm_vista_completa", "Vista Completa (Todos)", "p02_model",
         {"suppressData": False, "suppressDisplay": True, "suppressActiveSection": False},
         {"visualContainers": {}}),
        ("bm_escenarios_futuros", "Escenarios Futuros (Reset Base)", "p06_scenarios",
         {"suppressData": False, "suppressDisplay": True, "suppressActiveSection": False},
         {"visualContainers": {}}),
    ]:
        write_json(bm_dir / f"{bname}.bookmark.json", {
            "$schema": SCHEMA_BOOKMARK,
            "displayName": bdisp,
            "name": bname,
            "options": opts,
            "explorationState": {
                "version": "1.3",
                "activeSection": sec,
                "sections": {sec: sec_state},
            },
        })

    print(f"Capa visual PBIR actualizada correctamente en: {RPT_DIR}")


if __name__ == "__main__":
    build_report()
