# Entregables ejecutivos verificables

## Resumen ejecutivo

- Cobertura real del proyecto: 10,185 registros, 6 países, 23 años (2002–2024), 92 cultivos y 10 grupos.
- Países presentes: Brazil, Colombia, Ecuador, Mexico, Peru, United States of America.
- Esta ejecución no coincide con el universo preliminar de cinco países: el dataset limpio incluye Brasil y Estados Unidos, mientras el texto maestro enumeraba Perú, Ecuador, Colombia, México y Estados Unidos. Se utiliza el dataset como fuente de verdad.
- Producción acumulada visible en el dataset limpio: 42,315.13 millones de toneladas.
- Área cosechada acumulada: 4,530,155,330 ha.
- Productividad ponderada acumulada: 9.341 t/ha.
- Mayor volumen histórico acumulado por país: Brazil con 21,427.70 millones de toneladas.
- Mayor volumen acumulado por grupo: Others.

## Desempeño predictivo

- Modelo seleccionado: DecisionTreeRegressor (Arbol de Decision).
- Parámetros: {'model_type': 'decision_tree', 'max_depth': 10}.
- Conjunto: hold-out de selección, 2,037 registros.
- R²: 0.9066.
- RMSE: 11,681,648 t.
- MAE: 1,224,389 t.
- WAPE: 29.33%.
- Cumple R² ≥ 0.80: Sí.
- Las predicciones de entrenamiento son in-sample; el modelo final se reentrenó con el 100% de los datos. La métrica honesta disponible es el hold-out.
- No hay baseline comparativo ni MAE/RMSE de referencia calculados en los artefactos disponibles.

## Factores predictivos

Spearman fue el método seleccionado por el notebook. Importancia disponible para el modelo ganador:

- 1. Monoammonium phosphate (MAP): 0.4305
- 2. Insecticides: 0.2373
- 3. Area Cosechada (ha): 0.2363
- 4. Potassium sulphate (sulphate of potash) (SOP): 0.0512
- 5. Diammonium phosphate (DAP): 0.0130
- 6. Urea: 0.0111
- 7. Herbicides: 0.0099
- 8. Ammonium nitrate (AN): 0.0060
- 9. Fungicides and Bactericides: 0.0018
- 10. Potassium chloride (muriate of potash) (MOP): 0.0013
- 11. Superphosphates above 35%: 0.0013
- 12. Ammonium sulphate: 0.0005

Importante: estas salidas representan asociación/importancia predictiva, no causalidad. Los insumos fueron estimados proporcionalmente al área cosechada.

## Riesgo operativo

Los indicadores CV y mayor caída se exportaron por país y agrupación. Son volatilidad histórica, no pérdidas observadas ni riesgos financieros de una empresa.

## Simulador

Se generó una cuadrícula precalculada para el año 2024 con escenarios Base, Restricción (-10% área e insumos), Optimización (+5%) y Favorable (+10%). Son supuestos explícitos para demostración; no representan pronósticos comerciales ni recomendaciones agronómicas.

Variables excluidas: temperatura nacional, área total y rendimiento derivado. La superficie se usa como entrada real del modelo, pero puede no estar disponible antes de la cosecha.

## Limitaciones pendientes

- Validación cronológica fuera de muestra no comprobada en el artefacto actual.
- No comparar MAE/RMSE contra baseline de último año ni regresión simple.
- No declarar intervalos predictivos calibrados.
- No vincular capacidad, compromisos, costos o ROI internos.
- Verificar si el modelo seleccionado permanece estable al reentrenar con datos nuevos.
- El universo real difiere de la descripción preliminar del brief.

## Archivos reales generados

- `Outputs/country_summary.csv`
- `Outputs/annual_country_production.csv`
- `Outputs/production_risk.csv`
- `Outputs/correlations_spearman.csv`
- `Outputs/scenario_predictions.csv`
