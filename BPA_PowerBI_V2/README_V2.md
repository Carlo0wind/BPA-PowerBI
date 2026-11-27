# BPA Power BI V2 — AgriDecide

Proyecto independiente creado sin modificar el proyecto Power BI original.

- Archivo: `powerbi/BPA_AgriDecision.pbip`
- Modelo: `powerbi/BPA_AgriDecision.SemanticModel`
- Reporte: `powerbi/BPA_AgriDecision.Report`
- Páginas principales: 6; Comparación es 05 y Decisión es 06.
- Sistema de diseño: `docs/design_system.md` (tokens, tipografía Segoe UI, retícula, componentes)
- Tema: `StaticResources/RegisteredResources/agri_decision_theme.json`
- Lectura ejecutiva: pregunta de negocio → KPIs → gráficos con título-conclusión → Mensaje clave
- Tablas resumen `Exec_*`: cifras fijas verificadas en `Outputs/*.csv`, con etiquetas en español
- Simulador: resultados agregados de `Outputs/scenario_predictions.csv` (supuestos hipotéticos)

## 01 | Panorama · exploración (EDA)

`build_panorama_eda.py` sustituye el mensaje clave y la advertencia de Panorama
por la estrategia del EDA (integración → limpieza → exploración → correlación →
selección Spearman |ρ| ≥ 0.70, 15 variables) y tres gráficos calculados desde
`../Outputs/df_eda.csv`: registros por agrupación, distribución de la producción
por orden de magnitud y área cosechada vs. producción por cultivo (ejes log).
Tablas `Exec_EDA_Grupo`, `Exec_EDA_Rango` y `Exec_EDA_Cultivo`; es idempotente.

## 05 | Comparación

Fuente independiente: `../Outputs/comparison_experiments.csv`, extraída de la
salida completa compartida del notebook V2 (huella SHA256 y precisión en `Fuente`).
No se mezcla con `model_candidates.csv`, que corresponde a otra ejecución.
El parámetro `pRutaProyecto` sigue apuntando a la raíz del repositorio.

- 18 configuraciones intentadas: 17 con R²/RMSE publicados y 1 fallo sin métricas.
  La fila de KPIs lee la selección: **17 evaluados − 11 inválidos = 6 válidos**
  (R² dentro de [0.78, 0.95], criterio del notebook) → mejor R² → elegido.
- Ganador: Árbol de Decisión **base**, profundidad 10; R² 0.9066,
  RMSE 11,681,647.98 t. El rango del notebook no es la meta empresarial 0.80.
- Contrastación: tabla de los 17 modelos en el orden del notebook (R², RMSE y
  estado Válido/Inválido coloreado). Los R² extremos se muestran en notación
  científica; no se recortan.
- Los 6 válidos: barras base vs. optimizado por familia para R² (meta 0.80)
  y RMSE en Mt. Tuning: Árbol ΔR² −0.0381, Random Forest −0.0422, XGBoost +0.0118.
- Vista secundaria `comp_detail` (botón «Ver heatmap y detalle»): segmentadores,
  heatmap modelo × transformación (máximo R² o mínimo RMSE por celda; «No
  evaluado» y «Fallo sin métricas» son distintos), tabla con parámetros y
  límites de generalización. Ya no hay bookmarks.
- No se publicaron MAE, WAPE, resultados por fold, R² Train ni los mejores
  hiperparámetros del tuning en esta salida. No se reconstruyen a partir de
  predicciones reentrenadas ni de otra corrida.
- Protocolo: hold-out aleatorio 20%, seed 42; tuning con KFold mezclado de
  5 folds y 10 candidatos por búsqueda. **No es validación temporal**.
  La selección de variables anterior al split puede introducir optimismo.
  El uso antes de cosecha no está demostrado.

Para regenerar solo esta página, tablas nuevas y navegación, desde la raíz:

```powershell
python build_comparison_page.py
python build_panorama_eda.py
python -m unittest test_comparison_page
powerbi-report-author validate BPA_PowerBI_V2\powerbi\BPA_AgriDecision.Report --no-schema
```

Guarda cualquier edición de Desktop antes de regenerar. Aplica los cambios
externos/reabre el PBIP y actualiza las tablas nuevas. El generador general
`create_powerbi_v2.py` también incorpora Comparación cuando existe su CSV.
Ese generador reconstruye V2 completo; no usarlo para conservar ajustes manuales.
