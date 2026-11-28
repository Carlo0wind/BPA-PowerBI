"""Genera y actualiza únicamente la capa visual PBIR (powerbi/BPA_Executive.Report)
con identidad institucional UPC — Grupo 1 y narrativa por fases del Notebook v2.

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
ASSETS_DIR = BASE_DIR / "assets"
PBI_ROOT = BASE_DIR / "powerbi"
PROJECT_NAME = "BPA_Executive"
RPT_DIR = PBI_ROOT / f"{PROJECT_NAME}.Report"

# =====================================================================
# PALETA INSTITUCIONAL UPC + DATA STORYTELLING AGRÍCOLA (TF GRUPO 1)
# =====================================================================
UPC_RED = "#D8261E"          # Rojo oficial UPC (logo informe: #DB4433)
UPC_RED_DARK = "#9E1B15"     # Rojo oscuro énfasis
UPC_RED_SOFT = "#FDECEC"     # Fondo suave alertas / destacados
CHARCOAL = "#171C23"         # Carbón editorial UPC (sidebar / tablas / títulos)
CHARCOAL_MID = "#262E3A"     # Carbón medio botones inactivos
AGRO_GREEN = "#1E7A56"       # Verde agrícola (presentación G1) — predicción / óptimo
AGRO_SOFT = "#E7F5EE"        # Verde suave semáforo
SLATE_BLUE = "#2B5B84"       # Azul analítico secundario
AMBER = "#D97706"            # Ámbar cosecha — advertencia / Pareto
AMBER_SOFT = "#FEF3C7"       # Ámbar suave semáforo
CRIMSON = "#B91C1C"          # Rojo error crítico
CRIMSON_SOFT = "#FEE2E2"     # Rojo suave semáforo
CANVAS_BG = "#F4F5F7"        # Fondo lienzo limpio
SURFACE = "#FFFFFF"          # Superficie tarjetas
PANEL_BG = "#EDF0F4"         # Panel controles What-If
BORDER = "#DCE1E8"           # Borde sutil tarjetas
GRIDLINE = "#E5E9F0"         # Líneas de grilla suaves
TEXT_MAIN = "#1E242B"        # Texto principal
TEXT_MUTED = "#5B6573"       # Texto secundario
ROW_ALT = "#F8F9FB"          # Fila alterna tablas

# Esquemas PBIR compatibles con Power BI Desktop
SCHEMA_REPORT = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.4.0/schema.json"
SCHEMA_VERSION = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json"
SCHEMA_PAGES = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"
SCHEMA_BOOKMARKS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json"
SCHEMA_BOOKMARK = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/2.2.0/schema.json"

THEME_FILENAME = "theme_bpa_upc_g1-20261126.json"
IMG_LOGO_UPC = "logo_upc.png"
IMG_HERO_AGRI = "hero_agri_aerial.jpg"
IMG_HARVEST = "harvest_combine.jpg"

PROD_APP_URL = "http://localhost:8501"


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"bpa-upc-g1-v3::{seed}"))


def filter_id(seed: str) -> str:
    return "Filter" + hashlib.sha1(f"bpa-upc-flt::{seed}".encode("utf-8")).hexdigest()[:24]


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
            "color": solid_color(CHARCOAL),
            "transparency": lit_num(92),
            "position": lit_str("Outer"),
            "preset": lit_str("Bottom"),
        }}],
    }
    if title is not None:
        vco["title"] = [{"properties": {
            "show": lit_bool(True),
            "text": lit_str(title),
            "fontColor": solid_color(CHARCOAL),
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
            "fontSize": lit_num(8.5),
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
               fill_hex: str, border_hex: str = None, radius: int = 0,
               transparency: int = 0) -> dict:
    objs = {
        "shape": [{"properties": {"tileShape": lit_str("rectangle"), "roundEdge": lit_int(radius)}}],
        "fill": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fillColor": solid_color(fill_hex),
                    "transparency": lit_num(transparency),
                },
                "selector": {"id": "default"},
            },
        ],
        "outline": [
            {"properties": {"show": lit_bool(border_hex is not None)}},
            {
                "properties": {
                    "lineColor": solid_color(border_hex or fill_hex),
                    "weight": lit_num(1),
                },
                "selector": {"id": "default"},
            },
        ],
    }
    vco = {
        "background": [{"properties": {"show": lit_bool(False)}}],
        "border": [{"properties": {"show": lit_bool(False)}}],
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(name, "shape", x, y, w, h, z=z, objects=objs, vco=vco)


def make_image(name: str, x: float, y: float, w: float, h: float, z: int,
               item_name: str, fit: str = "Fit", bg: str = None,
               border_hex: str = None, radius: int = 0, pad: int = 0) -> dict:
    objs = {
        "image": [{
            "properties": {
                "sourceType": lit_str("image"),
                "sourceFile": {
                    "image": {
                        "name": lit_str(item_name),
                        "url": {
                            "expr": {
                                "ResourcePackageItem": {
                                    "PackageName": "RegisteredResources",
                                    "PackageType": 1,
                                    "ItemName": item_name,
                                }
                            }
                        },
                    }
                },
                "fit": lit_str(fit),
                "cornerRadius": lit_int(radius),
            }
        }],
    }
    vco = {
        "background": [{"properties": {"show": lit_bool(bg is not None), "color": solid_color(bg or SURFACE), "transparency": lit_num(0)}}],
        "border": [{"properties": {"show": lit_bool(border_hex is not None), "color": solid_color(border_hex or BORDER), "radius": lit_num(radius)}}],
        "padding": vco_padding(pad, pad, pad, pad),
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(name, "image", x, y, w, h, z=z, objects=objs, vco=vco)


def make_textbox(name: str, x: float, y: float, w: float, h: float, z: int,
                 text: str, font_size: float = 12, color: str = CHARCOAL,
                 bold: bool = True, bg: str = None, border_hex: str = None,
                 align: str = "left", font_family: str = None,
                 pad: tuple = None) -> dict:
    ff = font_family or ("Segoe UI Semibold" if bold else "Segoe UI")
    paragraphs = []
    for line in text.split("\n"):
        paragraphs.append({
            "textRuns": [{
                "value": line,
                "textStyle": {
                    "fontFamily": ff,
                    "fontSize": f"{font_size}pt",
                    "fontWeight": "bold" if bold else "normal",
                    "color": color,
                },
            }],
            "horizontalTextAlignment": align,
        })
    objs = {"general": [{"properties": {"paragraphs": paragraphs}}]}
    p_vals = pad if pad else ((6, 6, 10, 10) if bg else (0, 0, 2, 2))
    vco = {
        "background": [{"properties": {"show": lit_bool(bg is not None), "color": solid_color(bg or SURFACE), "transparency": lit_num(0)}}],
        "border": [{"properties": {"show": lit_bool(border_hex is not None or bg is not None), "color": solid_color(border_hex or BORDER), "radius": lit_num(8)}}],
        "padding": vco_padding(*p_vals),
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(name, "textbox", x, y, w, h, z=z, objects=objs, vco=vco)


def make_rich_textbox(name: str, x: float, y: float, w: float, h: float, z: int,
                      lines: list, bg: str = SURFACE, border_hex: str = BORDER,
                      radius: int = 8, pad: tuple = (8, 8, 12, 12)) -> dict:
    """Textbox con múltiples párrafos y estilos distintos por línea.
    Cada elemento en lines: (text, font_size, color, bold, font_family, align)
    """
    paragraphs = []
    for item in lines:
        txt = item[0]
        fsize = item[1]
        col = item[2]
        bld = item[3]
        ff = item[4] if len(item) > 4 and item[4] else ("Segoe UI Semibold" if bld else "Segoe UI")
        aln = item[5] if len(item) > 5 else "left"
        for subline in txt.split("\n"):
            paragraphs.append({
                "textRuns": [{
                    "value": subline,
                    "textStyle": {
                        "fontFamily": ff,
                        "fontSize": f"{fsize}pt",
                        "fontWeight": "bold" if bld else "normal",
                        "color": col,
                    },
                }],
                "horizontalTextAlignment": aln,
            })
    objs = {"general": [{"properties": {"paragraphs": paragraphs}}]}
    vco = {
        "background": [{"properties": {"show": lit_bool(bg is not None), "color": solid_color(bg or SURFACE), "transparency": lit_num(0)}}],
        "border": [{"properties": {"show": lit_bool(border_hex is not None), "color": solid_color(border_hex or BORDER), "radius": lit_num(radius)}}],
        "padding": vco_padding(*pad),
        "visualHeader": [{"properties": {"show": lit_bool(False)}}],
    }
    return make_visual(name, "textbox", x, y, w, h, z=z, objects=objs, vco=vco)


def make_nav_button(name: str, x: float, y: float, w: float, h: float, z: int,
                    label: str, target_page: str = None, bookmark_name: str = None,
                    web_url: str = None, active: bool = False, fill_hex: str = None,
                    text_color: str = None, border_hex: str = None,
                    font_size: float = 8.5) -> dict:
    fill_color = fill_hex or (UPC_RED if active else CHARCOAL_MID)
    txt_color = text_color or ("#FFFFFF" if active else "#E2E8F0")
    objs = {
        "icon": [
            {"properties": {"show": lit_bool(False)}},
            {"properties": {"shapeType": lit_str("blank")}, "selector": {"id": "default"}},
        ],
        "text": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str(label),
                    "fontColor": solid_color(txt_color),
                    "fontSize": lit_num(font_size),
                    "bold": lit_bool(active or fill_hex is not None),
                    "fontFamily": lit_str("Segoe UI Semibold"),
                    "horizontalAlignment": lit_str("center"),
                    "verticalAlignment": lit_str("middle"),
                },
                "selector": {"id": "default"},
            },
        ],
        "fill": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fillColor": solid_color(fill_color),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
        ],
        "outline": [
            {"properties": {"show": lit_bool(border_hex is not None)}},
            {
                "properties": {
                    "lineColor": solid_color(border_hex or fill_color),
                    "weight": lit_num(1),
                },
                "selector": {"id": "default"},
            },
        ],
    }
    link_props = {"show": lit_bool(True)}
    if bookmark_name:
        link_props["type"] = lit_str("Bookmark")
        link_props["bookmark"] = lit_str(bookmark_name)
    elif web_url:
        link_props["type"] = lit_str("WebUrl")
        link_props["webUrl"] = lit_str(web_url)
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
                  measure_name: str, label: str, accent: str = UPC_RED,
                  font_size: int = 18, label_size: float = 8.5,
                  value_color: str = CHARCOAL, show_label: bool = True,
                  compact: bool = False) -> dict:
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
        "outline": [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}],
        "accentBar": [{
            "properties": {
                "show": lit_bool(accent is not None),
                "position": lit_str(accent_pos),
                "width": lit_num(accent_w),
                "color": solid_color(accent or UPC_RED),
                "transparency": lit_num(0),
            },
            "selector": {"id": "default"},
        }],
        "padding": [{"properties": {"paddingUniform": lit_num(2 if compact else 8)}, "selector": {"id": "default"}}],
        "layout": [{"properties": {"paddingUniform": lit_num(0), "backgroundShow": lit_bool(False)}, "selector": {"id": "default"}}],
    }
    vco = {
        "background": [{"properties": {"show": lit_bool(True), "color": solid_color(SURFACE), "transparency": lit_num(0)}}],
        "border": [{"properties": {"show": lit_bool(True), "color": solid_color(BORDER), "radius": lit_num(8)}}],
        "dropShadow": [{"properties": {
            "show": lit_bool(not compact),
            "color": solid_color(CHARCOAL),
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
        "label": [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}],
        "accentBar": [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}],
        "fillCustom": [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}],
        "padding": [{"properties": {"paddingUniform": lit_num(0)}, "selector": {"id": "default"}}],
        "layout": [{"properties": {"paddingUniform": lit_num(0), "backgroundShow": lit_bool(False)}, "selector": {"id": "default"}}],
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
                sync_name: str = None, bg: str = SURFACE, pad: int = 6) -> dict:
    objs = {
        "data": [{"properties": {"mode": lit_str(mode)}}],
        "header": [{"properties": {
            "show": lit_bool(True),
            "text": lit_str(header),
            "fontColor": solid_color(CHARCOAL),
            "textSize": lit_num(8.5),
            "bold": lit_bool(True),
        }}],
        "items": [{"properties": {"fontColor": solid_color(TEXT_MAIN), "textSize": lit_num(8.5)}}],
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
                                        "min": {"color": {"Literal": {"Value": f"'{AGRO_SOFT}'"}}, "value": {"Literal": {"Value": "0.05D"}}},
                                        "mid": {"color": {"Literal": {"Value": f"'{AMBER_SOFT}'"}}, "value": {"Literal": {"Value": "0.15D"}}},
                                        "max": {"color": {"Literal": {"Value": f"'{CRIMSON_SOFT}'"}}, "value": {"Literal": {"Value": "0.35D"}}},
                                        "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'noColor'"}}},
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
    """Sidebar Carbón UPC (96px) con Logo oficial UPC + Header corporativo con franja roja UPC + 3 slicers globales."""
    visuals = []
    visuals.append(make_shape("nav_bg", 0, 0, 96, 720, 100, CHARCOAL))
    visuals.append(make_shape("top_upc_bar", 0, 0, 1280, 4, 140, UPC_RED))
    visuals.append(make_image(
        "nav_logo_upc", 6, 12, 84, 42, 115, IMG_LOGO_UPC,
        fit="Fit", bg=SURFACE, border_hex=SURFACE, radius=6, pad=3,
    ))
    visuals.append(make_textbox(
        "nav_group_lbl", 6, 58, 84, 22, 116,
        "BPA • GRUPO 1", font_size=7.5, color="#CBD5E1", bold=True, align="center",
    ))

    nav_items = [
        ("p00_portada", "Portada UPC"),
        ("p01_eda", "01 | EDA"),
        ("p02_drivers", "02 | Features"),
        ("p03_model", "03 | Modelos"),
        ("p04_crops", "04 | Cultivos"),
        ("p05_country", "05 | Países"),
    ]
    for idx, (pid, lbl) in enumerate(nav_items):
        visuals.append(make_nav_button(
            f"nav_{pid}", 6, 92 + idx * 54, 84, 44, 120 + idx,
            lbl, target_page=pid, active=(pid == page_id), font_size=8.3,
        ))

    visuals.append(make_nav_button(
        "nav_prod_api", 6, 616, 84, 40, 134,
        "Predictor ML ↗", web_url=PROD_APP_URL,
        fill_hex=AGRO_GREEN, text_color="#FFFFFF", border_hex="#28946A", font_size=8,
    ))
    visuals.append(make_nav_button(
        "nav_reset", 6, 666, 84, 40, 135,
        "↺ Reset", bookmark_name="bm_vista_eda",
        fill_hex=UPC_RED_DARK, text_color="#FFFFFF", border_hex=UPC_RED, font_size=8.5,
    ))

    visuals.append(make_shape("hdr_bg", 96, 4, 1184, 80, 100, SURFACE, border_hex=BORDER))
    visuals.append(make_textbox(
        "hdr_title", 110, 11, 636, 30, 110, page_title,
        font_size=12, color=CHARCOAL, bold=True, font_family="Georgia",
    ))
    visuals.append(make_badge_card("hdr_badge", 110, 44, 636, 34, 115))

    if include_global_slicers:
        visuals.append(make_slicer("slc_pais", 758, 6, 164, 76, 200, "Dim_Pais", "Pais", "País", "Dropdown", "sync_pais"))
        visuals.append(make_slicer("slc_grupo", 930, 6, 164, 76, 201, "Dim_Cultivo", "Grupo", "Grupo", "Dropdown", "sync_grupo"))
        visuals.append(make_slicer("slc_anio", 1102, 6, 166, 76, 202, "Dim_Anio", "Anio", "Año", "Dropdown", "sync_anio"))

    return visuals


def write_page(page_id: str, display_name: str, visuals: list, width: int = 1280, height: int = 720,
               page_type: str = None, visibility: str = None, page_binding: dict = None,
               filter_config: dict = None, canvas_bg: str = CANVAS_BG):
    pdir = RPT_DIR / "definition" / "pages" / page_id
    page_obj = {
        "$schema": SCHEMA_PAGE,
        "name": page_id,
        "displayName": display_name,
        "displayOption": "FitToPage",
        "height": height,
        "width": width,
        "objects": {
            "background": [{"properties": {"color": solid_color(canvas_bg), "transparency": lit_num(0)}}],
            "outspacePane": [{
                "properties": {
                    "backgroundColor": solid_color(SURFACE),
                    "foregroundColor": solid_color(CHARCOAL),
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

    for sub in (RPT_DIR / "definition" / "pages", RPT_DIR / "definition" / "bookmarks"):
        if sub.exists():
            shutil.rmtree(sub)

    reg_dir = RPT_DIR / "StaticResources" / "RegisteredResources"
    reg_dir.mkdir(parents=True, exist_ok=True)
    for old_theme in reg_dir.glob("theme_bpa_*.json"):
        old_theme.unlink()

    for img_name in (IMG_LOGO_UPC, IMG_HERO_AGRI):
        src = ASSETS_DIR / img_name
        if not src.exists():
            raise FileNotFoundError(f"Falta el activo visual en assets/: {src}")
        shutil.copy2(src, reg_dir / img_name)

    # 1. Tema institucional UPC + Agricultura
    theme = {
        "name": THEME_FILENAME,
        "dataColors": [UPC_RED, AGRO_GREEN, CHARCOAL, AMBER, SLATE_BLUE, "#64748B", "#0F766E", "#7C3AED"],
        "background": SURFACE,
        "foreground": TEXT_MAIN,
        "tableAccent": UPC_RED,
        "good": AGRO_GREEN,
        "neutral": AMBER,
        "bad": CRIMSON,
        "maximum": CRIMSON,
        "center": AMBER,
        "minimum": AGRO_GREEN,
        "textClasses": {
            "callout": {"fontSize": 20, "fontFace": "DIN", "color": CHARCOAL},
            "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": CHARCOAL},
            "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": CHARCOAL},
            "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": TEXT_MUTED},
        },
        "visualStyles": {
            "*": {
                "*": {
                    "background": [{"color": {"solid": {"color": SURFACE}}, "transparency": 0}],
                    "border": [{"show": True, "color": {"solid": {"color": BORDER}}, "radius": 8}],
                    "title": [{"fontFamily": "Segoe UI Semibold", "fontSize": 11, "fontColor": {"solid": {"color": CHARCOAL}}}],
                    "legend": [{"show": True, "position": "Top", "fontFamily": "Segoe UI", "fontSize": 8.5, "labelColor": {"solid": {"color": TEXT_MAIN}}}],
                    "categoryAxis": [{"showAxisTitle": False, "fontFamily": "Segoe UI", "fontSize": 8.5, "labelColor": {"solid": {"color": TEXT_MUTED}}}],
                    "valueAxis": [{"showAxisTitle": False, "fontFamily": "Segoe UI", "fontSize": 8.5, "labelColor": {"solid": {"color": TEXT_MUTED}}, "gridlineShow": True, "gridlineStyle": "dotted", "gridlineColor": {"solid": {"color": GRIDLINE}}}],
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
                    "columnHeaders": [{"fontColor": {"solid": {"color": SURFACE}}, "backColor": {"solid": {"color": CHARCOAL}}, "fontFamily": "Segoe UI Semibold", "fontSize": 8.5}],
                    "values": [{"fontColorPrimary": {"solid": {"color": TEXT_MAIN}}, "backColorPrimary": {"solid": {"color": SURFACE}}, "fontColorSecondary": {"solid": {"color": TEXT_MAIN}}, "backColorSecondary": {"solid": {"color": ROW_ALT}}, "fontFamily": "Segoe UI", "fontSize": 8.5}],
                    "total": [{"fontColor": {"solid": {"color": CHARCOAL}}, "backColor": {"solid": {"color": PANEL_BG}}, "bold": True, "fontSize": 8.5}],
                }
            },
            "pivotTable": {
                "*": {
                    "columnHeaders": [{"fontColor": {"solid": {"color": SURFACE}}, "backColor": {"solid": {"color": CHARCOAL}}, "fontFamily": "Segoe UI Semibold", "fontSize": 8.5}],
                    "rowHeaders": [{"fontColor": {"solid": {"color": CHARCOAL}}, "fontFamily": "Segoe UI Semibold", "fontSize": 8.5}],
                    "values": [{"fontColorPrimary": {"solid": {"color": TEXT_MAIN}}, "backColorPrimary": {"solid": {"color": SURFACE}}, "fontColorSecondary": {"solid": {"color": TEXT_MAIN}}, "backColorSecondary": {"solid": {"color": ROW_ALT}}, "fontFamily": "Segoe UI", "fontSize": 8.5}],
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
                "items": [
                    {"name": THEME_FILENAME, "path": THEME_FILENAME, "type": "CustomTheme"},
                    {"name": IMG_LOGO_UPC, "path": IMG_LOGO_UPC, "type": "Image"},
                    {"name": IMG_HERO_AGRI, "path": IMG_HERO_AGRI, "type": "Image"},
                ],
            },
        ],
        "settings": {
            "useStylableVisualContainerHeader": True,
            "exportDataMode": "AllowSummarized",
            "defaultFilterActionIsDataFilter": True,
            "useEnhancedTooltips": True,
        },
    })

    # =================================================================
    # PÁGINA 00: PORTADA INSTITUCIONAL UPC — GRUPO 1
    # =================================================================
    p0 = []
    p0.append(make_shape("p0_top_red", 0, 0, 1280, 8, 100, UPC_RED))
    p0.append(make_shape("p0_hdr_bg", 0, 8, 1280, 92, 101, SURFACE, border_hex=BORDER))
    p0.append(make_image("p0_logo_upc", 24, 16, 186, 76, 110, IMG_LOGO_UPC, fit="Fit", bg=SURFACE, pad=2))
    p0.append(make_rich_textbox(
        "p0_uni_meta", 224, 18, 720, 74, 112,
        [
            ("UNIVERSIDAD PERUANA DE CIENCIAS APLICADAS  •  FACULTAD DE INGENIERÍA", 10.5, UPC_RED, True, "Segoe UI Semibold", "left"),
            ("Business Predictive Analytics (1ASI0709 / SI709)  •  NRC 9329  •  Ciclo 2026-2", 9.5, CHARCOAL, True, "Segoe UI Semibold", "left"),
            ("Docente: Joan Edison Motta Altamirano  |  Trabajo Final — Grupo 1  |  Lima, Perú", 9, TEXT_MUTED, False, "Segoe UI", "left"),
        ],
        bg=None, border_hex=None, pad=(2, 2, 2, 2),
    ))
    p0.append(make_nav_button(
        "p0_btn_prod", 860, 28, 178, 48, 119,
        "Predictor ML ↗", web_url=PROD_APP_URL,
        fill_hex=AGRO_GREEN, text_color="#FFFFFF", font_size=10,
    ))
    p0.append(make_nav_button(
        "p0_btn_start", 1048, 28, 206, 48, 120,
        "Iniciar Recorrido EDA →", target_page="p01_eda",
        fill_hex=UPC_RED, text_color="#FFFFFF", font_size=10,
    ))

    p0.append(make_shape("p0_title_accent", 24, 116, 6, 134, 115, UPC_RED, radius=3))
    p0.append(make_rich_textbox(
        "p0_hero_title", 38, 116, 678, 134, 114,
        [
            ("TRABAJO FINAL — GRUPO 1  •  ENTORNO BIOPS + MACHINE LEARNING", 8.5, UPC_RED, True, "Segoe UI Semibold", "left"),
            ("Dashboard de Predicción de Producción", 22, CHARCOAL, True, "Georgia", "left"),
            ("Agrícola con Machine Learning", 22, AGRO_GREEN, True, "Georgia", "left"),
            ("Optimización logística agroexportadora, dimensionamiento de almacenamiento y cobertura de contratos a partir de 6 fuentes FAOSTAT (2000–2024).", 9.5, TEXT_MUTED, False, "Segoe UI", "left"),
        ],
        bg=None, border_hex=None, pad=(2, 2, 6, 4),
    ))

    p0.append(make_rich_textbox(
        "p0_team_card", 24, 264, 692, 222, 120,
        [
            ("INTEGRANTES DEL GRUPO 1", 10, UPC_RED, True, "Segoe UI Semibold", "left"),
            ("1.  Aviles Sanchez, Christian Eduardo                     —   U20231A680", 10, CHARCOAL, False, "Segoe UI", "left"),
            ("2.  Curilla Vera, Jaime Eduardo                               —   U202126104", 10, CHARCOAL, False, "Segoe UI", "left"),
            ("3.  García Tina, Carlo Jesús                                     —   U202315055", 10, CHARCOAL, False, "Segoe UI", "left"),
            ("4.  Henostroza Ruiz, Manuel Jose                           —   U202318698", 10, CHARCOAL, False, "Segoe UI", "left"),
            ("5.  Quispe Ayllon, Yamillit Thais                              —   U202313344", 10, CHARCOAL, False, "Segoe UI", "left"),
            ("Notebook de Analítica de Cultivos  •  Power BI (PBIP/TMDL/PBIR)  •  Servicio Productivo ML", 8.2, TEXT_MUTED, False, "Segoe UI", "left"),
        ],
        bg=SURFACE, border_hex=BORDER, radius=10, pad=(12, 10, 16, 14),
    ))

    p0.append(make_image(
        "p0_hero_img", 734, 116, 522, 260, 115, IMG_HERO_AGRI,
        fit="Fill", bg=CHARCOAL, border_hex=BORDER, radius=10, pad=0,
    ))
    p0.append(make_kpi_card("p0_kpi_r2", 734, 388, 168, 98, 125, "R2 Holdout Oficial", "R² HOLD-OUT", AGRO_GREEN, font_size=18, value_color=AGRO_GREEN, compact=True))
    p0.append(make_kpi_card("p0_kpi_prec", 911, 388, 168, 98, 126, "Precision Modelo %", "PRECISIÓN (1-WAPE)", UPC_RED, font_size=18, value_color=UPC_RED, compact=True))
    p0.append(make_kpi_card("p0_kpi_reg", 1088, 388, 168, 98, 127, "Registros Evaluados", "REGISTROS LIMPIOS", CHARCOAL, font_size=18, value_color=CHARCOAL, compact=True))

    p0.append(make_shape("p0_nav_panel", 24, 502, 1232, 198, 110, CHARCOAL, radius=10))
    p0.append(make_textbox(
        "p0_nav_title", 44, 514, 1192, 28, 118,
        "RECORRIDO ANALÍTICO END-TO-END — NOTEBOOK DE ANALÍTICA DE CULTIVOS",
        font_size=10, color="#FFFFFF", bold=True,
    ))

    phase_cards = [
        ("p01_eda", "FASE 1  •  EDA", "Resumen Analítico\nLimpieza y Exploración", UPC_RED),
        ("p02_drivers", "FASE 2  •  FEATURES", "4 Correlaciones (70%)\n12 Drivers Agronómicos", AGRO_GREEN),
        ("p03_model", "FASE 3  •  MODELOS", "Benchmark ML Válidos\nHold-out Real Sin Fuga", SLATE_BLUE),
        ("p04_crops", "FASE 4  •  CULTIVOS", "Pareto Top 12 Cultivos\nReal vs Predicha", AMBER),
        ("p05_country", "FASE 5  •  PAÍSES", "Brasil/USA vs Andinos\nTendencias 2×3", UPC_RED_DARK),
    ]
    for i, (pid, head, desc, col_hex) in enumerate(phase_cards):
        bx = 44 + i * 240
        p0.append(make_shape(f"p0_card_top_{i}", bx, 550, 228, 5, 125, col_hex, radius=2))
        p0.append(make_nav_button(
            f"p0_go_{pid}", bx, 558, 228, 122, 126,
            f"{head}\n\n{desc}", target_page=pid,
            fill_hex=CHARCOAL_MID, text_color="#F8FAFC", border_hex="#3A4454", font_size=9,
        ))

    write_page("p00_portada", "00 | Portada UPC — Grupo 1", p0, canvas_bg=CANVAS_BG)

    # =================================================================
    # PÁGINA 01: FASE 1 — RESUMEN NOTEBOOK v2 & EDA AGRÍCOLA
    # =================================================================
    p1 = make_chrome("p01_eda", "01 | Fase 1: Resumen del Notebook de Analítica de Cultivos & EDA")

    p1.append(make_kpi_card("p1_real", 108, 90, 224, 82, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", UPC_RED, font_size=18))
    p1.append(make_kpi_card("p1_area", 342, 90, 224, 82, 302, "Area Cosechada (ha)", "ÁREA COSECHADA (ha)", AGRO_GREEN, font_size=18))
    p1.append(make_kpi_card("p1_fert", 576, 90, 224, 82, 304, "Fertilizantes Clave Total", "FERTILIZANTES CLAVE (EST.)", CHARCOAL, font_size=18))
    p1.append(make_kpi_card("p1_cagr", 810, 90, 224, 82, 306, "CAGR Historico %", "CAGR HISTÓRICO (2002–2024)", AMBER, font_size=18))
    p1.append(make_kpi_card("p1_reg", 1044, 90, 224, 82, 308, "Registros Evaluados", "REGISTROS POST-CALIDAD", SLATE_BLUE, font_size=18))

    p1.append(make_rich_textbox(
        "p1_nb_summary", 108, 182, 340, 256, 350,
        [
            ("NOTEBOOK DE ANALÍTICA DE CULTIVOS (FASES 1.1–1.3)", 9.2, UPC_RED, True, "Segoe UI Semibold", "left"),
            ("1. Ingesta (6 CSV FAOSTAT 2000–2024):", 8.3, CHARCOAL, True, "Segoe UI Semibold", "left"),
            ("Cultivos (38,835), Fertilizantes (1,259), Pesticidas (1,533), Uso Tierra (150), Clima (150) y Grupos (9,545).", 7.8, TEXT_MUTED, False, "Segoe UI", "left"),
            ("2. Limpieza y Descarte Riguroso:", 8.3, CHARCOAL, True, "Segoe UI Semibold", "left"),
            ("• Año ≥ 2002 (-1,052), 36 cols ≥65% nulos eliminadas, prorrateo de insumos al área, imputación mediana, recorte 25% baja frecuencia.\n• Excluidas del ML: Rendimiento (leakage = Prod/Área) y Temperatura (r = +0.03, señal nula).", 7.7, TEXT_MAIN, False, "Segoe UI", "left"),
            ("Resultado: 10,185 filas | 6 países | 92 cultivos | 10 grupos.", 8.1, AGRO_GREEN, True, "Segoe UI Semibold", "left"),
        ],
        bg=SURFACE, border_hex=BORDER, radius=8, pad=(9, 8, 12, 10),
    ))

    p1.append(make_visual(
        "p1_line_hist", "lineChart", 458, 182, 810, 256, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha ML (t)"),
                meas_proj("Tabla_Medidas", "Produccion Media Movil 3A (t)", "Media Móvil 3A"),
            ]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        objects={
            "dataPoint": [
                {"properties": {"fill": solid_color(CHARCOAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(AGRO_GREEN)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
                {"properties": {"fill": solid_color(UPC_RED)}, "selector": {"metadata": "Tabla_Medidas.Produccion Media Movil 3A (t)"}},
            ],
            "lineStyles": [
                {"properties": {"strokeWidth": lit_num(2.5), "lineStyle": lit_str("solid")}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"strokeWidth": lit_num(2.2), "lineStyle": lit_str("dashed")}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
                {"properties": {"strokeWidth": lit_num(1.5), "lineStyle": lit_str("dotted")}, "selector": {"metadata": "Tabla_Medidas.Produccion Media Movil 3A (t)"}},
            ],
        },
        vco=card_container_style("EDA Temporal: Evolución de Producción Agrícola 2002–2024",
                                 "Crecimiento sostenido en Américas • Sólida = Real • Punteada = Predicha ML • Roja = Media móvil 3A", tooltip_page="tt_resumen"),
    ))

    p1.append(make_visual(
        "p1_bar_pais", "clusteredBarChart", 108, 448, 376, 260, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        objects={
            "dataPoint": [{"properties": {"fill": solid_color(UPC_RED)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}}],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(8.5)}}],
            "legend": [{"properties": {"show": lit_bool(False)}}],
        },
        vco=card_container_style("EDA Geográfico: Volumen por País", "Brasil (50.6%) + EE. UU. (36.2%) = 86.8% del total", tooltip_page="tt_resumen"),
    ))

    p1.append(make_visual(
        "p1_tree_grp", "treemap", 494, 448, 372, 260, z=402,
        query_state={
            "Group": {"projections": [col_proj("Dim_Cultivo", "Grupo", "Grupo")]},
            "Values": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)")]},
        },
        vco=card_container_style("EDA Portafolio: Composición por Grupo", "Insight: 'Others' (49.8%) concentra Sugar cane", tooltip_page="tt_resumen"),
    ))

    p1.append(make_visual(
        "p1_combo_area", "lineClusteredColumnComboChart", 876, 448, 392, 260, z=403,
        query_state={
            "Category": {"projections": [col_proj("Dim_Anio", "Anio", "Año", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Area Cosechada (ha)", "Área Cosechada (ha)")]},
            "Y2": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)")]},
        },
        sort_def={"sort": [{"field": col_proj("Dim_Anio", "Anio")["field"], "direction": "Ascending"}]},
        objects={
            "dataPoint": [
                {"properties": {"defaultColor": solid_color(CHARCOAL)}},
                {"properties": {"fill": solid_color(CHARCOAL)}, "selector": {"metadata": "Tabla_Medidas.Area Cosechada (ha)"}},
                {"properties": {"fill": solid_color(AGRO_GREEN)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
            ],
            "lineStyles": [{
                "properties": {"strokeWidth": lit_num(2.5)},
                "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"},
            }],
        },
        vco=card_container_style("EDA Operativo: Área Cosechada vs Producción", "Crecimiento conjunto de superficie y toneladas (variables activas ML)"),
    ))
    write_page("p01_eda", "01 | Fase 1: Resumen & EDA", p1)

    # =================================================================
    # PÁGINA 02: FASE 2 — CORRELACIÓN & SELECCIÓN DE FEATURES (FASE 1.4 NB)
    # =================================================================
    p2 = make_chrome("p02_drivers", "02 | Fase 2: Correlación, Variables & Drivers Agronómicos")

    p2.append(make_kpi_card("p2_area", 108, 90, 282, 82, 300, "Area Cosechada (ha)", "ÁREA COSECHADA (ha)", CHARCOAL, font_size=19))
    p2.append(make_kpi_card("p2_fert", 400, 90, 282, 82, 302, "Fertilizantes Clave Total", "FERTILIZANTES CLAVE (EST.)", AGRO_GREEN, font_size=19))
    p2.append(make_kpi_card("p2_pest", 692, 90, 282, 82, 304, "Pesticidas Clave Total", "PESTICIDAS CLAVE (EST.)", AMBER, font_size=19))
    p2.append(make_kpi_card("p2_ins", 984, 90, 284, 82, 306, "Intensidad Insumos por ha", "INTENSIDAD INSUMOS / ha", UPC_RED, font_size=19))

    p2.append(make_visual(
        "p2_bar_fi", "clusteredBarChart", 108, 182, 570, 256, z=400,
        query_state={
            "Category": {"projections": [col_proj("Fact_Feature_Importance", "Feature", "Feature", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Importancia Feature %", "Importancia %")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Importancia Feature %")["field"], "direction": "Descending"}]},
        objects={
            "categoryAxis": [{"properties": {"maxMarginFactor": lit_num(38), "fontSize": lit_num(8.2)}}],
            "dataPoint": [{"properties": {"fill": solid_color(UPC_RED)}, "selector": {"metadata": "Tabla_Medidas.Importancia Feature %"}}],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(8.5)}}],
            "legend": [{"properties": {"show": lit_bool(False)}}],
        },
        vco=card_container_style("Importancia de las 12 Variables Seleccionadas (Modelo Ganador)",
                                 "MAP (43.0%), Insecticides (23.7%) y Área Cosechada (23.6%) explican el 90.4%"),
    ))

    p2.append(make_visual(
        "p2_scat_area", "scatterChart", 688, 182, 580, 256, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo")]},
            "X": {"projections": [meas_proj("Tabla_Medidas", "Area Cosechada (ha)")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)")]},
            "Series": {"projections": [col_proj("Dim_Pais", "Pais")]},
        },
        vco=card_container_style("Relación Bivariada: Área Cosechada (ha) vs Producción Real (t)",
                                 "Relación no lineal con fuerte efecto escala por país y cultivo"),
    ))

    p2.append(make_rich_textbox(
        "p2_corr_note", 108, 448, 420, 260, 402,
        [
            ("SELECCIÓN DE VARIABLES — NOTEBOOK DE ANALÍTICA DE CULTIVOS", 9, UPC_RED, True, "Segoe UI Semibold", "left"),
            ("Selección Automática por Correlación (Umbral = 70%):", 8.5, CHARCOAL, True, "Segoe UI Semibold", "left"),
            ("• El pipeline compara 4 matrices: Pearson, Spearman, Kendall y Pearson-log tras codificar Agrupacion (One-Hot).\n• Selecciona el método con más variables sobre el umbral del 70% respecto al target 'Produccion (t)'.\n• Resultado: 12 predictores clave (Área Cosechada + 8 fertilizantes + 3 pesticidas).", 8, TEXT_MAIN, False, "Segoe UI", "left"),
            ("Insight Agronómico & Riesgo Analítico:", 8.5, AGRO_GREEN, True, "Segoe UI Semibold", "left"),
            ("• 'Area Cosechada (ha)' se conoce al cierre de campaña (uso explicativo y simulación What-If, no pronóstico ex-ante sin proyectar área).\n• El fósforo (MAP/DAP) e insecticidas capturan la tecnificación intensiva de Brasil y EE. UU.", 8, TEXT_MUTED, False, "Segoe UI", "left"),
        ],
        bg=SURFACE, border_hex=BORDER, radius=8, pad=(10, 10, 12, 12),
    ))

    p2.append(make_visual(
        "p2_bar_ins", "clusteredBarChart", 538, 448, 730, 260, z=403,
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
                {"properties": {"fill": solid_color(AGRO_GREEN)}, "selector": {"metadata": "Tabla_Medidas.Fertilizantes Clave Total"}},
                {"properties": {"fill": solid_color(AMBER)}, "selector": {"metadata": "Tabla_Medidas.Pesticidas Clave Total"}},
            ],
        },
        vco=card_container_style("Insumos Estandarizados al Área Cosechada por País",
                                 "Comparativa de fertilizantes (MAP, DAP, Urea, SOP, AN, MOP) vs pesticidas clave"),
    ))
    write_page("p02_drivers", "02 | Fase 2: Correlación & Features", p2)

    # =================================================================
    # PÁGINA 03: FASE 3 — MODELIZACIÓN, EVALUACIÓN & GOBIERNO ML
    # =================================================================
    p3 = make_chrome("p03_model", "03 | Fase 3: Modelización ML & Benchmark (17 Candidatos)")

    p3.append(make_kpi_card("p3_r2", 108, 90, 224, 82, 300, "R2 Holdout Oficial", "R² HOLD-OUT (20% OFICIAL)", AGRO_GREEN, font_size=19, value_color=AGRO_GREEN))
    p3.append(make_kpi_card("p3_rmse", 342, 90, 224, 82, 302, "RMSE Holdout Oficial (t)", "RMSE HOLD-OUT (t)", CHARCOAL, font_size=18))
    p3.append(make_kpi_card("p3_wape", 576, 90, 224, 82, 304, "WAPE Solo Validacion %", "WAPE SUBSET VALIDACIÓN", AMBER, font_size=19))
    p3.append(make_kpi_card("p3_cands", 810, 90, 224, 82, 306, "Candidatos en Rango Valido", "MODELOS EN [0.78–0.95]", UPC_RED, font_size=19, value_color=UPC_RED))

    p3.append(make_nav_button(
        "p3_btn_val", 1044, 90, 108, 36, 310, "Solo Validación",
        bookmark_name="bm_solo_validacion", fill_hex=UPC_RED, text_color="#FFFFFF", font_size=8,
    ))
    p3.append(make_nav_button(
        "p3_btn_all", 1158, 90, 110, 36, 311, "Vista Completa",
        bookmark_name="bm_vista_completa", fill_hex=SURFACE, text_color=CHARCOAL, border_hex=BORDER, font_size=8,
    ))
    p3.append(make_textbox(
        "p3_info_val", 1044, 128, 224, 44, 312,
        "Hold-out 20% real sin fuga in-sample:\nR² 90.7% • WAPE 29.3% • MAE 1.2M t",
        font_size=7.4, color=TEXT_MUTED, bold=False,
    ))

    r2_valid_filter = {
        "filters": [{
            "name": filter_id("p3_bar_cands_valid_only"),
            "field": col_proj("Fact_Candidatos_Modelo", "R2_En_Rango_078_095")["field"],
            "type": "Categorical",
            "filter": {
                "Version": 2,
                "From": [{"Name": "f", "Entity": "Fact_Candidatos_Modelo", "Type": 0}],
                "Where": [{
                    "Condition": {
                        "In": {
                            "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": "R2_En_Rango_078_095"}}],
                            "Values": [[{"Literal": {"Value": "true"}}]],
                        }
                    }
                }],
            },
        }]
    }
    p3.append(make_visual(
        "p3_bar_cands", "clusteredBarChart", 108, 182, 576, 256, z=400,
        query_state={
            "Category": {"projections": [col_proj("Fact_Candidatos_Modelo", "Modelo_Corto", "Modelo Candidato", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "R2 Candidato", "R² Hold-out")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "R2 Candidato")["field"], "direction": "Descending"}]},
        filter_config=r2_valid_filter,
        objects={
            "categoryAxis": [{"properties": {"maxMarginFactor": lit_num(42), "fontSize": lit_num(9)}}],
            "dataPoint": [{"properties": {"fill": solid_color(UPC_RED)}, "selector": {"metadata": "Tabla_Medidas.R2 Candidato"}}],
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
                        "lineColor": solid_color(AGRO_GREEN),
                        "style": lit_str("dashed"),
                        "width": lit_num(1.5),
                        "dataLabelShow": lit_bool(True),
                        "dataLabelText": lit_str("Name"),
                        "dataLabelColor": solid_color(AGRO_GREEN),
                    },
                    "selector": {"id": "max_095"},
                },
            ],
        },
        vco=card_container_style("Benchmark: Solo Modelos Válidos (Banda R² [0.78–0.95])",
                                 "5 de 17 candidatos válidos • 11 lineales/polinomiales y DT Tuned (<0.78) descartados"),
    ))

    p3.append(make_visual(
        "p3_scatter", "scatterChart", 694, 182, 574, 256, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo")]},
            "X": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)")]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)")]},
            "Size": {"projections": [meas_proj("Tabla_Medidas", "Error Absoluto (t)")]},
            "Series": {"projections": [col_proj("Dim_Cultivo", "Grupo")]},
        },
        vco=card_container_style("Ajuste Real vs Predicha por Cultivo", "Tamaño = Error Absoluto • Color = Grupo"),
    ))

    p3.append(make_visual(
        "p3_mtx_wape", "pivotTable", 108, 448, 576, 260, z=402,
        query_state={
            "Rows": {"projections": [col_proj("Dim_Cultivo", "Grupo", "Grupo")]},
            "Columns": {"projections": [col_proj("Dim_Pais", "Pais", "País")]},
            "Values": {"projections": [meas_proj("Tabla_Medidas", "WAPE %", "WAPE %")]},
        },
        objects={"values": wape_fillrule_values("Tabla_Medidas.WAPE %")},
        vco=card_container_style("Mapa de Calor de Error WAPE % — Grupo × País", "Verde ≤5% • Ámbar 15% • Rojo ≥35% (brecha países andinos)"),
    ))

    p3.append(make_visual(
        "p3_tbl_metrics", "tableEx", 694, 448, 574, 260, z=403,
        query_state={
            "Values": {"projections": [
                col_proj("Fact_Metricas_Modelo", "Modelo", "Modelo Ganador"),
                col_proj("Fact_Metricas_Modelo", "N_Registros", "N Val."),
                col_proj("Fact_Metricas_Modelo", "R2", "R²"),
                col_proj("Fact_Metricas_Modelo", "RMSE", "RMSE (t)"),
                col_proj("Fact_Metricas_Modelo", "MAE", "MAE (t)"),
                col_proj("Fact_Metricas_Modelo", "WAPE_Pct", "WAPE %"),
            ]},
        },
        objects={"total": [{"properties": {"totals": lit_bool(False)}}]},
        vco=card_container_style("Auditoría de Métricas Oficiales (Hold-out Real — 20% Sin Fuga)",
                                 "Split 80/20 (random_state=42) • Evaluado antes del refit productivo al 100%"),
    ))
    write_page("p03_model", "03 | Fase 3: Modelización ML", p3)

    # =================================================================
    # PÁGINA 04: FASE 4 — INSIGHTS PORTAFOLIO DE CULTIVOS
    # =================================================================
    p4 = make_chrome("p04_crops", "04 | Fase 4: Insights de Negocio — Portafolio de 92 Cultivos")

    p4.append(make_kpi_card("p4_real", 108, 90, 282, 82, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", CHARCOAL, font_size=19))
    p4.append(make_kpi_card("p4_prec", 400, 90, 282, 82, 302, "Precision Modelo %", "PRECISIÓN GLOBAL (1-WAPE)", AGRO_GREEN, font_size=19, value_color=AGRO_GREEN))
    p4.append(make_kpi_card("p4_wape", 692, 90, 282, 82, 304, "WAPE %", "WAPE PORTAFOLIO %", AMBER, font_size=19))
    p4.append(make_kpi_card("p4_cov", 984, 90, 284, 82, 306, "Cobertura +-20%", "COBERTURA REGISTROS ±20%", UPC_RED, font_size=19, value_color=UPC_RED))

    top12_crops_filter = {
        "filters": [{
            "name": filter_id("p4_pareto_top12"),
            "field": col_proj("Dim_Cultivo", "Cultivo")["field"],
            "type": "TopN",
            "filter": {
                "Version": 2,
                "From": [
                    {"Name": "subquery", "Expression": {"Subquery": {"Query": {
                        "Version": 2,
                        "From": [
                            {"Name": "c", "Entity": "Dim_Cultivo", "Type": 0},
                            {"Name": "m", "Entity": "Tabla_Medidas", "Type": 0},
                        ],
                        "Select": [{"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": "Cultivo"}, "Name": "field"}],
                        "OrderBy": [{"Direction": 2, "Expression": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": "Produccion Real (t)"}}}],
                        "Top": 12,
                    }}}, "Type": 2},
                    {"Name": "c", "Entity": "Dim_Cultivo", "Type": 0},
                ],
                "Where": [{
                    "Condition": {
                        "In": {
                            "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": "Cultivo"}}],
                            "Table": {"SourceRef": {"Source": "subquery"}},
                        }
                    }
                }],
            },
        }]
    }
    p4.append(make_visual(
        "p4_pareto", "lineClusteredColumnComboChart", 108, 182, 686, 526, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo", "Cultivo", active=True)]},
            "Y": {"projections": [meas_proj("Tabla_Medidas", "Produccion Real (t)", "Producción Real (t)")]},
            "Y2": {"projections": [meas_proj("Tabla_Medidas", "Produccion Acumulada Pareto %", "% Acumulado")]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        filter_config=top12_crops_filter,
        objects={
            "valueAxis": [{
                "properties": {
                    "secShow": lit_bool(True),
                    "secStart": lit_num(0),
                    "secEnd": lit_num(1.05),
                }
            }],
            "dataPoint": [
                {"properties": {"defaultColor": solid_color(CHARCOAL)}},
                {"properties": {"fill": solid_color(CHARCOAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(UPC_RED)}, "selector": {"metadata": "Tabla_Medidas.Produccion Acumulada Pareto %"}},
            ],
            "lineStyles": [{
                "properties": {
                    "strokeWidth": lit_num(2.5),
                    "showMarker": lit_bool(True),
                    "markerSize": lit_num(5),
                },
                "selector": {"metadata": "Tabla_Medidas.Produccion Acumulada Pareto %"},
            }],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(8.5)}}],
        },
        vco=card_container_style("Concentración Pareto — Top 12 Cultivos (Real vs % Acumulado)",
                                 "Columnas = Producción Real (t) • Línea roja = % Acumulado (eje derecho 0%–100%)"),
    ))

    p4.append(make_visual(
        "p4_bar_cult", "clusteredBarChart", 804, 182, 464, 526, z=401,
        query_state={
            "Category": {"projections": [col_proj("Dim_Cultivo", "Cultivo", "Cultivo", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        filter_config=top12_crops_filter,
        objects={
            "categoryAxis": [{"properties": {"maxMarginFactor": lit_num(34), "fontSize": lit_num(9)}}],
            "dataPoint": [
                {"properties": {"fill": solid_color(CHARCOAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(AGRO_GREEN)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(8.5)}}],
        },
        vco=card_container_style("Top 12 Cultivos: Real vs Predicha (t)", "Clic derecho en un cultivo → Obtener detalles (Drill-through)", tooltip_page="tt_resumen"),
    ))
    write_page("p04_crops", "04 | Fase 4: Cultivos", p4)

    # =================================================================
    # PÁGINA 05: FASE 5 — ANÁLISIS REGIONAL Y PAÍSES
    # =================================================================
    p5 = make_chrome("p05_country", "05 | Fase 5: Análisis Geográfico — Brasil/EE. UU. vs. Región Andina")

    p5.append(make_kpi_card("p5_real", 108, 90, 282, 82, 300, "Produccion Real (t)", "PRODUCCIÓN REGIONAL (t)", CHARCOAL, font_size=19))
    p5.append(make_kpi_card("p5_prec", 400, 90, 282, 82, 302, "Precision Modelo %", "PRECISIÓN REGIONAL", AGRO_GREEN, font_size=19, value_color=AGRO_GREEN))
    p5.append(make_kpi_card("p5_rend", 692, 90, 282, 82, 304, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO MEDIO (t/ha)", SLATE_BLUE, font_size=19))
    p5.append(make_kpi_card("p5_cagr", 984, 90, 284, 82, 306, "CAGR Historico %", "CAGR HISTÓRICO", UPC_RED, font_size=19))

    p5.append(make_visual(
        "p5_bar_ctry", "clusteredBarChart", 108, 182, 466, 526, z=400,
        query_state={
            "Category": {"projections": [col_proj("Dim_Pais", "Pais", "País", active=True)]},
            "Y": {"projections": [
                meas_proj("Tabla_Medidas", "Produccion Real (t)", "Real (t)"),
                meas_proj("Tabla_Medidas", "Produccion Predicha (t)", "Predicha (t)"),
            ]},
        },
        sort_def={"sort": [{"field": meas_proj("Tabla_Medidas", "Produccion Real (t)")["field"], "direction": "Descending"}]},
        objects={
            "categoryAxis": [{"properties": {"maxMarginFactor": lit_num(36), "fontSize": lit_num(9.5)}}],
            "dataPoint": [
                {"properties": {"fill": solid_color(CHARCOAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(AGRO_GREEN)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
            "labels": [{"properties": {"show": lit_bool(True), "color": solid_color(TEXT_MAIN), "fontSize": lit_num(9)}}],
        },
        vco=card_container_style("Ranking Regional: Real vs Predicha", "Brasil (WAPE 7.1%) y EE. UU. (14.2%) vs Perú (62.8%)", tooltip_page="tt_resumen"),
    ))

    p5.append(make_visual(
        "p5_sm_ctry", "lineChart", 584, 182, 684, 526, z=401,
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
            "legend": [{"properties": {"show": lit_bool(True), "position": lit_str("Top")}}],
            "smallMultiplesLayout": [{"properties": {"rowCount": lit_int(2), "columnCount": lit_int(3), "gridPadding": lit_num(6)}}],
            "valueAxis": [{"properties": {"sharedAxis": lit_bool(False), "scaleToFit": lit_bool(True)}}],
            "dataPoint": [
                {"properties": {"fill": solid_color(CHARCOAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(UPC_RED)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
            "lineStyles": [
                {"properties": {"strokeWidth": lit_num(2.2), "lineStyle": lit_str("solid")}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"strokeWidth": lit_num(2.2), "lineStyle": lit_str("dashed")}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
        },
        vco=card_container_style("Tendencia por Mercado (Eje Y Independiente 2×3)", "Carbón = Real • Rojo punteado = Predicha • Escala propia por país para evaluar Perú y Ecuador"),
    ))
    write_page("p05_country", "05 | Fase 5: Países & Región", p5)

    # =================================================================
    # TOOLTIP PERSONALIZADO: TT_Resumen_Entidad (320 x 210)
    # =================================================================
    tt = [
        make_kpi_card("tt_real", 8, 8, 98, 64, 100, "Produccion Real (t)", "Real (t)", CHARCOAL, font_size=10, label_size=8, compact=True),
        make_kpi_card("tt_pred", 111, 8, 98, 64, 102, "Produccion Predicha (t)", "Predicha (t)", AGRO_GREEN, font_size=10, label_size=8, compact=True),
        make_kpi_card("tt_wape", 214, 8, 98, 64, 104, "WAPE %", "WAPE %", UPC_RED, font_size=11, label_size=8, compact=True),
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
                    {"properties": {"fill": solid_color(CHARCOAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                    {"properties": {"fill": solid_color(AGRO_GREEN)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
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

    # =================================================================
    # DRILL-THROUGH: Detalle Cultivo-País
    # =================================================================
    flt_cult = filter_id("dt_cultivo")
    flt_pais = filter_id("dt_pais")
    dt = make_chrome("dt_detalle", "Detalle Drill-Through — Cultivo / País", include_global_slicers=False)
    dt.append(make_visual(
        "dt_back", "actionButton", 1146, 20, 120, 40, z=250,
        objects={
            "icon": [{"properties": {"shapeType": lit_str("back")}, "selector": {"id": "default"}}],
            "text": [{"properties": {"show": lit_bool(True), "text": lit_str("Volver"), "fontColor": solid_color("#FFFFFF"), "fontSize": lit_num(10), "bold": lit_bool(True)}, "selector": {"id": "default"}}],
            "fill": [{"properties": {"show": lit_bool(True), "fillColor": solid_color(UPC_RED), "transparency": lit_num(0)}, "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}],
        },
        vco={
            "background": [{"properties": {"show": lit_bool(False)}}],
            "border": [{"properties": {"show": lit_bool(False)}}],
            "visualHeader": [{"properties": {"show": lit_bool(False)}}],
            "visualLink": [{"properties": {"show": lit_bool(True), "type": lit_str("Back")}}],
        },
    ))
    dt.append(make_kpi_card("dt_real", 108, 90, 282, 82, 300, "Produccion Real (t)", "PRODUCCIÓN REAL (t)", CHARCOAL, font_size=19))
    dt.append(make_kpi_card("dt_pred", 400, 90, 282, 82, 302, "Produccion Predicha (t)", "PRODUCCIÓN PREDICHA (t)", AGRO_GREEN, font_size=19))
    dt.append(make_kpi_card("dt_wape", 692, 90, 282, 82, 304, "WAPE %", "WAPE %", UPC_RED, font_size=19))
    dt.append(make_kpi_card("dt_rend", 984, 90, 284, 82, 306, "Rendimiento Efectivo (t/ha)", "RENDIMIENTO (t/ha)", SLATE_BLUE, font_size=19))
    dt.append(make_visual(
        "dt_line", "lineChart", 108, 182, 1160, 250, z=400,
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
                {"properties": {"fill": solid_color(CHARCOAL)}, "selector": {"metadata": "Tabla_Medidas.Produccion Real (t)"}},
                {"properties": {"fill": solid_color(AGRO_GREEN)}, "selector": {"metadata": "Tabla_Medidas.Produccion Predicha (t)"}},
            ],
        },
        vco=card_container_style("Serie Histórica Anual (Real vs Predicha)"),
    ))
    dt.append(make_visual(
        "dt_tbl", "tableEx", 108, 442, 1160, 266, z=401,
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
                {"name": flt_cult, "field": col_proj("Dim_Cultivo", "Cultivo")["field"], "type": "Categorical", "howCreated": "Drillthrough"},
                {"name": flt_pais, "field": col_proj("Dim_Pais", "Pais")["field"], "type": "Categorical", "howCreated": "Drillthrough"},
            ]
        },
        page_binding={
            "name": det_uuid("pb::dt_detalle"),
            "type": "Drillthrough",
            "parameters": [
                {"name": f"Param_{flt_cult}", "boundFilter": flt_cult, "fieldExpr": col_proj("Dim_Cultivo", "Cultivo")["field"]},
                {"name": f"Param_{flt_pais}", "boundFilter": flt_pais, "fieldExpr": col_proj("Dim_Pais", "Pais")["field"]},
            ],
        },
    )

    # 3. pages.json (activa en la Portada Institucional UPC)
    write_json(RPT_DIR / "definition" / "pages" / "pages.json", {
        "$schema": SCHEMA_PAGES,
        "pageOrder": [
            "p00_portada", "p01_eda", "p02_drivers", "p03_model",
            "p04_crops", "p05_country", "tt_resumen", "dt_detalle",
        ],
        "activePageName": "p00_portada",
    })

    # 4. Bookmarks ejecutivos
    bm_dir = RPT_DIR / "definition" / "bookmarks"
    bm_items = [
        "bm_vista_eda",
        "bm_calidad_modelo",
        "bm_solo_validacion",
        "bm_vista_completa",
    ]
    write_json(bm_dir / "bookmarks.json", {
        "$schema": SCHEMA_BOOKMARKS,
        "items": [{"name": b} for b in bm_items],
    })

    for bname, bdisp, sec, opts, sec_state in [
        ("bm_vista_eda", "Vista EDA (Reset)", "p01_eda",
         {"suppressData": False, "suppressDisplay": True, "suppressActiveSection": False},
         {"visualContainers": {}}),
        ("bm_calidad_modelo", "Gobierno ML", "p03_model",
         {"suppressData": True, "suppressDisplay": True, "suppressActiveSection": False},
         {"visualContainers": {}}),
        ("bm_solo_validacion", "Solo Validación (Hold-out)", "p03_model",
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
        ("bm_vista_completa", "Vista Completa (Todos)", "p03_model",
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

    print(f"Capa visual PBIR UPC — Grupo 1 actualizada correctamente en: {RPT_DIR}")


if __name__ == "__main__":
    build_report()
