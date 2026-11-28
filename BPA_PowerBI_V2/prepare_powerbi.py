"""Configura la raíz del PBIP y exporta evidencia reproducible para Power BI."""

import argparse
import csv
import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

import config


DEFINITION = config.BASE_DIR / "powerbi" / "BPA_AgriDecision.SemanticModel" / "definition"
TRANSFORMS = {"linear": "Original", "log": "Log", "sqrt": "Raíz", "yeo-johnson": "Yeo-Johnson"}
TREES = {
    "DecisionTreeRegressor": ("Árbol de Decisión", "max_depth=10; random_state=42"),
    "RandomForestRegressor": ("Random Forest", "n_estimators=150; max_depth=10; random_state=42"),
    "XGBoostRegressor": ("XGBoost", "n_estimators=150; max_depth=6; learning_rate=0.1; random_state=42"),
}
MODEL_ROW = re.compile(
    r"^\s*(\d+)\s+(.+?)\s+(-?\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+"
    r"(Invalido|Válido \[0\.78, 0\.95\])\s*$", re.MULTILINE
)


def comparison_metadata(name: str) -> dict:
    transformed = re.search(r"transformation=([a-z-]+)", name)
    target = TRANSFORMS[transformed[1]] if transformed else "Original"
    version = "Optimizado" if "(Tuned)" in name else "Base"
    if name.startswith("StandardLinearModel"):
        family = variant = "Lineal"
        params = "OLS; StandardScaler"
    elif name.startswith("AdvancedRegressionModel"):
        degree = re.search(r"degree=(\d+)", name)[1]
        family, variant = "Polinómica", f"Polinómica G{degree}"
        params = f"OLS; grado={degree}; StandardScaler"
    else:
        family, params = TREES[name.split(" ", 1)[0]]
        variant = family
        if version == "Optimizado":
            params = "RandomizedSearchCV: 10 configuraciones, 5 folds; mejores parámetros no publicados"
    return {
        "Etiqueta": f"{variant} | {target} | {version}", "Familia": family, "Variante": variant,
        "Target": target, "Version": version, "Parametros": params,
    }


def comparison_rows(path: Path) -> list[dict]:
    raw = path.read_bytes()
    cells = json.loads(raw)["cells"]
    saved = [
        (index, "".join(output["text"]))
        for index, cell in enumerate(cells)
        for output in cell.get("outputs", [])
        if output.get("output_type") == "stream"
        and ">>> Modelo Ganador Seleccionado:" in "".join(output.get("text", ""))
        and "RMSE" in "".join(output.get("text", "")).upper()
        and "Válido [0.78, 0.95]" in "".join(output.get("text", ""))
    ]
    if len(saved) != 1:
        raise ValueError("Se requiere la salida íntegra de selección del notebook V2 con métricas y ganador.")
    index, stdout = saved[0]
    metrics = MODEL_ROW.findall(stdout)
    indexed = re.findall(r"^\s*(\d+)\s+(?:StandardLinearModel|AdvancedRegressionModel|\w+Regressor)", stdout, re.M)
    if not metrics or [int(row[0]) for row in metrics] != list(range(len(indexed))):
        raise ValueError("La tabla de selección está incompleta.")
    winner_name = re.search(r">>> Modelo Ganador Seleccionado: (\w+)", stdout)[1]
    source = f"{path.name}; SHA256={hashlib.sha256(raw).hexdigest()}; celda {index + 1}; validación interna"
    rows = []
    for _, name, r2, rmse, status in metrics:
        rows.append({
            "Modelo": name, **comparison_metadata(name), "R2": r2, "RMSE": rmse,
            "Finalista": "true" if status.startswith("Válido") else "false",
            "Seleccionado": "false", "Estado": "Con resultado", "Fuente": source,
        })
    eligible = [row for row in rows if row["Finalista"] == "true"]
    winner = max(eligible, key=lambda row: Decimal(row["R2"]))
    if not winner["Modelo"].startswith(winner_name) or winner["Version"] != "Base":
        raise ValueError("El ganador publicado difiere de la regla de selección esperada. Revisa la nueva ejecución.")
    winner["Seleccionado"] = "true"
    for name, error in re.findall(r"Error evaluando (.+?): (.+)", stdout):
        rows.append({
            "Modelo": name, **comparison_metadata(name), "R2": "", "RMSE": "",
            "Finalista": "false", "Seleccionado": "false", "Estado": f"Fallo: {error}", "Fuente": source,
        })
    return [{
        "Experimento": f"E{i:02}", **row,
        "Serie": row["Familia"] + (" | elegido" if row["Seleccionado"] == "true" else ""),
    } for i, row in enumerate(rows, 1)]


def write_comparison(path: Path) -> None:
    rows = comparison_rows(path)
    fields = (
        "Experimento", "Modelo", "Etiqueta", "Familia", "Variante", "Target", "Version",
        "R2", "RMSE", "Finalista", "Seleccionado", "Serie", "Estado", "Parametros", "Fuente",
    )
    destination = config.OUTPUTS_DIR / "comparison_experiments.csv"
    with NamedTemporaryFile(mode="w", newline="", encoding="utf-8", dir=destination.parent, delete=False) as stream:
        temporary = Path(stream.name)
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(destination)
    print(f"{destination.name}: {len(rows)} intentos extraídos.")


def write_scenarios() -> None:
    import numpy as np
    import pandas as pd

    from predict import load_bundle, predict_feature_rows, uses_log_target

    bundle = load_bundle()
    clean = pd.read_csv(config.clean_dataset_path())
    regression = pd.read_csv(config.regression_dataset_path())
    log_target = uses_log_target(clean, regression, bundle["target_col"])
    columns = bundle["feature_columns"]
    year = int(clean["Year"].max())
    selected = clean["Year"].eq(year)
    keys = clean.loc[selected, ["Pais", "Cultivo", "Year"]].rename(columns={"Year": "Anio"})
    if keys.empty or keys.duplicated().any():
        raise ValueError("Los escenarios requieren claves únicas país–cultivo–año.")
    # Solo se varían magnitudes físicas que el modelo recibe. Indicadores y categorías quedan fijos.
    area = "Area Cosechada (ha)"
    supplies = {
        "Diammonium phosphate (DAP)", "Urea", "Ammonium sulphate", "Monoammonium phosphate (MAP)",
        "Ammonium nitrate (AN)", "Potassium chloride (muriate of potash) (MOP)", "Herbicides",
        "Insecticides", "Potassium sulphate (sulphate of potash) (SOP)", "Fungicides and Bactericides",
        "Superphosphates above 35%",
    }
    physical = [column for column in columns if column in supplies]
    if area not in columns or not physical:
        raise ValueError("El modelo guardado requiere una revisión del contrato de escenarios.")
    physical_columns = [area, *physical]
    reference = regression.loc[:, physical_columns]
    if not np.allclose(reference, clean.loc[:, physical_columns]):
        raise ValueError("Las entradas físicas deben coincidir fila a fila y en la misma escala.")
    base = regression.loc[selected, columns]
    scenarios = [("Base", 0), ("Restricción", -10), ("Alternativa +5 %", 5), ("Alternativa +10 %", 10)]
    sha = hashlib.sha256(config.MODEL_PATH.read_bytes()).hexdigest()
    records = []
    for order, (name, delta) in enumerate(scenarios):
        inputs = base.copy()
        shifted = base.loc[:, reference.columns].mul(1 + delta / 100)
        inputs.loc[:, reference.columns] = shifted.clip(reference.min(), reference.max(), axis="columns")
        estimates = predict_feature_rows(bundle, inputs, log_target)
        if not np.isfinite(estimates).all():
            raise ValueError(f"El modelo devolvió estimaciones no finitas para {name}.")
        records.append(keys.assign(
            Escenario=name, Escenario_Orden=order, Cambio_Area_pct=delta, Cambio_Insumos_pct=delta,
            Produccion_Estimada_t=estimates, Fecha_Modelo=bundle["trained_at"], Modelo=bundle["model_name"],
            Origen=f"Modelo persistido SHA256={sha}; supuestos sobre campaña histórica {year}",
        ))
    destination = config.OUTPUTS_DIR / "powerbi_scenarios.csv"
    with NamedTemporaryFile(suffix=".csv", dir=destination.parent, delete=False) as stream:
        temporary = Path(stream.name)
    pd.concat(records, ignore_index=True).to_csv(temporary, index=False, encoding="utf-8")
    temporary.replace(destination)
    print(f"{destination.name}: {len(keys) * len(scenarios)} inferencias de {year}.")


def configure_root() -> None:
    path = DEFINITION / "expressions.tmdl"
    original = path.read_text(encoding="utf-8-sig")
    root = str(config.BASE_DIR).replace('"', '""')
    updated, count = re.subn(
        r'^(expression pRutaProyecto = )"(?:[^"]|"")*"( meta\b)',
        lambda match: f'{match[1]}"{root}"{match[2]}',
        original,
        count=1,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError("No se encontró el parámetro pRutaProyecto.")
    if original != updated:
        path.write_text(updated, encoding="utf-8")
    print(f"pRutaProyecto = {config.BASE_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notebook", type=Path, help="Notebook V2 con salida guardada de validación.")
    parser.add_argument("--scenarios", action="store_true", help="Genera escenarios con el modelo persistido.")
    options = parser.parse_args()
    if options.notebook:
        write_comparison(options.notebook)
    if options.scenarios:
        write_scenarios()
    configure_root()


if __name__ == "__main__":
    main()
