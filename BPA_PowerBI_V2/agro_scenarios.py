"""Inferencia local y registro de escenarios confirmados por el usuario."""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

import numpy as np
import pandas as pd

import config
from predict import load_bundle, predict_feature_rows, prepare_features, uses_log_target

AREA = "Area Cosechada (ha)"
LABELS = {
    AREA: "Área cosechada", "Diammonium phosphate (DAP)": "Fosfato diamónico",
    "Urea": "Urea", "Ammonium sulphate": "Sulfato de amonio",
    "Monoammonium phosphate (MAP)": "Fosfato monoamónico",
    "Ammonium nitrate (AN)": "Nitrato de amonio",
    "Potassium chloride (muriate of potash) (MOP)": "Cloruro de potasio",
    "Herbicides": "Herbicidas", "Insecticides": "Insecticidas",
    "Potassium sulphate (sulphate of potash) (SOP)": "Sulfato de potasio",
    "Fungicides and Bactericides": "Fungicidas y bactericidas",
    "Superphosphates above 35%": "Superfosfatos de más del 35 %",
}
EXPORTS = config.BASE_DIR / "data" / "exports"


def historical():
    clean = pd.read_csv(config.clean_dataset_path())
    reg = pd.read_csv(config.regression_dataset_path())
    columns = list(reg.drop(columns=config.TARGET_COL))
    if set(columns) != set(LABELS) or not np.allclose(clean[columns], reg[columns]):
        raise ValueError("Cambió la escala o el esquema de las variables físicas.")
    if clean.duplicated(["Pais", "Year", "Cultivo"]).any():
        raise ValueError("El histórico contiene registros ambiguos.")
    return clean, uses_log_target(clean, reg, config.TARGET_COL)


def model():
    bundle = load_bundle()
    if list(bundle["model"].feature_names_in_) != list(bundle["feature_columns"]) or set(bundle["feature_columns"]) != set(LABELS):
        raise ValueError("El esquema del modelo difiere del contrato.")
    return bundle, hashlib.sha256(config.MODEL_PATH.read_bytes()).hexdigest()


def estimate(bundle, values, bounds, is_log):
    frame = prepare_features(pd.DataFrame([values]), bundle["feature_columns"])
    row = frame.iloc[0]
    if row.lt(0).any() or (row[AREA] == 0 and row.drop(AREA).gt(0).any()):
        raise ValueError("Revisa las cantidades. Con área cero, los insumos asignados deben ser cero.")
    flags = [f"Fuera del rango histórico: {LABELS[k]}" for k in row.index
             if not bounds.loc["min", k] <= row[k] <= bounds.loc["max", k]]
    prediction = float(predict_feature_rows(bundle, frame, is_log)[0])
    if not np.isfinite(prediction) or prediction < 0:
        raise ValueError("El estimador devolvió una producción inválida.")
    return prediction, flags


def scenario(context, values, prediction, warnings, version, name, origin, baseline=None, observed=None):
    uid = str(uuid4())
    base = baseline["predicted_production_t"] if baseline else prediction
    delta = prediction - base
    return dict(scenario_id=uid, comparison_id=baseline["comparison_id"] if baseline else uid,
                baseline_scenario_id=baseline["scenario_id"] if baseline else None,
                created_at=datetime.now(timezone.utc).isoformat(), scenario_name=name,
                scenario_type=name if baseline else "Base", **context, predicted_production_t=prediction,
                baseline_predicted_t=base, observed_production_t=observed, delta_t=delta,
                delta_pct=100 * delta / base if base else None, model_version=version,
                input_origin=origin, warning_flags=" | ".join(warnings), **values)


def history(directory=EXPORTS):
    path = Path(directory) / "scenarios.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def save(rows, directory=EXPORTS):
    directory.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(directory / "history.sqlite") as db:
        db.execute("CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, record TEXT NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM scenarios LIMIT 1").fetchone():
            previous = history(directory).astype(object)
            previous = previous.where(previous.notna(), None)
            db.executemany("INSERT INTO scenarios VALUES (?,?)", [
                (r["scenario_id"], json.dumps(r, allow_nan=False)) for r in previous.to_dict("records")
            ])
        db.executemany("INSERT OR IGNORE INTO scenarios VALUES (?,?)",
                       [(r["scenario_id"], json.dumps(r, allow_nan=False)) for r in rows])
        records = [json.loads(r[0]) for r in db.execute("SELECT record FROM scenarios ORDER BY rowid")]
        with NamedTemporaryFile(dir=directory, delete=False, suffix=".tmp") as file:
            temp = Path(file.name)
        try:
            pd.DataFrame(records).to_csv(temp, index=False, encoding="utf-8")
            temp.replace(directory / "scenarios.csv")
        finally:
            temp.unlink(missing_ok=True)
