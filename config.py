"""Configuración central del proyecto (rutas relativas, parámetros y nombres de archivos)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Los CSV de origen viven en la raíz del proyecto; se puede sobreescribir con BPA_DATA_DIR.
DATA_DIR = Path(os.environ.get("BPA_DATA_DIR", BASE_DIR))
OUTPUTS_DIR = BASE_DIR / "outputs"
MODELS_DIR = BASE_DIR / "models"
LOGS_DIR = BASE_DIR / "Logs"
PLOTS_DIR = LOGS_DIR / "Plots"

RAW_FILES = {
    "cultivos": "crop_products_2000-2024.csv",
    "fertilizantes": "fertilizers_by_product_2000-2024.csv",
    "uso_tierra": "land_use_2000-2024.csv",
    "pesticidas": "pesticide_use_2000-2024.csv",
    "temperatura": "temperature_change_2000-2024.csv",
    "agrupaciones": "crop_groups.csv",
}

# Equivalentes a DEFAULT_LOG_PATH / DEFAULT_IMG_DIR del notebook
LOG_PATH = str(LOGS_DIR / "pipeline_run_log.txt")
IMG_DIR = str(PLOTS_DIR)

# Datasets intermedios generados por el pipeline (nombre sin extensión, como en el notebook)
CLEAN_DATASET = "df_consolidado_limpiado"      # identificadores (Pais, Year, Cultivo, Agrupacion) + target real
REGRESSION_DATASET = "df_consolidado_regresion"  # features finales + target

# Entregables
MODEL_PATH = MODELS_DIR / "model.joblib"
PREDICTIONS_PATH = OUTPUTS_DIR / "predictions.csv"
METRICS_PATH = OUTPUTS_DIR / "model_metrics.csv"
CANDIDATES_PATH = OUTPUTS_DIR / "model_candidates.csv"
FEATURE_IMPORTANCE_PATH = OUTPUTS_DIR / "feature_importance.csv"

# Parámetros del modelo (idénticos a los del notebook)
TARGET_COL = "Produccion (t)"
METRIC_CRITERIA = "r2"
TEST_SIZE = 0.2
RANDOM_STATE = 42

# True imprime tablas/gráficos por consola (comportamiento del notebook); en scripts va en False.
VERBOSE = False


def ensure_dirs():
    for d in (OUTPUTS_DIR, MODELS_DIR, LOGS_DIR, PLOTS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def clean_dataset_path() -> Path:
    return OUTPUTS_DIR / f"{CLEAN_DATASET}.csv"


def regression_dataset_path() -> Path:
    return OUTPUTS_DIR / f"{REGRESSION_DATASET}.csv"
