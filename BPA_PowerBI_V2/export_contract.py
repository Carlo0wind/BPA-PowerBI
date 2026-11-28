"""Regenera la documentación del estimador desde los artefactos del notebook."""
import json

import pandas as pd

import agro_scenarios as ag
import config
from prepare_powerbi import comparison_rows


def main():
    bundle, version = ag.model()
    data, log_target = ag.historical()
    experiments = comparison_rows(config.BASE_DIR.parent / "BPA-TF-G1-Notebook_v2.ipynb")
    winner = next(r for r in experiments if r["Seleccionado"] == "true")
    metrics = pd.read_csv(config.METRICS_PATH).iloc[0]
    if abs(float(winner["RMSE"])-metrics.RMSE) > 0.01 or abs(float(winner["R2"])-metrics.R2) > 0.0001:
        raise ValueError("Las métricas publicadas difieren del notebook.")
    metadata = dict(model_version=version, algorithm=type(bundle["model"]).__name__,
                    parameters=bundle["model"].get_params(), target=bundle["target_col"], unit="t",
                    log_target=log_target, grain="país, año, cultivo", trained_at=bundle["trained_at"],
                    library_versions=bundle["versions"], countries=sorted(data.Pais.unique()),
                    years=[int(data.Year.min()), int(data.Year.max())], refit_rows=len(data),
                    evaluation=dict(kind="validación interna aleatoria 80/20", rows=int(metrics.N_Registros),
                                    r2=metrics.R2, rmse_t=metrics.RMSE, source=winner["Fuente"]),
                    source="FAOSTAT", limitations=["Selección de variables previa al split",
                    "Asignación de insumos proporcional al área", "Sin prueba temporal independiente"])
    schema = [dict(name=k, label=ag.LABELS[k], dtype="float64", unit="ha" if k==ag.AREA else "t",
                   preprocessing="área cosechada" if k==ag.AREA else "cantidad nacional × área cosechada / área total en ha",
                   online_transform="identidad", minimum=float(data[k].min()), maximum=float(data[k].max()))
              for k in bundle["feature_columns"]]
    for filename, content in [("metadata.json", metadata), ("feature_schema.json", schema)]:
        (config.MODELS_DIR / filename).write_text(json.dumps(content, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
