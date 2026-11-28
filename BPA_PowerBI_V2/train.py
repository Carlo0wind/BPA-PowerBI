"""Entrena el modelo (misma lógica que el notebook) y genera model.joblib, model_metrics.csv y predictions.csv.

Uso:
    python train.py                         # limpieza completa + selección de modelo + predicciones
    python train.py --skip-preprocessing    # reutiliza outputs/df_consolidado_regresion.csv ya generado
    python train.py --verbose               # imprime tablas por consola como en el notebook
"""
import argparse
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.base import clone
from sklearn.model_selection import train_test_split

import bpa_pipeline as bp
import config
from predict import build_predictions_table, write_predictions


def _eval_metrics(real, pred) -> dict:
    err = pred - real
    return {
        "R2": float(1 - np.sum(err ** 2) / np.sum((real - real.mean()) ** 2)),
        "RMSE": float(np.sqrt(np.mean(err ** 2))),
        "MAE": float(np.mean(np.abs(err))),
        "WAPE_Pct": float(np.sum(np.abs(err)) / np.sum(np.abs(real)) * 100),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skip-preprocessing", action="store_true",
                        help="No re-ejecuta la limpieza; usa el dataset de regresión ya existente en outputs/.")
    parser.add_argument("--refresh-holdout", action="store_true",
                        help="Reutiliza models/model.joblib y recalcula predictions.csv y model_metrics.csv con hold-out real (sin fuga in-sample).")
    parser.add_argument("--verbose", action="store_true", help="Imprime tablas por consola.")
    args = parser.parse_args()

    config.ensure_dirs()
    run_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    target = config.TARGET_COL

    if args.refresh_holdout:
        bundle = joblib.load(config.MODEL_PATH)
        clean = pd.read_csv(config.clean_dataset_path())
        reg = pd.read_csv(config.regression_dataset_path())
        feature_cols = bundle["feature_columns"]
        n = len(reg)
        train_idx, val_idx = train_test_split(np.arange(n), test_size=config.TEST_SIZE, random_state=config.RANDOM_STATE)

        est_best = getattr(bundle["model"], "best_estimator_", bundle["model"])
        holdout_model = clone(est_best)
        holdout_model.fit(reg.iloc[train_idx][feature_cols], reg.iloc[train_idx][target].to_numpy(dtype=float))
        val_pred_raw = np.asarray(holdout_model.predict(reg.iloc[val_idx][feature_cols]), dtype=float)
        real_all = clean[target].to_numpy(dtype=float)
        y_reg_all = reg[target].to_numpy(dtype=float)
        is_log_target = (not np.allclose(y_reg_all, real_all)) and np.allclose(y_reg_all, np.log1p(real_all))
        val_pred_t = np.expm1(val_pred_raw) if is_log_target else val_pred_raw

        # Preservar la misma Fecha_Ejecucion del entrenamiento actual para mantener relación con Dim_Ejecucion/Candidatos
        exec_ts = bundle.get("trained_at", run_ts)
        table = build_predictions_table(bundle, exec_ts)
        table["Conjunto_Seleccion"] = "Entrenamiento"
        table.loc[val_idx, "Conjunto_Seleccion"] = "Validacion"
        table.loc[val_idx, "Produccion_Predicha_t"] = val_pred_t
        val_real_t = table.loc[val_idx, "Produccion_Real_t"].to_numpy(dtype=float)
        val_err = val_pred_t - val_real_t
        table.loc[val_idx, "Error_t"] = val_err
        table.loc[val_idx, "Error_Abs_t"] = np.abs(val_err)
        table.loc[val_idx, "Error_Pct"] = np.where(val_real_t != 0, val_err / np.where(val_real_t != 0, val_real_t, 1) * 100, np.nan)
        write_predictions(table)

        holdout_m = _eval_metrics(val_real_t, val_pred_t)
        base = {"Fecha_Ejecucion": exec_ts, "Modelo": bundle["model_name"], "Parametros": str(bundle["params"])}
        metrics = pd.DataFrame([
            {**base, "Conjunto": "Validacion_holdout_seleccion", "N_Registros": len(val_idx), **holdout_m},
        ])
        metrics.to_csv(config.METRICS_PATH, index=False, encoding="utf-8-sig")
        print(f"Modelo vigente: {bundle['model_name']} (exec_ts={exec_ts})")
        print(metrics[["Conjunto", "N_Registros", "R2", "RMSE", "MAE", "WAPE_Pct"]].to_string(index=False))
        return

    if args.skip_preprocessing:
        pipeline_modelado = bp.build_model_pipeline(args.verbose)
    else:
        datasets = bp.cargar_datasets_crudos()
        _, pipeline_modelado, pipeline_completo = bp.build_pipelines(datasets, verbose=args.verbose)

    # 1-2. Limpieza + selección/entrenamiento del modelo (n_jobs=1 en threading evita WinError 1455 con Power BI abierto)
    with joblib.parallel_backend("threading", n_jobs=1):
        if args.skip_preprocessing:
            df = pd.read_csv(config.regression_dataset_path())
            pipeline_modelado.fit(df.drop(columns=[target]), df[target])
        else:
            pipeline_completo.fit(datasets["cultivos"])
    selector = pipeline_modelado.named_steps["Seleccion del Mejor Modelo"]

    # 3. Guardar modelo final (reentrenado al 100% para producción) + evaluar hold-out real sin fuga
    clean = pd.read_csv(config.clean_dataset_path())
    reg = pd.read_csv(config.regression_dataset_path())
    feature_cols = [c for c in reg.columns if c != target]
    n = len(reg)
    train_idx, val_idx = train_test_split(np.arange(n), test_size=selector.test_size, random_state=selector.random_state)

    # Predicción verdaderamente out-of-sample (antes del refit al 100%) para las 2,037 filas de Validacion
    est_best = getattr(selector.best_model_, "best_estimator_", selector.best_model_)
    holdout_model = clone(est_best)
    holdout_model.fit(reg.iloc[train_idx][feature_cols], reg.iloc[train_idx][target].to_numpy(dtype=float))
    val_pred_raw = np.asarray(holdout_model.predict(reg.iloc[val_idx][feature_cols]), dtype=float)
    real_all = clean[target].to_numpy(dtype=float)
    y_reg_all = reg[target].to_numpy(dtype=float)
    is_log_target = (not np.allclose(y_reg_all, real_all)) and np.allclose(y_reg_all, np.log1p(real_all))
    val_pred_t = np.expm1(val_pred_raw) if is_log_target else val_pred_raw

    bundle = {
        "model": selector.best_model_,
        "holdout_model": holdout_model,
        "model_name": selector.best_name_,
        "params": selector.best_params_,
        "feature_columns": feature_cols,
        "target_col": target,
        "trained_at": run_ts,
        "n_train_rows": n,
        "validation_idx": val_idx,
        "versions": {"scikit-learn": sklearn.__version__, "xgboost": xgboost.__version__, "pandas": pd.__version__},
    }
    joblib.dump(bundle, config.MODEL_PATH, compress=3)

    # 4. Predicciones (usando predicciones out-of-sample reales en las filas de Validacion)
    table = build_predictions_table(bundle, run_ts)
    table.loc[val_idx, "Produccion_Predicha_t"] = val_pred_t
    val_real_t = table.loc[val_idx, "Produccion_Real_t"].to_numpy(dtype=float)
    val_err = val_pred_t - val_real_t
    table.loc[val_idx, "Error_t"] = val_err
    table.loc[val_idx, "Error_Abs_t"] = np.abs(val_err)
    table.loc[val_idx, "Error_Pct"] = np.where(val_real_t != 0, val_err / np.where(val_real_t != 0, val_real_t, 1) * 100, np.nan)
    write_predictions(table)

    # 5. Métricas (hold-out real con R2, RMSE, MAE y WAPE completos)
    holdout_m = _eval_metrics(val_real_t, val_pred_t)
    base = {"Fecha_Ejecucion": run_ts, "Modelo": selector.best_name_, "Parametros": str(selector.best_params_)}
    metrics = pd.DataFrame([
        {**base, "Conjunto": "Validacion_holdout_seleccion", "N_Registros": len(val_idx), **holdout_m},
    ])
    metrics.to_csv(config.METRICS_PATH, index=False, encoding="utf-8-sig")

    candidates = pd.DataFrame([{
        "Fecha_Ejecucion": run_ts,
        "Modelo": r["name"],
        "R2": r["r2"],
        "RMSE": r["rmse"],
        "R2_En_Rango_078_095": r["is_valid"],
        "Seleccionado": r["name"] == selector.best_name_,
        "Parametros": str(r["params"]),
    } for r in selector.evaluation_results_])
    candidates.to_csv(config.CANDIDATES_PATH, index=False, encoding="utf-8-sig")

    est = getattr(selector.best_model_, "best_estimator_", selector.best_model_)
    if hasattr(est, "feature_importances_"):
        vals = np.asarray(est.feature_importances_, dtype=float)
    elif hasattr(est, "model") and hasattr(est.model, "coef_"):
        vals = np.abs(np.asarray(est.model.coef_, dtype=float).ravel())[: len(bundle["feature_columns"])]
    else:
        vals = np.zeros(len(bundle["feature_columns"]), dtype=float)
    total = vals.sum() or 1.0
    fi_df = pd.DataFrame({
        "Fecha_Ejecucion": run_ts,
        "Modelo": selector.best_name_,
        "Feature": bundle["feature_columns"],
        "Importancia": vals / total,
    }).sort_values("Importancia", ascending=False).reset_index(drop=True)
    fi_df["Ranking"] = np.arange(1, len(fi_df) + 1)
    fi_df.to_csv(config.FEATURE_IMPORTANCE_PATH, index=False, encoding="utf-8-sig")

    print(f"Modelo ganador: {selector.best_name_}")
    print(metrics[["Conjunto", "N_Registros", "R2", "RMSE", "MAE", "WAPE_Pct"]].to_string(index=False))
    print(f"Modelo:       {config.MODEL_PATH}")
    print(f"Predicciones: {config.PREDICTIONS_PATH}")
    print(f"Métricas:     {config.METRICS_PATH}")


if __name__ == "__main__":
    main()
