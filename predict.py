"""Genera outputs/predictions.csv a partir del modelo guardado en models/model.joblib.

Uso:
    python predict.py             # usa los datasets procesados existentes en outputs/
    python predict.py --rebuild   # re-ejecuta antes la limpieza completa desde los CSV originales
"""
import argparse
from datetime import datetime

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
    pred = np.asarray(bundle["model"].predict(reg[bundle["feature_columns"]]), dtype=float)

    real = clean[target].to_numpy(dtype=float)
    y_reg = reg[target].to_numpy(dtype=float)
    if np.allclose(y_reg, real):
        pass
    elif np.allclose(y_reg, np.log1p(real)):
        # Si la correlación ganadora fue 'pearson_log' el target viene en ln(x+1): se devuelve a toneladas
        pred = np.expm1(pred)
    else:
        raise ValueError("El target del dataset de regresión no coincide con el del dataset limpio (filas desalineadas).")

    error = pred - real
    conjunto = np.full(len(clean), "No evaluado", dtype=object)
    if bundle.get("n_train_rows") == len(clean):
        conjunto[:] = "Entrenamiento"
        conjunto[bundle["validation_idx"]] = "Validacion"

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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rebuild", action="store_true", help="Re-ejecuta la limpieza desde los CSV originales antes de predecir.")
    args = parser.parse_args()

    bundle = load_bundle()
    if args.rebuild:
        rebuild_processed_datasets()
    table = build_predictions_table(bundle, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    write_predictions(table)
    print(f"Predicciones: {config.PREDICTIONS_PATH} ({len(table)} filas)")


if __name__ == "__main__":
    main()
