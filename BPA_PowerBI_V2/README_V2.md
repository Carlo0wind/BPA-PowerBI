# AgriDecide · BPA Power BI

Abre [BPA_AgriDecision.pbip](powerbi/BPA_AgriDecision.pbip) en Power BI Desktop. El reporte tiene tres páginas visibles.

| Página | Pregunta y contenido |
|---|---|
| **Resumen** | ¿Qué factores se asocian a la producción? Volumen, área, rendimiento, evolución y concentración. Los filtros de país, año y agrupación aplican al histórico. Spearman conserva el histórico completo. |
| **Modelo** | ¿Qué modelo estima mejor? Compara los 18 intentos de Notebook V2, el ajuste de hiperparámetros y las estimaciones del hold-out aleatorio. |
| **Decisión** | ¿Cómo usamos la estimación para decidir? Contrasta la campaña real con la base estimada y tres alternativas de área e insumos. Incluye prioridades de capacidad y acciones de validación. |

## Configurar y actualizar

1. Para una copia nueva o movida, ejecuta lo siguiente desde la raíz de esta carpeta. El comando apunta el parámetro Power Query `pRutaProyecto` a la ubicación real de V2. También se puede ajustar ese parámetro en **Transformar datos → Administrar parámetros**.

   ```powershell
   python prepare_powerbi.py
   ```

2. Abre el PBIP y, en Power BI Desktop, selecciona **Actualizar**. Si estaba abierto mientras cambiaste los archivos, vuelve a abrirlo. Los CSV de importación están en `Outputs/`.
3. Comprueba las tres páginas, los botones del riel y los filtros. En **Modelo**, **Parámetros y detalle** abre una página de soporte que contiene los nombres completos, parámetros y un mapa de calor con tooltip.

La configuración usa una ruta absoluta por instalación porque Power Query necesita la ubicación de los archivos. No requiere una carpeta de OneDrive ni una letra de unidad específica. La sesión de verificación tuvo acceso a TMDL vía MCP y no detectó una instancia de Desktop para ejecutar el refresco.

## Reproducir exportaciones

Usa Python 3.14 y las dependencias de [requirements.txt](requirements.txt). Las versiones de pandas, scikit-learn y XGBoost coinciden con los metadatos del modelo persistido.

```powershell
python -m pip install -r requirements.txt
python prepare_powerbi.py --notebook ../BPA-TF-G1-Notebook_v2.ipynb --scenarios
```

- `--notebook` extrae la tabla de métricas y el fallo íntegros de la salida guardada de Notebook V2, con huella SHA-256. El notebook adjunto anterior corresponde a otra ejecución y eligió XGBoost.
- `--scenarios` llama al modelo persistido, guarda `Outputs/powerbi_scenarios.csv` y conserva el histórico y el CSV previo de escenarios. Cada fila identifica país, cultivo, campaña, supuesto, fecha, nombre y huella del modelo.
- Para reconstruir el procesamiento desde los seis CSV crudos, el proyecto busca primero `data/raw` y luego la carpeta del proyecto padre. Configura `BPA_DATA_DIR` si has guardado los CSV en otra ubicación. Las rutas relativas se resuelven desde esta carpeta. El notebook local sin salidas, `../BPA-TF-G1-Notebook_v2_local.ipynb`, se ejecuta desde el proyecto padre. Para los resultados publicados usa Notebook V2 con salidas.
- El reporte listo para abrir usa los artefactos guardados. `python train.py` vuelve a entrenar y actualiza el modelo y los CSV de evaluación. `python train.py --skip-preprocessing` usa los datos de regresión ya preparados. Si decides entrenar de nuevo, conserva una copia de los resultados vigentes y contrasta la nueva ejecución antes de sustituir las métricas de Notebook V2.

## Inferir con entradas nuevas

El CSV de entrada debe contener los encabezados de las 12 características del modelo y una fila por caso, con valores numéricos finitos en la escala del dataset de regresión. Usa los encabezados de `Outputs/df_consolidado_regresion.csv`, excluyendo `Produccion (t)`.

```powershell
python predict.py --features ruta/entradas.csv --output ruta/estimaciones.csv
```

El comando valida las columnas, aplica el orden del modelo y marca entradas fuera de rango. Con el artefacto vigente, `python predict.py` genera `Outputs/predictions_refit.csv` y conserva `Outputs/predictions.csv`, que contiene las predicciones de validación publicadas.

La interfaz existente del proyecto padre se puede iniciar allí con `python app_prod.py` y abrir en `http://127.0.0.1:8501` mientras el servicio esté activo. Power BI consume exportaciones CSV y la interfaz hace inferencia local. Consulta la [auditoría técnica y la tabla de modelos](docs/powerbi.md) para ver resultados, dependencias y pruebas.
# Ejecutar AgroPredict en Streamlit

La navegación local incluye Inicio, Simulador, Comparar escenarios, Historial e Información del modelo. El simulador organiza la campaña, el área y los insumos por tipo. El resultado aparece al lado del formulario en escritorio y debajo en pantallas estrechas. Los cambios de interfaz conservan las predicciones y exportaciones originales del modelo persistido.

Desde esta carpeta, en PowerShell y con Python 3.14:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8517
```

Abre http://127.0.0.1:8517. Selecciona país, campaña, grupo y cultivo, revisa los valores y pulsa **Estimar producción**. Para un ingreso manual, completa los doce campos en las unidades indicadas. **Comparar esta base** permite ajustar una o varias variables y calcular tres alternativas. **Guardar comparación** conserva la base y las tres alternativas con un identificador común. El historial permite filtrar, recuperar una copia y descargar las filas seleccionadas.

La aplicación está preparada para un usuario en el equipo local. Las decisiones confirmadas quedan en `data/exports/history.sqlite` y se exportan a `data/exports/scenarios.csv`. Conserva ambos archivos al trasladar el historial. El CSV incluido contiene el caso documentado de cebada en Brasil. Para actualizarlo en Power BI Desktop, abre `powerbi/BPA_AgriDecision.pbip`, verifica que `pRutaProyecto` apunta a esta carpeta y selecciona **Inicio → Actualizar**. La tabla **Escenarios_Streamlit** conserva una fila por escenario. Filtra por `comparison_id` para consultar un ejercicio y por `scenario_id` para consultar una estimación. Sumar las alternativas de una comparación contaría varias veces la misma campaña. La página Decisión sigue usando su comparación de campaña completa.

Para regenerar los dos archivos JSON del contrato a partir del modelo guardado y el notebook V2 del directorio superior, ejecuta `.\.venv\Scripts\python.exe export_contract.py`. Para repetir las pruebas, instala `pytest` en el entorno y ejecuta `.\.venv\Scripts\python.exe -m pytest -q test_agro_scenarios.py`. La reproducción del entrenamiento offline se describe en el apartado de entrenamiento de este README.

Consulta el [texto del apartado 5.2 y el caso reproducible](docs/streamlit_5_2.md).

