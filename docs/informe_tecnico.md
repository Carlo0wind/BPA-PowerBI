# Informe técnico - BPA-TF-G1-Notebook_v2

## 1. Resumen

Regresión para predecir `Produccion (t)` por País-Año-Cultivo (2002-2024; 6 países, 92 cultivos, 10 185 filas tras limpieza). El notebook (18 celdas de código, escrito para Colab) limpia y une 6 CSV, selecciona variables por correlación y compara 17 candidatos de regresión; el modelo ganador se reentrena con todos los datos.

## 2. Datasets de entrada

| Archivo | Filas | Uso |
|---|---|---|
| crop_products_2000-2024.csv | 38 835 | Área cosechada, rendimiento y producción por País-Año-Cultivo (pivote de `Element`) |
| fertilizers_by_product_2000-2024.csv | 1 259 | Fertilizantes por tipo, País-Año |
| pesticide_use_2000-2024.csv | 1 533 | Pesticidas (`Agricultural Use`), País-Año |
| land_use_2000-2024.csv | 150 | `Area Total (1000 ha)`, País-Año |
| temperature_change_2000-2024.csv | 150 | `Cambio Temp. (C°)`, País-Año |
| crop_groups.csv | 9 545 | Cultivo -> Agrupación (12 grupos prioritarios) |

## 3. Variable objetivo y features

- Objetivo: `Produccion (t)`.
- Features finales (12, salida de la fase 4 en la última ejecución): `Area Cosechada (ha)`, `DAP`, `Urea`, `Ammonium sulphate`, `MAP`, `Ammonium nitrate (AN)`, `MOP`, `Herbicides`, `Insecticides`, `SOP`, `Fungicides and Bactericides`, `Superphosphates above 35%`.
- Nota: el umbral es `umbral_porcentaje=70.0`; el método ganador (pearson/spearman/kendall/pearson_log) se decide por número de variables que superan el umbral. El notebook guardó ejecuciones donde ganó `pearson` y `pearson_log` (en ese caso el target pasa a escala ln(x+1); `predict.py` lo detecta y devuelve toneladas).

## 4. Transformaciones (orden real del pipeline)

1. Fase 1: por dataset -> eliminar columnas, pivotar (`Element`/`Item`), renombrar, exportar; filtros especiales de pesticidas y agrupaciones; `MultiDatasetMerger` (join inner uso tierra-temperatura, left con fertilizantes, pesticidas y cultivos); rendimiento / 1000.
2. Fase 2: filtro año >= 2002, eliminar nulos del target, estandarización por regla de 3 de fertilizantes y pesticidas (`x * AreaCosechada / (AreaTotal * 1000)`), eliminar columnas con >= 65 % de nulos, duplicados por (Year, Pais, Cultivo), `Agrupacion` nula -> `Others`, imputación por mediana (Cultivo, Pais), eliminar el 25 % de cultivos menos frecuentes.
3. Fase 3 (EDA): quita `Year`, `Pais`, `Rendimiento (t/ha)`; gráficos a `Logs/Plots`.
4. Fase 4: one-hot de `Agrupacion`, comparación de 4 matrices de correlación, selección de variables, exporta `df_consolidado_regresion`.

## 5. Modelos (`BestRegressionModelSelector`)

17 candidatos, split 80/20 (`random_state=42`), `RandomizedSearchCV` (10 iter., 5 folds):

- `StandardLinearModel` x {linear, log, sqrt, yeo-johnson} (StandardScaler + OLS).
- `AdvancedRegressionModel` polinomial grado 2 y 3 x 4 transformaciones.
- `DecisionTreeRegressor` (base y tuned), `RandomForestRegressor` (base y tuned), `XGBRegressor` (base y tuned).

Regla de selección: mayor R² dentro de [0.78, 0.95]; si ninguno, el más cercano a la correlación media con preferencia por valores superiores. Ejecución actual: ganó `DecisionTreeRegressor(max_depth=10)`, R² hold-out 0.9066, RMSE 1.17e7 t.

## 6. Pipelines

`pipeline_raw_*` (6 sub-pipelines) -> `pipeline_fase1..4` -> `pipeline_maestro` -> `pipeline_modelado` -> `CompletePredictivePipeline`. En el proyecto se construyen con `bpa_pipeline.build_pipelines()`.

## 7. Dependencias

pandas, numpy, scikit-learn, scipy (`yeojohnson`, `randint`, `uniform`), xgboost, matplotlib, seaborn, joblib. Eliminadas por no usarse: google.colab, statsmodels, KMeans, math, sys, `estimator_html_repr` (solo visual).

## 8. Hallazgos / riesgos (sin corregir para no alterar la lógica)

1. Las predicciones son in-sample: el ganador se reentrena con todo el dataset (R² completo 0.998 vs hold-out 0.907). Para reportar a negocio usar el hold-out.
2. `CompletePredictivePipeline.predict` del notebook no predice sobre datos nuevos: relee `df_consolidado_regresion.csv`. Por eso `predict.py` se apoya en ese mismo dataset (o en `--rebuild`).
3. El modelo ganador no es estable entre ejecuciones/datos (el log histórico muestra Linear, XGB, RF y DT ganadores).
4. `RandomForestRegressor(criterion='friedman_mse')` no es válido en scikit-learn 1.9: 2 de 50 ajustes fallan en la búsqueda de RF tuned (se ignoran, aparece un warning).
5. `Area Cosechada (ha)` solo se conoce tras la cosecha: el modelo sirve para explicar/estimar, no para predicción ex-ante.
6. `NullRegisterDropper` itera sobre `X` y no sobre `X_t`; correcto con una sola columna (caso actual).
7. `Pivoter` concatena filas una a una (O(n²)); aceptable con estos volúmenes (~2.5 min total).
8. 40 filas tienen `Produccion_Real_t = 0` (Error % vacío).

## 9. Cambios aplicados al notebook y su impacto

| # | Cambio | Impacto |
|---|---|---|
| 1 | Eliminado `google.colab` y `drive.mount` | Ejecutable en VS Code |
| 2 | Rutas `/content/drive/MyDrive/BPA` -> `config.py` con rutas relativas | Portable; `BPA_DATA_DIR` opcional |
| 3 | Código del notebook movido a `bpa_pipeline.py` sin modificar funciones/clases | Misma lógica; importable por scripts |
| 4 | Pipelines de celdas finales en `build_pipelines()` | Misma definición; sin estado global |
| 5 | `matplotlib` backend Agg y `display()` -> helper | No bloquea la ejecución por consola |
| 6 | `DatasetExporter.__sklearn_is_fitted__` | Requerido por scikit-learn >= 1.8 (`Pipeline.transform`); sin efecto en resultados |
| 7 | Atributos `best_name_` (selector) y `winner_method_` (Correlogram) | Solo informativos para métricas |
| 8 | `train.py` / `predict.py` | Guardado de modelo, métricas y tabla Power BI |
