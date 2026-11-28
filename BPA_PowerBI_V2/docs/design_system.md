# Sistema de diseño · AgriDecide

El reporte conserva el tema `agri_decision_theme.json`, Segoe UI, el riel lateral y el lienzo de 1280 × 720. Las páginas visibles siguen el recorrido **Resumen → Modelo → Decisión**.

## Color y tipografía

| Token | Hex | Uso |
|---|---|---|
| Primary | `#153E35` | Riel de navegación, serie principal, panel de cierre |
| Accent | `#32845B` | Página activa, ganador de la comparación, puntos de validación |
| Mint | `#B3CEB5` | Texto secundario sobre fondo oscuro, fondo del ganador |
| Canvas | `#F4F7F5` | Fondo de página |
| Surface | `#FFFFFF` | Tarjetas, gráficos y filas de comparación |
| Text | `#17342D` | Títulos y cifras |
| Body | `#33493F` | Texto secundario |
| Muted | `#64776E` | Etiquetas, referencia y=x, comparación |
| Border | `#DFE7E3` | Bordes de tarjetas |
| Warning | `#D9A441` | Supuestos y límites |
| Risk | `#C65353` | Alertas |
| Slate | `#2B5B84` | Series auxiliares |

Usa Segoe UI Bold de 22 pt para las preguntas de página. Los títulos de visuales usan Segoe UI Semibold de 12 pt. Las unidades aparecen en las etiquetas y tooltips. La referencia y=x usa gris y se identifica en el subtítulo.

## Retícula y navegación

El riel ocupa los primeros 92 px. El contenido empieza en x = 112 px y termina en x = 1260 px. La cabecera tiene 92 px de alto. Las cuatro tarjetas de cada página usan columnas de 275 px con separación de 16 px. Cada página tiene un visual dominante y una banda de cierre.

| Página | Composición |
|---|---|
| Resumen | Filtros locales de país, año y agrupación. Línea histórica protagonista, participación por país y correlación global con signo. |
| Modelo | Comparación protagonista con todas las variantes. Los paneles de ajuste y dispersión usan el mismo protocolo de validación. Solo el ganador recibe el color de acento en la matriz. |
| Decisión | Filtros locales de país y agrupación. Ranking de volumen base, escenarios históricos y acciones de planificación, priorización y validación. |

El botón **Parámetros y detalle** abre el detalle oculto de Modelo y su tooltip. Ambos quedan fuera del riel. Los títulos de gráficos filtrables son preguntas o descripciones, por lo que siguen siendo válidos al cambiar la selección. Las métricas del modelo se expresan como R² decimal y RMSE en toneladas o millones de toneladas. Las fuentes y el alcance están documentados en [Auditoría y entrega](powerbi.md).
