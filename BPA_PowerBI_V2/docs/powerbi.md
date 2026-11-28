# Auditoría y entrega de AgriDecide

## Alcance y fuentes

El proyecto tiene un PBIP, una definición de reporte PBIR y un modelo TMDL. La revisión abarcó el informe académico, el notebook adjunto, el Notebook V2 del proyecto padre, los registros FAOSTAT procesados, el modelo persistido y la interfaz local. Git quedó como respaldo de las páginas retiradas. El tema, la paleta, Segoe UI, el lienzo de 1280 × 720 y el riel de navegación se conservaron.

| Fuente | Rol y comprobación |
|---|---|
| `BPA-TF-G1-Notebook_v2.ipynb`, celda 34 | Salida guardada de selección del modelo. Se contrastaron los 18 intentos con el CSV previo del proyecto padre. El SHA-256 del notebook queda en el nuevo CSV. |
| Notebook adjunto `BPA_TF_G1_Notebook.ipynb` | Versión anterior que seleccionó XGBoost. El informe adjunto concuerda con V2 y sirve de contexto. |
| `df_consolidado_limpiado.csv` y `predictions.csv` | 10.185 claves únicas e iguales de país–año–cultivo en ambos archivos. La producción real coincide fila a fila por clave. Alcance de 6 países, 2002–2024. |
| `correlations_spearman.csv` | Coeficientes con signo del dataset depurado, incluidos los factores asociados con valores bajos o negativos. El filtro de Resumen conserva fija esta población. |
| `model_metrics.csv` y predicciones con `Conjunto_Seleccion=Validacion` | Se recalcularon R², RMSE y WAPE sobre 2.037 observaciones locales. R² = 0,906568 y RMSE = 11.681.647,98 t, a la misma precisión publicada por V2. El WAPE local es 29,33 %. |
| `model.joblib` | Árbol de Decisión base, profundidad máxima 10, reentrenado sobre todos los datos. El archivo coincide byte a byte con el que consume la interfaz padre. |

La evaluación de selección usó un hold-out aleatorio del 20 % con semilla 42. El tuning de los árboles usó 10 configuraciones y 5 folds con mezcla. La selección eligió el mayor R² dentro de [0,78, 0,95]. No hubo validación temporal ni prueba independiente. La selección de variables precedió al split y puede introducir optimismo. Los resultados del modelo reentrenado sobre la campaña histórica se interpretan por separado de la evaluación interna.

## Comparación completa de Notebook V2

Los valores son de la misma partición interna. El CSV conserva los decimales publicados y los nombres del notebook. Los valores extremos se abrevian aquí con notación científica. Los hiperparámetros ganadores de las búsquedas optimizadas no figuran en la salida guardada.

| Intento | Variante | Objetivo | Versión | R² | RMSE (t) |
|---|---|---|---|---:|---:|
| E01 | Regresión lineal | Original | Base | 0,2746 | 32.550.393,98 |
| E02 | Regresión lineal | Log | Base | −1927,7655 | 1.678.402.194,39 |
| E03 | Regresión lineal | Raíz | Base | 0,2077 | 34.017.383,74 |
| E04 | Regresión lineal | Yeo–Johnson | Base | −55,3164 | 286.796.353,74 |
| E05 | Polinómica grado 2 | Original | Base | −1,3861 | 59.033.380,30 |
| E06 | Polinómica grado 3 | Original | Base | −2952,2201 | 2.076.845.714,56 |
| E07 | Polinómica grado 2 | Log | Base | −8,77892 × 10²⁸ | 1,13234 × 10²² |
| E08 | Polinómica grado 2 | Raíz | Base | −15,8781 | 157.006.898,49 |
| E09 | Polinómica grado 3 | Raíz | Base | −794.533.904,5372 | 1.077.240.187.504,71 |
| E10 | Polinómica grado 2 | Yeo–Johnson | Base | −2,67038 × 10¹⁴ | 6,24515 × 10¹⁴ |
| E11 | Polinómica grado 3 | Yeo–Johnson | Base | −1,58287 × 10¹⁰⁰ | 4,80815 × 10⁵⁷ |
| E12 | **Árbol de Decisión** | **Original** | **Base** | **0,9066** | **11.681.647,98** |
| E13 | Árbol de Decisión | Original | Optimizado | 0,8685 | 13.855.971,73 |
| E14 | Random Forest | Original | Base | 0,8634 | 14.124.744,90 |
| E15 | Random Forest | Original | Optimizado | 0,8212 | 16.159.958,22 |
| E16 | XGBoost | Original | Base | 0,7944 | 17.329.589,82 |
| E17 | XGBoost | Original | Optimizado | 0,8062 | 16.822.525,45 |
| E18 | Polinómica grado 3 | Log | Base | — | Fallo numérico |

El árbol base cumple el rango de selección y tiene el mayor R² y el menor RMSE de los resultados guardados. XGBoost fue la única familia cuyo ajuste mejoró ambas métricas, con ΔR² de +0,0118 y ΔRMSE de −507.064,37 t. R² mide ajuste relativo y RMSE, magnitud del error en toneladas.

## Hallazgos para planificar

- **Resumen.** El dataset contiene 42.315,13 Mt de producción y 4.530,16 millones de ha cosechadas. Brasil y Estados Unidos concentran aproximadamente el 86,8 % del volumen histórico. El área cosechada tiene ρ = 0,8886, seguida por DAP (0,8152) y urea (0,8134). La asignación de insumos por área puede reforzar esas asociaciones.
- **Modelo.** Se conservaron los resultados negativos y el fallo del polinómico grado 3 con log. La dispersión muestra 2.031 pares positivos y una referencia y=x. Seis pares quedan fuera del gráfico por la escala logarítmica y siguen incluidos en las métricas. Los filtros de la matriz y la dispersión no alteran el ganador global.
- **Decisión.** Para los mismos 445 segmentos país–cultivo de 2024, el volumen fue 2.128,36 Mt observado y 2.121,47 Mt en la base estimada (−0,32 %). Brasil y Estados Unidos reúnen alrededor del 87,6 % de la base. El volumen estimado orienta dónde dimensionar almacenamiento y transporte. Conviene contrastar los segmentos de alto error con datos de campo antes de reservar capacidad.
- **Escenarios.** Se compararon con la base los cambios conjuntos de −10 %, +5 % y +10 % en área e insumos físicos. El modelo devolvió 1.029,27 Mt, 2.423,56 Mt y 1.329,66 Mt, respectivamente. La respuesta de este árbol a los supuestos no es monotónica, de modo que las alternativas sirven como pruebas de sensibilidad sobre la campaña histórica.

## Rutas y modelo semántico

| Antes | Después | Archivo y prueba |
|---|---|---|
| Raíz de Power Query apuntaba a una carpeta personal de OneDrive | `pRutaProyecto` apunta a la raíz real de V2 y se recalcula con `prepare_powerbi.py` al mover el proyecto | `expressions.tmdl` y script de configuración. Se comprobó que los archivos de origen existen. |
| Referencias mezcladas a `outputs` y `Outputs` | `Outputs` coincide con el directorio del proyecto | `config.py` y consultas M existentes. |
| Los CSV crudos se buscaban dentro de V2 | `BPA_DATA_DIR`, `data/raw` o el proyecto padre | `config.py`. Se localizaron los seis CSV crudos. |
| El CSV de comparación faltaba en V2 | `Outputs/comparison_experiments.csv` se genera desde la salida guardada íntegra | `prepare_powerbi.py`. Exactitud contrastada frente al notebook y la copia padre. |
| Escenarios fijos en la página | `Outputs/powerbi_scenarios.csv` contiene 1.780 inferencias con identificación de origen | Se volvió a ejecutar el modelo persistido. El CSV original de escenarios se conservó. |
| `CompletePredictivePipeline.predict()` sustituía las entradas por el histórico | `predict(X)` usa las características preparadas recibidas y su orden de entrenamiento | `bpa_pipeline.py`, `predict.py`, `train.py`. La entrada por CSV valida las columnas y preserva el histórico de validación. |

- `Fact_Correlacion` importa la correlación global, con un coeficiente por variable. `Fact_Validacion` selecciona solo pares positivos de validación y crea puntos de referencia y=x. Estas tablas están desconectadas deliberadamente.
- `Fact_Escenarios` importa el resultado por país, cultivo, año y escenario. Tres relaciones activas 1:* desde las dimensiones homólogas aplican los filtros de Decisión.
- `Dim_Ejecucion` toma la unión de las cuatro tablas que tienen marca de tiempo. Esto incorpora los 12 registros de importancia con su propia fecha. Conserva las fechas originales de las fuentes.
- Las medidas de Resumen usan volumen y área de grano compatible. La variación usa el último año visible y el año inmediatamente anterior. Las medidas de Modelo vinculan R² y RMSE al mismo ganador. En Decisión las tarjetas usan la campaña de los escenarios y la serie evita sumar alternativas mutuamente excluyentes.
- Se corrigieron los resultados indefinidos de precisión y R², el formato decimal de R² y la lectura de la selección del parámetro de campo. La tabla de comparación muestra el fallo como tal y resalta solo al ganador.
- Las páginas ocultas `comp_detail` y `tt_comparison` sirven al botón de parámetros y al tooltip de su mapa de calor. Las antiguas páginas Riesgo, Factores y Modelo salieron de la navegación. Las tablas y medidas heredadas se conservaron.

## Pruebas

| Estado | Comprobación |
|---|---|
| Implementado y probado | Carga del modelo TMDL desde disco en el MCP, lectura de relaciones y medidas, verificación de los CSV, 18 intentos frente al notebook, recálculo del hold-out, claves sin duplicados, correspondencia de las 1.780 inferencias y revisión estática de páginas, campos, botones e interacciones. |
| Implementado y probado | 88 archivos de proyecto contrastados con esquemas públicos de Microsoft. Las declaraciones de visuales se ajustaron a `visualContainer` 2.13.0, que acepta la estructura preservada. Las URLs heredadas de las versiones 2.14.0 y 2.15.0 devolvieron 404. |
| Implementado y probado | Inferencia por CSV con dos entradas distintas y columnas reordenadas. Se verificó el rechazo de una columna faltante. En el servicio local existente se probaron `/api/health` y dos peticiones a `/api/predict` con entradas diferentes. |
| Implementado sin prueba de ejecución en Desktop | Consultas M, medidas DAX, filtros, navegación y visuales dentro del lienzo. El MCP encontró cero instancias locales de Desktop o Analysis Services. |
| Pendiente | Abrir el PBIP en Desktop, refrescar y comprobar el renderizado, los filtros y los botones. No hubo despliegue externo. |
