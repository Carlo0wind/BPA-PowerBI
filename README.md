# BPA - Predicción de producción agrícola (t) + Dashboard Ejecutivo Power BI

Pipeline reproducible de Machine Learning ejecutable desde VS Code —derivado de `BPA-TF-G1-Notebook_v2.ipynb` sin alterar la lógica de limpieza, feature engineering ni selección de modelos— integrado con un proyecto **Power BI Project (PBIP / TMDL / PBIR)** de 6 páginas ejecutivas + tooltip + drill-through preparado para edición colaborativa con **GitHub Copilot en VS Code + Power BI Desktop**.

## Estructura del repositorio

```text
BPA/
├── config.py                           # Rutas relativas y parámetros del modelo
├── bpa_pipeline.py                     # Funciones, transformadores y modelos extraídos del notebook (sin Colab)
├── train.py                            # Limpieza + selección ML + model.joblib + métricas + predicciones + feature importance
├── predict.py                          # Regenera outputs/predictions.csv usando el modelo guardado
├── build_powerbi_project.py            # Genera el proyecto PBIP completo (SemanticModel TMDL + Report PBIR)
├── build_powerbi_report.py             # Regenera únicamente la capa visual PBIR conservando el modelo semántico
├── BPA-TF-G1-Notebook_v2.ipynb         # Notebook original de Colab (intacto)
├── BPA-TF-G1-Notebook_v2_local.ipynb   # Copia ejecutable en local / VS Code (sin Colab)
├── requirements.txt                    # Dependencias Python
├── *.csv                               # 6 datasets de entrada (2000–2024)
├── models/
│   └── model.joblib                    # Modelo ganador serializado + metadatos
├── outputs/                            # predictions.csv, model_metrics.csv, model_candidates.csv, feature_importance.csv + intermedios
├── powerbi/
│   ├── BPA_Executive.pbip              # Archivo de proyecto Power BI Desktop (abrir este archivo)
│   ├── BPA_Executive.SemanticModel/    # Modelo estrella en TMDL (15 tablas, 50 medidas DAX, Field Parameter)
│   └── BPA_Executive.Report/           # Reporte en formato PBIR (6 páginas + tooltip + drill-through + tema + bookmarks)
├── Logs/                               # pipeline_run_log.txt y gráficos EDA en Plots/
└── docs/                               # Informe técnico (informe_tecnico.md) y guía Power BI (powerbi.md)
```

> En Windows `outputs/` y `Outputs/` son la misma carpeta; en Linux/macOS usar siempre `outputs/`.

---

## Prerrequisitos

### 1. Para ejecutar el pipeline ML y abrir el dashboard
- **Windows 10/11** (requerido para Power BI Desktop).
- **Python 3.11+** (probado en Python 3.14, pandas 3.1, scikit-learn 1.9, xgboost 3.4).
- **Git**.
- **Power BI Desktop** (versión reciente de Microsoft Store o instalador MSI) con soporte **PBIP / TMDL / PBIR**:
  - En Power BI Desktop: **Archivo → Opciones y configuración → Opciones → Características en versión preliminar** y activar:
    - *Opción de guardado de proyectos de Power BI (.pbip)*
    - *Almacenar informes con el formato de metadatos mejorado (PBIR)*
    - *Almacenar modelos semánticos con el formato TMDL*
  - Reiniciar Power BI Desktop tras activar estas opciones.

### 2. Para habilitar la edición colaborativa desde VS Code + GitHub Copilot
- **Visual Studio Code** con las extensiones **GitHub Copilot** y **GitHub Copilot Chat** (modo Agente habilitado).
- **Node.js 20 LTS o superior** (`node --version` ≥ 20).
- **Power BI Report Authoring CLI** (validación PBIR, metadatos de visuales, recarga en vivo y capturas desde Desktop):
  ```powershell
  npm install -g @microsoft/powerbi-report-authoring-cli@latest
  powerbi-report-author --version
  ```
  *(Si PowerShell bloquea `npm.ps1` por política de ejecución, usa `npm.cmd` y `powerbi-report-author.cmd`, o ejecuta `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)*
- **Plugin / Skills de Power BI para GitHub Copilot (`microsoft/skills-for-fabric`)** y **Power BI Modeling MCP**:
  - Instala el plugin `powerbi-authoring` (incluye las skills `semantic-model-authoring` y `powerbi-report-cli`, además del servidor MCP `@microsoft/powerbi-modeling-mcp`), o configura manualmente el servidor MCP en VS Code (`.vscode/mcp.json` o configuración de usuario de MCP):
    ```json
    {
      "servers": {
        "powerbi-modeling-mcp": {
          "type": "stdio",
          "command": "npx",
          "args": ["-y", "@microsoft/powerbi-modeling-mcp@latest", "--start"]
        }
      }
    }
    ```
  - **Aceptación de EULA:** la primera vez que Copilot conecte con el MCP de modelado te mostrará el enlace de la EULA de Microsoft (`https://go.microsoft.com/fwlink/?LinkId=2381247`) para que la revises y autorices su aceptación antes de editar el modelo semántico en vivo.
- *(Opcional)* **Desktop Commander MCP** si deseas permitir inspección de procesos o automatización complementaria en Windows.

---

## Instalación y ejecución desde cero

### 1. Clonar el repositorio y crear el entorno virtual
```powershell
git clone https://github.com/Carlo0wind/BPA-PowerBI.git
cd BPA-PowerBI

python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Los CSV de entrada se esperan en la raíz del proyecto (o en la carpeta definida en la variable de entorno `BPA_DATA_DIR`).

Para ejecutar el notebook en VS Code: `pip install ipykernel`, seleccionar el kernel `.venv` y abrir `BPA-TF-G1-Notebook_v2_local.ipynb` con la raíz del repositorio como directorio de trabajo.

### 2. Ejecutar el entrenamiento y generar los CSV para Power BI
```powershell
python train.py                          # flujo completo (~2.5 min)
python train.py --skip-preprocessing     # reutiliza outputs/df_consolidado_regresion.csv
python train.py --verbose                # imprime tablas por consola como en el notebook
```

Archivos generados:

| Archivo | Contenido |
|---|---|
| `models/model.joblib` | Modelo ganador + columnas de features + metadatos (versiones, fecha, índices de validación) |
| `outputs/predictions.csv` | Tabla final para Power BI (una fila por País, Año, Cultivo) |
| `outputs/model_metrics.csv` | R², RMSE (hold-out de selección) y R², RMSE, MAE, WAPE (dataset completo) |
| `outputs/model_candidates.csv` | R² y RMSE de los 17 candidatos evaluados y cuál se seleccionó |
| `outputs/feature_importance.csv` | Importancia de variables del modelo ganador para la página *05 \| Production Drivers* |
| `Logs/pipeline_run_log.txt`, `Logs/Plots/` | Log y gráficos EDA |

### Columnas de `predictions.csv`

`Pais, Anio, Cultivo, Grupo, Produccion_Real_t, Produccion_Predicha_t, Error_t, Error_Abs_t, Error_Pct, Conjunto_Seleccion, Fecha_Ejecucion`

- `Error_t = Predicha - Real`; `Error_Pct = Error_t / Real * 100` (vacío en las 40 filas donde Real = 0).
- `Conjunto_Seleccion`: `Validacion` = filas apartadas (20 %, `random_state=42`) para elegir el modelo; `Entrenamiento` = resto.
- Importante: igual que en el notebook, el modelo ganador se reentrena con el 100 % de los datos, por lo que las predicciones son *in-sample*. La métrica honesta es `Validacion_holdout_seleccion` en `model_metrics.csv`.

## App de predicción (Streamlit)

```bash
streamlit run app_streamlit.py
```

Abre en `http://localhost:8501` con el estilo AgriDecide (tema en `.streamlit/config.toml`). Requiere haber ejecutado `train.py` (usa `models/model.joblib` y los datasets de `outputs/`).

- **Predicción individual:** elige país, cultivo y año base; ajusta área e insumos y compara con lo real. Muestra la confiabilidad del país (WAPE de validación), alerta si un valor sale del rango histórico del cultivo y grafica la sensibilidad (−20 % a +20 %) para evidenciar la respuesta escalonada del árbol.
- **Predicción por lote:** sube un CSV con las 12 features (hay plantilla descargable); las filas inválidas se marcan sin detener el proceso.
- **Desempeño del modelo** y **Límites de uso.** El WAPE por país se calcula con una copia del modelo reentrenada sin el 20 % de validación, por lo que no depende de `predictions.csv`.

`app_prod.py` (API REST + UI HTML) sigue disponible sin cambios.

---

## Abrir y ejecutar el dashboard en Power BI Desktop

1. **Ajustar la ruta local de datos (`pRutaProyecto`):**
   - Si clonaste el repositorio en una carpeta distinta, actualiza el parámetro `pRutaProyecto` en `powerbi/BPA_Executive.SemanticModel/definition/expressions.tmdl` (o directamente desde **Power BI Desktop → Transformar datos → Editar parámetros → `pRutaProyecto`**) apuntando a la ruta absoluta de tu carpeta local del proyecto.
2. **Abrir el proyecto:**
   - Haz doble clic en `powerbi/BPA_Executive.pbip` (se abrirá en Power BI Desktop cargando el modelo TMDL y el reporte PBIR).
3. **Actualizar los datos:**
   - Pulsa **Actualizar** en Power BI Desktop (o pídele a Copilot que refresque el modelo vía MCP) para importar los CSV desde `outputs/`.
4. **Regenerar la capa visual o el proyecto completo desde Python (opcional):**
   ```powershell
   # Regenera SOLO el reporte visual (mantiene intacto el SemanticModel y sus 50 medidas)
   python build_powerbi_report.py

   # Valida el PBIR antes de recargar en Power BI Desktop
   powerbi-report-author validate powerbi\BPA_Executive.Report
   ```
   > `build_powerbi_project.py` recrea tanto el modelo base como el reporte desde cero (sobrescribe `powerbi/`). Si ya añadiste medidas o parámetros en vivo (como `Param_Metrica_Selector`), usa preferentemente `build_powerbi_report.py` para cambios de diseño visual.

---

## Cómo trabajar en edición colaborativa con GitHub Copilot + VS Code + Power BI Desktop

Este repositorio está preparado para iterar en vivo sobre el modelo semántico y el dashboard directamente desde el chat de **GitHub Copilot (Agent Mode)** en VS Code:

1. **Abre la carpeta del repositorio en VS Code** y activa el entorno `.venv`.
2. **Abre `powerbi/BPA_Executive.pbip` en Power BI Desktop** (mantenlo abierto y sin cambios pendientes de guardar; si editas algo manualmente en Desktop, pulsa **Ctrl + S** antes de pedirle cambios a Copilot).
3. **Pide cambios en lenguaje natural en GitHub Copilot Chat**, por ejemplo:
   - *Modelo semántico (vía Power BI Modeling MCP):* «Crea una medida DAX de margen YoY por grupo y valídala con una consulta DAX contra el modelo abierto», «Refresca el modelo en Power BI Desktop».
   - *Capa visual (vía PBIR + `powerbi-report-author`):* «Agrega una tarjeta de Volatilidad CV % en la página 01, valida el PBIR, recárgalo en Desktop y revisa las capturas».
4. **Ciclo automático que ejecuta Copilot:**
   1. Edita el modelo en vivo (MCP) o los archivos PBIR (`build_powerbi_report.py` / `visual.json`).
   2. Ejecuta `powerbi-report-author validate powerbi\BPA_Executive.Report` (0 errores).
   3. Comprueba el estado de Desktop (`--status`), recarga el reporte en vivo (`--reload`) y toma capturas de verificación de las páginas afectadas para revisar recortes, contrastes y alineación.
   4. Al aprobar el resultado, guarda en Power BI Desktop (**Ctrl + S**) y haz `git commit` / `git push` para versionar los cambios en GitHub (los archivos locales `.pbi/cache.abf` y `.pbi/localSettings.json` ya están excluidos en `.gitignore`).

---

## Actualización periódica de datos

1. Reemplazar los CSV de origen en la raíz por los nuevos (mismos nombres y estructura).
2. Ejecutar `python train.py` (reentrena y regenera `models/` y `outputs/`). Si solo quieres refrescar predicciones con el modelo actual: `python predict.py --rebuild`.
3. Abrir `powerbi/BPA_Executive.pbip` y pulsar **Actualizar** (o programar la actualización vía puerta de enlace de datos locales tras publicar en Microsoft Fabric / Power BI Service).
4. Revisar `outputs/model_candidates.csv`, ya que el modelo ganador puede variar si cambian los datos.

Ejecución programada en Windows (diaria 06:00):

```powershell
schtasks /Create /SC DAILY /ST 06:00 /TN "BPA_train" /TR "powershell -NoProfile -Command \"cd 'C:\ruta\BPA'; .venv\Scripts\python train.py\""
```

Más detalle técnico en [docs/informe_tecnico.md](docs/informe_tecnico.md) y arquitectura de dashboard en [docs/powerbi.md](docs/powerbi.md).
