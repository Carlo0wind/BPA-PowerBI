# Power BI - modelo, medidas DAX y diseño

Fuentes: `outputs/predictions.csv`, `outputs/model_metrics.csv`, `outputs/model_candidates.csv`.

## 1. Esquema estrella

```mermaid
erDiagram
    Dim_Pais ||--o{ Fact_Prediccion : Pais
    Dim_Cultivo ||--o{ Fact_Prediccion : Cultivo
    Dim_Anio ||--o{ Fact_Prediccion : Anio
    Dim_Ejecucion ||--o{ Fact_Prediccion : Fecha_Ejecucion
    Dim_Ejecucion ||--o{ Metricas_Modelo : Fecha_Ejecucion
    Dim_Ejecucion ||--o{ Candidatos_Modelo : Fecha_Ejecucion
```

| Tabla | Origen (Power Query) | Granularidad / columnas |
|---|---|---|
| `Fact_Prediccion` | `predictions.csv` | País-Año-Cultivo: Pais, Anio, Cultivo, Produccion_Real_t, Produccion_Predicha_t, Error_t, Error_Abs_t, Error_Pct, Conjunto_Seleccion, Fecha_Ejecucion |
| `Dim_Pais` | Referencia a la fact, quitar columnas salvo `Pais`, quitar duplicados | Pais |
| `Dim_Cultivo` | Idem con `Cultivo`, `Grupo` (cada cultivo pertenece a un único grupo) | Cultivo, Grupo |
| `Dim_Anio` | Lista 2002-2024 (o `List.Numbers`) | Anio, Decada |
| `Dim_Ejecucion` | Valores únicos de `Fecha_Ejecucion` (tipo fecha/hora) | Fecha_Ejecucion |
| `Metricas_Modelo`, `Candidatos_Modelo` | `model_metrics.csv`, `model_candidates.csv` | Una fila por ejecución/conjunto/candidato |

Relaciones: 1:* de cada dimensión a la fact, filtro unidireccional. `Fecha_Ejecucion` debe tipificarse igual en todas las tablas. Para acumular histórico de ejecuciones ver la sección 6.

Power Query: `Error_Pct` ya está en puntos porcentuales; `Fecha_Ejecucion` -> `DateTime.FromText`.

## 2. Medidas DAX

```DAX
Produccion Real (t)      = SUM ( Fact_Prediccion[Produccion_Real_t] )
Produccion Predicha (t)  = SUM ( Fact_Prediccion[Produccion_Predicha_t] )
Error (t)                = [Produccion Predicha (t)] - [Produccion Real (t)]
Error Absoluto (t)       = SUM ( Fact_Prediccion[Error_Abs_t] )
Error %                  = DIVIDE ( [Error (t)], [Produccion Real (t)] )
WAPE                     = DIVIDE ( [Error Absoluto (t)], [Produccion Real (t)] )
Precision (1-WAPE)       = 1 - [WAPE]
MAE (t)                  = AVERAGE ( Fact_Prediccion[Error_Abs_t] )
RMSE (t)                 = SQRT ( DIVIDE ( SUMX ( Fact_Prediccion, Fact_Prediccion[Error_t] ^ 2 ), COUNTROWS ( Fact_Prediccion ) ) )
R2 =
VAR Media = AVERAGE ( Fact_Prediccion[Produccion_Real_t] )
VAR SSres = SUMX ( Fact_Prediccion, ( Fact_Prediccion[Produccion_Real_t] - Fact_Prediccion[Produccion_Predicha_t] ) ^ 2 )
VAR SStot = SUMX ( Fact_Prediccion, ( Fact_Prediccion[Produccion_Real_t] - Media ) ^ 2 )
RETURN 1 - DIVIDE ( SSres, SStot )

Registros                = COUNTROWS ( Fact_Prediccion )
Registros Validacion     = CALCULATE ( [Registros], Fact_Prediccion[Conjunto_Seleccion] = "Validacion" )
WAPE Validacion          = CALCULATE ( [WAPE], Fact_Prediccion[Conjunto_Seleccion] = "Validacion" )
R2 Validacion (holdout)  = CALCULATE ( MAX ( Metricas_Modelo[R2] ), Metricas_Modelo[Conjunto] = "Validacion_holdout_seleccion" )
Registros con Real > 0   = CALCULATE ( [Registros], Fact_Prediccion[Error_Pct] <> BLANK () )
% Registros +-20%        =
DIVIDE (
    CALCULATE ( [Registros], FILTER ( Fact_Prediccion, NOT ISBLANK ( Fact_Prediccion[Error_Pct] ) && ABS ( Fact_Prediccion[Error_Pct] ) <= 20 ) ),
    [Registros con Real > 0]
)
% Sobreestimacion         = DIVIDE ( CALCULATE ( [Registros], Fact_Prediccion[Error_t] > 0 ), [Registros] )
Ultima Ejecucion         = MAX ( Fact_Prediccion[Fecha_Ejecucion] )
Modelo Vigente           = CALCULATE ( SELECTEDVALUE ( Metricas_Modelo[Modelo] ), LASTDATE ( Metricas_Modelo[Fecha_Ejecucion] ) )
```

Variación interanual (requiere `Dim_Anio` relacionada):

```DAX
Produccion Real YoY % =
VAR AnioActual = MAX ( Dim_Anio[Anio] )
VAR Previo = CALCULATE ( [Produccion Real (t)], ALL ( Dim_Anio ), Dim_Anio[Anio] = AnioActual - 1 )
RETURN DIVIDE ( [Produccion Real (t)] - Previo, Previo )
```

Formato: toneladas en `#,0`; porcentajes con formato `0.0%` (las medidas son proporciones; la columna `Error_Pct` ya viene x100, no usarla para agregar).

## 3. KPIs

| KPI | Medida | Lectura |
|---|---|---|
| Producción real / predicha | `Produccion Real (t)`, `Produccion Predicha (t)` | Volumen |
| Sesgo | `Error %` | + sobreestima, - subestima |
| Precisión | `Precision (1-WAPE)` | Calidad global (WAPE es robusto a ceros) |
| R² validación | `R2 Validacion (holdout)` | Métrica honesta del modelo |
| Cobertura +-20 % | `% Registros +-20%` | Utilidad práctica |
| Frescura | `Ultima Ejecucion` | Control de actualización |

## 4. Páginas recomendadas

1. **Resumen ejecutivo**: tarjetas (Real, Predicha, Error %, Precisión, R² validación, Última ejecución), líneas Real vs Predicha por año, barras por Grupo, mapa/barras por País.
2. **Real vs Predicho**: dispersión Real (X) vs Predicha (Y) por cultivo (con línea y = x), tabla detallada con formato condicional por `Error_Pct`.
3. **Análisis de error**: top 10 cultivos / países con mayor `Error Absoluto (t)`, histograma de `Error_Pct` (agrupado), WAPE por Grupo y Año (matriz con mapa de calor).
4. **Calidad del modelo**: `Metricas_Modelo` (hold-out vs completo), barras de R² por candidato (`Candidatos_Modelo`, resaltar `Seleccionado`), nota: el R² completo es in-sample.
5. **Detalle por cultivo/país** (drill-through desde las páginas 1-3): serie anual Real vs Predicha y tabla.

## 5. Diseño ejecutivo, filtros y segmentadores

- Lienzo 16:9, cabecera con título y `Ultima Ejecucion`; paleta de 3 colores (Real = azul oscuro, Predicha = naranja, Error = gris/rojo); fondo claro; tarjetas arriba, visuales de detalle debajo; máximo 6-7 visuales por página.
- Segmentadores sincronizados entre páginas: `Dim_Anio[Anio]` (rango), `Dim_Pais[Pais]` (lista), `Dim_Cultivo[Grupo]` (mosaico), `Dim_Cultivo[Cultivo]` (desplegable con búsqueda), `Fact_Prediccion[Conjunto_Seleccion]` (botones: Validación / Entrenamiento).
- Por defecto dejar `Conjunto_Seleccion = Validacion` en las páginas de calidad del modelo para evitar interpretar métricas in-sample.
- Filtro a nivel de informe: `Fecha_Ejecucion` = última ejecución (Top N = 1 por fecha) si se acumula histórico.
- Tooltips con Real, Predicha, Error t y Error %; marcadores de ayuda sobre la definición de WAPE y R².

## 6. Histórico de ejecuciones (opcional)

`train.py` sobrescribe los CSV de `outputs/`. Para comparar ejecuciones, copiar `predictions.csv` y `model_metrics.csv` a una carpeta `historico/` con la fecha en el nombre al finalizar el entrenamiento y usar en Power BI el conector "Carpeta" (combinar archivos); `Fecha_Ejecucion` ya viene en cada fila.
