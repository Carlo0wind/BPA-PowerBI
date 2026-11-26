# BPA - Predicción de producción agrícola (t)

Pipeline reproducible, ejecutable desde VS Code, derivado del notebook `BPA-TF-G1-Notebook_v2.ipynb` (la lógica de limpieza, el feature engineering y la selección de modelos no se modificó). Entrega una tabla de predicciones lista para Power BI.

## Estructura

```
BPA/
├── config.py                 # rutas relativas y parámetros
├── bpa_pipeline.py           # funciones, transformadores y modelos del notebook (sin Colab)
├── BPA-TF-G1-Notebook_v2_local.ipynb   # notebook original sin Colab (rutas relativas); el original queda intacto
├── train.py                  # limpieza + selección de modelo + model.joblib + métricas + predicciones
├── predict.py                # regenera predictions.csv con el modelo guardado
├── requirements.txt
├── crop_*.csv, fertilizers_*.csv, land_use_*.csv, pesticide_*.csv, temperature_*.csv   # datos de entrada
├── models/model.joblib
├── outputs/                  # predictions.csv, model_metrics.csv, model_candidates.csv + datasets intermedios
├── Logs/                     # pipeline_run_log.txt y Plots/
└── docs/                     # informe técnico y guía Power BI (modelo, DAX, páginas)
```

En Windows `outputs/` y `Outputs/` son la misma carpeta; en Linux/macOS usar siempre `outputs/`.

## Instalación

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Probado con Python 3.14, pandas 3.1, scikit-learn 1.9, xgboost 3.4. Los CSV de entrada se esperan en la raíz del proyecto (o en la carpeta indicada en la variable de entorno `BPA_DATA_DIR`).

Para usar el notebook en VS Code: `pip install ipykernel`, seleccionar el kernel `.venv` y abrir `BPA-TF-G1-Notebook_v2_local.ipynb` con la carpeta del proyecto como directorio de trabajo.

## Entrenamiento

```powershell
python train.py                          # flujo completo (~2.5 min)
python train.py --skip-preprocessing     # reutiliza outputs/df_consolidado_regresion.csv
python train.py --verbose                # tablas por consola como en el notebook
```

Genera:

| Archivo | Contenido |
|---|---|
| `models/model.joblib` | Modelo ganador + columnas de features + metadatos (versiones, fecha, índices de validación) |
| `outputs/predictions.csv` | Tabla final para Power BI (una fila por País, Año, Cultivo) |
| `outputs/model_metrics.csv` | R², RMSE (hold-out de selección) y R², RMSE, MAE, WAPE (dataset completo) |
| `outputs/model_candidates.csv` | R² y RMSE de los 17 candidatos evaluados y cuál se seleccionó |
| `Logs/pipeline_run_log.txt`, `Logs/Plots/` | Log y gráficos EDA (el log se acumula entre ejecuciones) |

### Columnas de `predictions.csv`

`Pais, Anio, Cultivo, Grupo, Produccion_Real_t, Produccion_Predicha_t, Error_t, Error_Abs_t, Error_Pct, Conjunto_Seleccion, Fecha_Ejecucion`

- `Error_t = Predicha - Real`; `Error_Pct = Error_t / Real * 100` (vacío si Real = 0).
- `Conjunto_Seleccion`: `Validacion` = filas apartadas (20 %, `random_state=42`) para elegir el modelo; `Entrenamiento` = resto.
- Importante: igual que en el notebook, el modelo ganador se reentrena con el 100 % de los datos, por lo que las predicciones sobre `Entrenamiento` y `Validacion` son *in-sample*. La métrica honesta es la de `Validacion_holdout_seleccion` en `model_metrics.csv`.

## Actualización

1. Reemplazar los CSV de origen por los nuevos (mismos nombres y estructura).
2. `python train.py` (reentrena y regenera todo). Si solo se quiere refrescar predicciones con el modelo actual sobre datos nuevos: `python predict.py --rebuild`.
3. Actualizar el informe de Power BI.
4. El modelo ganador puede cambiar entre ejecuciones si cambian los datos (regla de selección del notebook); revisar `model_candidates.csv`.

Cambios de modelo: se hacen en `BestRegressionModelSelector` (`bpa_pipeline.py`). Cambios de limpieza: en `build_pipelines()` (mismos pasos que las celdas finales del notebook).

Ejecución programada (Programador de tareas de Windows, diaria 06:00):

```powershell
schtasks /Create /SC DAILY /ST 06:00 /TN "BPA_train" /TR "powershell -NoProfile -Command \"cd 'C:\ruta\BPA'; .venv\Scripts\python train.py\""
```

## Conexión con Power BI

1. Power BI Desktop > Obtener datos > Texto/CSV > `outputs/predictions.csv` (codificación UTF-8). Repetir con `model_metrics.csv` y `model_candidates.csv`.
2. Usar un parámetro `RutaProyecto` en Power Query para no fijar rutas absolutas.
3. Convertir `Fecha_Ejecucion` a fecha/hora y construir el modelo estrella y las medidas según [docs/powerbi.md](docs/powerbi.md).
4. Con la puerta de enlace de datos locales se puede programar la actualización del semantic model después de la tarea de entrenamiento.

Más detalle técnico: [docs/informe_tecnico.md](docs/informe_tecnico.md).
