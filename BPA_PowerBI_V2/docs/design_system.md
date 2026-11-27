# Sistema de diseño · AgriDecide (Power BI V2)

Guía de estilo aplicada a las seis páginas de `BPA_AgriDecision.pbip`. El generador
`create_powerbi_v2.py` aplica estos tokens y el tema `agri_decision_theme.json` los
replica para cualquier visual nuevo que se agregue desde Power BI Desktop.

## 1. Principios

1. **Una pregunta por página.** El título de la página es la pregunta de negocio y todo el contenido la responde.
2. **El gráfico responde, el texto confirma.** Recorrido: KPI → gráficos con título-conclusión → Mensaje clave (una frase) → una sola advertencia.
3. **Pocas palabras, para público no técnico.** Lenguaje cotidiano («error típico», «variación típica»); los términos técnicos solo entre paréntesis.
4. **Cifra con contexto.** Ningún número aparece solo: se acompaña de unidad o periodo en máximo cinco palabras.
5. **Color con significado (semáforo).** El rojo solo se usa para caídas, riesgo y alertas; el ámbar, para supuestos y límites.
6. **Honestidad analítica.** Se distingue dato real, métrica de validación (hold-out) y escenario hipotético.
7. **Un título nunca contradice lo que se ve.** Los títulos y mensajes describen el total de los 6 países (2002–2024); por eso el reporte no tiene filtros de País ni Año y el alcance se declara fijo en el encabezado. Si se agrega un filtro, los títulos de los gráficos afectados deben pasar a ser descriptivos (no conclusiones).

## 2. Color

| Token | Hex | Uso |
|---|---|---|
| Primary | `#153E35` | Riel de navegación, serie «real», panel de decisión |
| Accent | `#32845B` | Página activa, alzas, valores buenos del semáforo |
| Mint | `#B3CEB5` | Texto secundario sobre fondo oscuro |
| Canvas | `#F4F7F5` | Fondo de página |
| Surface | `#FFFFFF` | Tarjetas y gráficos |
| Text | `#17342D` | Títulos y cifras |
| Body | `#33493F` | Texto del panel de decisión |
| Muted | `#64776E` | Etiquetas, subtítulos, fuentes |
| Border | `#DFE7E3` | Bordes de tarjetas |
| Warning | `#D9A441` | Serie «predicha», chip «Tener en cuenta», valor medio del semáforo |
| Risk | `#C65353` | Caídas, riesgo, resultados contraintuitivos |
| Slate | `#2B5B84` | Serie de apoyo (productividad, concentración) |

Orden de colores de datos del tema: Primary, Warning, Accent, Slate, Risk, Mint.
Así, en cualquier gráfico de dos series, la primera (real) es verde bosque y la segunda (predicha o tendencia) es ámbar.

## 3. Tipografía

Familia única: **Segoe UI**, siempre declarada como pila completa con respaldo `sans-serif`
(por ejemplo `'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif`).
Esto evita que Power BI caiga a una fuente serif (Times New Roman) cuando un nombre de fuente no se reconoce.

| Rol | Peso | Tamaño |
|---|---|---|
| Título de página (pregunta de negocio) | Segoe UI Bold | 22 pt |
| Antetítulo (número · sección) | Segoe UI Semibold, mayúsculas | 8.5 pt |
| Etiqueta KPI | Segoe UI Semibold, mayúsculas | 8.5 pt |
| Valor KPI | Segoe UI Semibold | 20–22 pt |
| Nota KPI | Segoe UI | 8.5 pt |
| Título de gráfico (conclusión) | Segoe UI Semibold | 12 pt |
| Subtítulo de gráfico (qué se mide) | Segoe UI | 9 pt |
| Etiquetas de datos | Segoe UI | 10–11 pt |
| Mensaje clave | Segoe UI Semibold | 15 pt |
| Línea de apoyo del mensaje | Segoe UI | 10 pt |
| Chip «Tener en cuenta» | Segoe UI | 10 pt |
| Ejes y leyendas | Segoe UI | 9 pt |
| Línea de fuente | Segoe UI | 7.5 pt |

## 4. Retícula (lienzo 1280 × 720)

- Riel de navegación: 0–92 px. Encabezado: 0–92 px de alto.
- Área de contenido: x = 112 a 1260 (márgenes de 20 px a cada lado), medianil de 16 px.
- Filas: KPI y = 108 (alto 84) · gráficos y = 208 (alto 372) · mensaje clave y = 596 (alto 96) · fuente y = 698.
- KPI en 3 o 4 columnas; gráficos en 2 o 3 columnas; mensaje clave a todo el ancho menos el chip (300 px).

## 5. Componentes

| Componente | Descripción |
|---|---|
| Riel de navegación | Fondo Primary, cinco botones numerados; el activo en Accent |
| Encabezado | Antetítulo (número · sección) + pregunta de negocio; a la derecha, etiqueta fija «ALCANCE · 6 países · 2002–2024» |
| Tarjeta KPI dinámica | Visual de tarjeta con barra lateral de color; solo responde al clic sobre un gráfico (p. ej., un año) |
| Tarjeta de cifra fija | Etiqueta + valor grande + nota de máximo cinco palabras; calculada en `Outputs/*.csv` |
| Tarjeta de gráfico | Fondo blanco, radio 8 px; **el título es la conclusión** y el subtítulo dice qué se mide |
| Gráfico semáforo | Barras con etiquetas de datos y color por valor (verde → ámbar → rojo); sin eje de valores |
| Mensaje clave | Banda Primary a todo el ancho: «MENSAJE CLAVE» + una frase (≤ 80 caracteres) + una línea de apoyo |
| Chip «Tener en cuenta» | Recuadro ámbar a la derecha del mensaje: la única advertencia de la página (≤ 2 líneas) |
| Panel de decisión | Página 5: tres pasos numerados (Qué · Dónde · Cuándo ampliar) y una línea «No usar para» |
| Línea de fuente | Origen y periodo en una línea |

## 6. Redacción

- Título de gráfico: la respuesta, no el nombre de la métrica («Brasil + EE. UU. = 87% del total», no «Producción por país»).
- Mensaje clave: qué significa para el negocio, en una frase; sin viñetas.
- Advertencia: una sola por página, en el chip «Tener en cuenta».
- Términos técnicos traducidos: R² → «acierto global», WAPE → «error típico», CV → «variación típica».
- Formato numérico: separador de miles «,» y decimal «.»; «Mt» = millones de toneladas.

## 7. Trazabilidad de cifras

| Página | Cifra | Origen |
|---|---|---|
| Panorama | Participación por país, productividad | `Outputs/country_summary.csv` |
| Panorama | Totales 2002/2024, crecimiento compuesto, peor y mejor año | `Outputs/annual_country_production.csv` |
| Panorama | Participación de caña, maíz y soya | `Outputs/df_consolidado_limpiado.csv` |
| Panorama | EDA: registros por agrupación, rangos de producción, área vs. producción | `Outputs/df_eda.csv` (`build_panorama_eda.py`) |
| Riesgo | CV ponderado por país, segmentos volátiles, caídas | `Outputs/production_risk.csv`, `Outputs/annual_country_production.csv` |
| Factores | ρ de Spearman | `Outputs/correlations_spearman.csv` |
| Factores | Importancia de variables | `Outputs/feature_importance.csv` |
| Modelo | R², RMSE, MAE, WAPE hold-out | `Outputs/model_metrics.csv` |
| Modelo | WAPE por país, cobertura ±20 %, concentración del error | `Outputs/predictions.csv` (Conjunto_Seleccion = Validacion) |
| Decisión | Resultados agregados por escenario y por país | `Outputs/scenario_predictions.csv` |

Las cifras fijas de los gráficos semáforo se guardan en tablas `Exec_*` del modelo de V2
(`Exec_Pais`, `Exec_Cultivo`, `Exec_Factor_Peso`, `Exec_Factor_Relacion`, `Exec_Escenario`),
definidas en `EXEC_TABLES` de `create_powerbi_v2.py` con su archivo de origen comentado.

## 8. Comparación (05) y transición a Decisión (06)

`build_comparison_page.py` agrega la página competitiva sin reconstruir las demás.
Conserva los tokens verdes, tipografía y lienzo 1280 × 720. La fila de KPIs se
lee como la selección (17 − 11 = 6 válidos → mejor R² → elegido), seguida de la
contrastación de los 17 modelos y las barras base vs. optimizado de los 6 válidos.
Heatmap, parámetros y límites de generalización van en la vista `comp_detail`.
La identificación del ganador no cambia con filtros de exploración.

La tabla `Fact_Comparacion` usa exclusivamente `Outputs/comparison_experiments.csv`
(salida maestra compartida del notebook, con su huella y precisión), no las métricas
de otra ejecución local. Su grano es una configuración intentada: 18 intentos,
17 resultados y un fallo sin métricas. Los folds e iteraciones no son modelos.
Los KPIs calculan los conteos desde esa fuente, sin constantes DAX.

Las celdas agregan máximo R² o mínimo RMSE, nunca combinaciones inventadas.
Los extremos se presentan en notación científica cuando es necesario; no se
eliminan. R² es variación explicada, **no porcentaje de acierto**. MAE/WAPE y
estabilidad por fold no se muestran como valores si no fueron publicados.
