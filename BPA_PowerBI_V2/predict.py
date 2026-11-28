"""Genera predicciones con models/model.joblib, sin volver a entrenar.

Uso:
    python predict.py             # procesa el histórico, preservando la validación publicada
    python predict.py --rebuild   # re-ejecuta antes la limpieza completa desde los CSV originales
    python predict.py --features nuevas.csv --output estimaciones.csv
"""
import argparse
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

import config


def load_bundle(path=config.MODEL_PATH) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"No existe {path}. Ejecuta primero: python train.py")
    return joblib.load(path)


def rebuild_processed_datasets(verbose: bool = False):
    """Re-ejecuta las 4 fases de limpieza (pipeline maestro del notebook) sobre los CSV de data."""
    import bpa_pipeline as bp

    config.ensure_dirs()
    datasets = bp.cargar_datasets_crudos()
    pipeline_maestro, _, _ = bp.build_pipelines(datasets, verbose=verbose)
    pipeline_maestro.fit_transform(datasets["cultivos"])


def prepare_features(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    if frame.empty or frame.columns.has_duplicates:
        raise ValueError("Se requieren filas de entrada y encabezados únicos.")
    missing = set(columns) - set(frame)
    extra = set(frame) - set(columns)
    if missing or extra:
        raise ValueError(f"Columnas faltantes: {sorted(missing)}. Columnas adicionales: {sorted(extra)}.")
    ordered = frame.loc[:, columns].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(ordered.to_numpy(dtype=float)).all():
        raise ValueError("Las características deben contener números finitos, sin nulos.")
    return ordered


def uses_log_target(clean: pd.DataFrame, regression: pd.DataFrame, target: str) -> bool:
    real = clean[target].to_numpy(dtype=float)
    trained = regression[target].to_numpy(dtype=float)
    if len(trained) != len(real):
        raise ValueError("Los datasets limpio y de regresión tienen distintas cantidades de filas.")
    if np.allclose(trained, real):
        return False
    if np.allclose(trained, np.log1p(real)):
        return True
    raise ValueError("El target del dataset de regresión no coincide con el dataset limpio.")


def predict_feature_rows(bundle: dict, frame: pd.DataFrame, log_target: bool) -> np.ndarray:
    ordered = prepare_features(frame, bundle["feature_columns"])
    predictions = np.asarray(bundle["model"].predict(ordered), dtype=float)
    return np.expm1(predictions) if log_target else predictions


def build_predictions_table(bundle: dict, run_ts: str) -> pd.DataFrame:
    target = bundle["target_col"]
    clean = pd.read_csv(config.clean_dataset_path())
    reg = pd.read_csv(config.regression_dataset_path())

    # df_consolidado_regresion conserva el orden/filas de df_consolidado_limpiado (las fases 3 y 4 no filtran filas)
    if len(clean) != len(reg):
        raise ValueError(f"Filas distintas entre dataset limpio ({len(clean)}) y de regresión ({len(reg)}).")

    missing = [c for c in bundle["feature_columns"] if c not in reg.columns]
    if missing:
        raise ValueError(f"El dataset no contiene las features que espera el modelo: {missing}. Reentrena con python train.py")
    real = clean[target].to_numpy(dtype=float)
    log_target = uses_log_target(clean, reg, target)
    features = reg[bundle["feature_columns"]]
    pred = predict_feature_rows(bundle, features, log_target)

    conjunto = np.full(len(clean), "No evaluado", dtype=object)
    if bundle.get("n_train_rows") == len(clean) and bundle.get("holdout_model") is not None:
        validation_idx = bundle["validation_idx"]
        validation = np.asarray(bundle["holdout_model"].predict(features.iloc[validation_idx]), dtype=float)
        pred[validation_idx] = np.expm1(validation) if log_target else validation
        conjunto[:] = "Entrenamiento"
        conjunto[validation_idx] = "Validacion"
    error = pred - real

    return pd.DataFrame({
        "Pais": clean["Pais"],
        "Anio": clean["Year"],
        "Cultivo": clean["Cultivo"],
        "Grupo": clean["Agrupacion"],
        "Produccion_Real_t": real,
        "Produccion_Predicha_t": pred,
        "Error_t": error,
        "Error_Abs_t": np.abs(error),
        "Error_Pct": np.where(real != 0, error / np.where(real != 0, real, 1) * 100, np.nan),
        "Conjunto_Seleccion": conjunto,
        "Fecha_Ejecucion": run_ts,
    })


def write_predictions(table: pd.DataFrame):
    config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(config.PREDICTIONS_PATH, index=False, encoding="utf-8-sig")


def predict_new_csv(bundle: dict, source: Path, output: Path) -> int:
    if source.resolve() == output.resolve() or output.resolve() == config.PREDICTIONS_PATH.resolve():
        raise ValueError("Guarda las predicciones nuevas en un archivo distinto del origen y del histórico.")
    clean = pd.read_csv(config.clean_dataset_path())
    regression = pd.read_csv(config.regression_dataset_path())
    columns = bundle["feature_columns"]
    features = prepare_features(pd.read_csv(source), columns)
    reference = regression[columns]
    outside = features.lt(reference.min()) | features.gt(reference.max())
    outside |= (reference.nunique() <= 2) & ~features.isin({
        column: reference[column].dropna().unique() for column in columns
    })
    result = features.assign(
        Produccion_Estimada_t=predict_feature_rows(
            bundle, features, uses_log_target(clean, regression, bundle["target_col"])
        ),
        Modelo=bundle["model_name"],
        Fecha_Modelo=bundle["trained_at"],
        Fuera_Rango_Entrenamiento=outside.any(axis=1),
    )
    result.to_csv(output, index=False, encoding="utf-8-sig")
    return len(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rebuild", action="store_true", help="Re-ejecuta la limpieza desde los CSV originales antes de predecir.")
    parser.add_argument("--features", type=Path, help="CSV de entradas preparadas sin columna objetivo.")
    parser.add_argument("--output", type=Path, help="CSV de destino.")
    args = parser.parse_args()

    bundle = load_bundle()
    if args.features:
        if args.rebuild or not args.output:
            parser.error("--features requiere --output y no se combina con --rebuild.")
        count = predict_new_csv(bundle, args.features, args.output)
        print(f"Predicciones nuevas: {args.output} ({count} filas)")
        return

    if args.rebuild:
        rebuild_processed_datasets()
    run_ts = bundle.get("trained_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    table = build_predictions_table(bundle, run_ts)
    has_validation = table["Conjunto_Seleccion"].eq("Validacion").any()
    output = args.output or (config.PREDICTIONS_PATH if has_validation else config.OUTPUTS_DIR / "predictions_refit.csv")
    if not has_validation and output.resolve() == config.PREDICTIONS_PATH.resolve():
        parser.error("La salida contiene solo estimaciones del modelo final. Usa un destino distinto del histórico validado.")
    table.to_csv(output, index=False, encoding="utf-8-sig")
    print(f"Predicciones: {output} ({len(table)} filas)")


if __name__ == "__main__":
    main()
