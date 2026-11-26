"""
Lógica del notebook BPA-TF-G1-Notebook_v2 extraída tal cual a un módulo importable.

Cambios respecto al notebook (ninguno afecta a la lógica de negocio / matemática):
  - Sin google.colab / drive.mount; rutas provenientes de config.py.
  - Backend matplotlib 'Agg' (no bloquea la ejecución por consola).
  - display() sustituido por un helper compatible con scripts.
  - Los pipelines de las celdas finales se construyen en build_pipelines() en lugar de a nivel de módulo.
  - Imports no utilizados eliminados (statsmodels, KMeans, google.colab, ...).
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from scipy.stats import randint as sp_randInt, uniform as sp_randFloat
from scipy.stats import yeojohnson
from xgboost import XGBRegressor

from sklearn.base import BaseEstimator, TransformerMixin, RegressorMixin, clone
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score, mean_squared_error
from sklearn.model_selection import train_test_split, RandomizedSearchCV, KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.tree import DecisionTreeRegressor

import config

pd.set_option('display.float_format', lambda x: '%.4f' % x)

DEFAULT_LOG_PATH = config.LOG_PATH
DEFAULT_IMG_DIR = config.IMG_DIR


def display(obj):
    try:
        from IPython.display import display as _display
        _display(obj)
    except ImportError:
        print(obj)


# Helper Logger to handle output logging to file and optionally console
class LoggerWriter:
    def __init__(self, filepath, verbose_console=True):
        self.filepath = filepath
        self.verbose_console = verbose_console
        if filepath:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)

    def log(self, message):
        if self.filepath:
            with open(self.filepath, 'a', encoding='utf-8') as f:
                f.write(message + '\n')
        if self.verbose_console:
            print(message)


# =====================================================================
# Fase 1.1: Limpieza inicial y unión de datasets
# =====================================================================

def cargar_datasets_crudos(data_dir=None) -> dict:
    """Ingesta de los 6 CSV originales (celda 'Ingesta de Datos' del notebook)."""
    data_dir = data_dir or config.DATA_DIR
    return {k: pd.read_csv(os.path.join(data_dir, fname)) for k, fname in config.RAW_FILES.items()}


# Limpieza de columnas: Recibe una lista de columnas a eliminar -> Devuelve una copia del dataset transformado
def eliminarColumnas(df: pd.DataFrame, columnas: list[str], logger=None) -> pd.DataFrame:
  copia = df.copy()
  for col in columnas:
    if col in copia.columns:
      copia.drop(columns=col, inplace=True)
      if logger:
        logger.log(f"Se eliminó la columna: {col}")
    else:
      if logger:
        logger.log(f"No se encontró la columna {col}")
  return copia


"""
Desnormalizar Columna: Dado un Dataframe, una columna a desagrupar y las columnas de los valores a desagrupar,
se obtiene un nuevo dataset con las columnas desagrupadas.
Tiene el fin de separar distintos tipos de valores en variables propias.
"""
def desnormalizarColumna(df: pd.DataFrame, nombreColumna: str, columnasValor: list[str] = [], logger=None) -> pd.DataFrame:
    if nombreColumna not in df.columns:
        if logger:
            logger.log(f"Error: No se encontró la columna '{nombreColumna}' en el DataFrame.")
        return df.copy()
    for col in columnasValor:
        if col not in df.columns:
            if logger:
                logger.log(f"Error. No se encontró la columna '{col}' en el DataFrame.")
            return df.copy()

    # Obtención de columnas con valores identificadores, o las columnas que no han sido mandadas como parámetros
    columnasIdentificadoras = [col for col in df.columns if col != nombreColumna and col not in columnasValor]
    df_desnormalizado = pd.DataFrame()

    # Agrupando las columnas descriptoras y agarrando el primer valor
    for _, group in df.groupby(columnasIdentificadoras, as_index=False, dropna=False):
        row_dict = group[columnasIdentificadoras].iloc[0].to_dict()

        # Concatenando las categorías
        for _, row in group.iterrows():
            category_name = row[nombreColumna]
            for val_col in columnasValor:
              titulo = f"{category_name}"
              row_dict[titulo] = row[val_col]

        # Convertir el diccionario de la fila en DataFrame y agregarlo al resultado
        row_df = pd.DataFrame([row_dict])
        df_desnormalizado = pd.concat([df_desnormalizado, row_df], ignore_index=True)

    return df_desnormalizado

# Unir Datasets
def unir_datasets(X, df_right, on_cols, how):
  return pd.merge(X, df_right, on=on_cols, how=how)

# Renombrar columnas
def renombrarColumnas(df: pd.DataFrame, mapeo_columnas: dict[str, str], logger=None) -> pd.DataFrame:
  df_copia = df.copy()
  renombrar_exitoso = {}
  for col_original, col_nueva in mapeo_columnas.items():
    if col_original in df_copia.columns:
      renombrar_exitoso[col_original] = col_nueva
    else:
      if logger:
        logger.log(f"Advertencia: La columna '{col_original}' no se encontró en el DataFrame y no será renombrada.")

  if renombrar_exitoso:
    df_copia.rename(columns=renombrar_exitoso, inplace=True)
    if logger:
      logger.log(f"Columnas renombradas exitosamente: {list(renombrar_exitoso.keys())}")
  else:
    if logger:
      logger.log("No se encontraron columnas válidas para renombrar.")

  return df_copia

# Export a archivos CSV:
def exportarA_CSV(df: pd.DataFrame, nombre: str):
  config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
  df.to_csv(config.OUTPUTS_DIR / f"{nombre}.csv", index=False)


# =====================================================================
# Fase 1.2: Data Quality
# =====================================================================

# Calcula el porcentaje de valores nulos por columna ordenados de manera descendente.
def analizar_nulos(df: pd.DataFrame) -> pd.DataFrame:
  pct_nulos = df.isnull().sum() / len(df) * 100
  df_nulos = pct_nulos.to_frame(name='Porcentaje_Nulos').sort_values(by='Porcentaje_Nulos', ascending=False)
  return df_nulos

# Elimina las columnas con un porcentaje de nulos mayor o igual al umbral especificado.
def eliminar_columnas_por_nulos(df: pd.DataFrame, df_nulos: pd.DataFrame, umbral: float = 65.0, logger=None) -> pd.DataFrame:
  copia = df.copy()
  # Identificar columnas que superan o igualan el umbral
  columnas_a_eliminar = df_nulos[df_nulos['Porcentaje_Nulos'] >= umbral].index.tolist()
  columnas_existentes = [col for col in columnas_a_eliminar if col in copia.columns]

  copia.drop(columns=columnas_existentes, inplace=True)
  if logger:
    logger.log(f"Se eliminaron {len(columnas_existentes)} columnas con >= {umbral}% de nulos: {columnas_existentes}")
  return copia

# Eliminar los registros que tienen un valor de una columna en nulo.
def eliminar_registros_nulos(df: pd.DataFrame, columna: str) -> pd.DataFrame:
  copia = df.copy()
  copia.dropna(subset=[columna], inplace=True)
  return copia

# Reemplaza los valores nulos con un valor numérico fijo especificado en las columnas indicadas.
def imputar_valor_fijo(df, valor, columnas: list, logger=None) -> pd.DataFrame:
  copia = df.copy()
  for col in columnas:
      if col in copia.columns:
          copia[col] = copia[col].fillna(valor)
          if logger:
              logger.log(f"Imputados valores nulos en '{col}' con el valor fijo: {valor}")
      else:
          if logger:
              logger.log(f"Advertencia: La columna '{col}' no existe en el DataFrame.")
  return copia

# Reemplaza los valores nulos utilizando 'mean', 'median' o 'mode' en las columnas indicadas, agrupando (clustering) por columnas de referencia si se proveen.
def imputar_estadistica(df: pd.DataFrame, metodo: str, columnasTrabajar: list, columnasRef: list, logger=None) -> pd.DataFrame:
  copia = df.copy()
  metodo = metodo.lower()
  if metodo not in ['mean', 'median', 'mode']:
      raise ValueError("El método de imputación debe ser 'mean', 'median' o 'mode'")

  # Asegurar que las columnas de agrupamiento existan en el DataFrame
  columnas_grupo = [col for col in columnasRef if col in copia.columns] if columnasRef else []

  for col in columnasTrabajar:
      if col in copia.columns:
          if columnas_grupo:
              # Imputación agrupada (por clusters / grupos)
              if metodo == 'mean':
                  valores_agrupados = copia.groupby(columnas_grupo)[col].transform('mean')
              elif metodo == 'median':
                  valores_agrupados = copia.groupby(columnas_grupo)[col].transform('median')
              elif metodo == 'mode':
                  # El modo agrupado requiere una función lambda para extraer el primer modo
                  valores_agrupados = copia.groupby(columnas_grupo)[col].transform(
                      lambda x: x.mode().iloc[0] if not x.mode().empty else np.nan
                      )

              # Rellenamos primero con los valores calculados por grupos
              copia[col] = copia[col].fillna(valores_agrupados)

          # Imputación global de respaldo si no hay grupos o si quedaron nulos (grupos sin registros válidos)
          if metodo == 'mean':
              valor_global = copia[col].mean()
          elif metodo == 'median':
              valor_global = copia[col].median()
          elif metodo == 'mode':
              modo_serie = copia[col].mode()
              valor_global = modo_serie.iloc[0] if not modo_serie.empty else np.nan

          if pd.notnull(valor_global):
              copia[col] = copia[col].fillna(valor_global)

          if logger:
              if columnas_grupo:
                  logger.log(f"Imputados valores nulos en '{col}' usando {metodo} agrupado por {columnas_grupo} (con respaldo global de: {valor_global})")
              else:
                  logger.log(f"Imputados valores nulos en '{col}' usando {metodo} global: {valor_global}")
      else:
          if logger:
              logger.log(f"Advertencia: La columna '{col}' no existe en el DataFrame.")
  return copia

# Elimina registros duplicados basándose en una lista de columnas que actúan como identificadoras.
def eliminar_duplicados_columnas(df: pd.DataFrame, columnas_subset: list, logger=None) -> pd.DataFrame:
  copia = df.copy()
  cant_inicial = len(copia)
  copia.drop_duplicates(subset=columnas_subset, inplace=True)
  cant_final = len(copia)
  if logger:
    logger.log(f"Se eliminaron {cant_inicial - cant_final} filas duplicadas basadas en las columnas: {columnas_subset}")
  return copia


def eliminar_cultivos_frecuencia_baja(df: pd.DataFrame, columna: str = 'Cultivo', logger=None) -> pd.DataFrame:
  copia = df.copy()

  # Calcular la frecuencia de cada cultivo
  conteo_cultivos = copia[columna].value_counts()

  # Encontrar el valor del percentil 25 (25% inferior)
  umbral_25 = conteo_cultivos.quantile(0.25)

  # Identificar cuáles cultivos están por debajo o igual al umbral del 25%
  cultivos_a_eliminar = conteo_cultivos[conteo_cultivos <= umbral_25].index.tolist()

  # Filtrar el DataFrame original para eliminar estos cultivos
  copia_filtrada = copia[~copia[columna].isin(cultivos_a_eliminar)]

  if logger:
    logger.log(f"Umbral de frecuencia (25%): {umbral_25}")
    logger.log(f"Se eliminaron {len(cultivos_a_eliminar)} tipos de cultivos con baja frecuencia.")
    logger.log(f"Filas iniciales: {len(df)} -> Filas finales: {len(copia_filtrada)}")

  return copia_filtrada

# Estandariza pesticidas y fertilizantes usando una regla de 3 sobre el Área Cosechada vs Área Total.
def estandarizar_pesticidas_fertilizantes(df: pd.DataFrame, columnas_evitar: list, logger=None) -> pd.DataFrame:
  copia = df.copy()
  columnas_numericas = copia.select_dtypes(include=[np.number]).columns.tolist()

  # Columnas que se deben transformar
  columnas_a_transformar = [col for col in columnas_numericas if col not in columnas_evitar]

  # Asegurar que existan las columnas de referencia necesarias para el cálculo
  area_cosechada_col = 'Area Cosechada (ha)'
  area_total_col = 'Area Total (1000 ha)'

  if area_cosechada_col not in copia.columns or area_total_col not in copia.columns:
        raise KeyError(f"Para realizar el cálculo se requieren las columnas: '{area_cosechada_col}' y '{area_total_col}'.")

  if logger:
    logger.log(f"Iniciando estandarización de columnas (Pesticidas y Fertilizantes) con regla de 3...")
  for col in columnas_a_transformar:
      copia[col] = copia[col] * copia[area_cosechada_col] / (copia[area_total_col] * 1000)
      if logger:
          logger.log(f"  - Columna '{col}' estandarizada exitosamente.")

  return copia


# =====================================================================
# Fase 1.3: EDA
# =====================================================================

def plot_multiples_displot_grid(df: pd.DataFrame, col_y: str = 'Produccion (t)', logger=None, verbose_console=True, img_dir=None):
    # Obtener todas las columnas numéricas excepto la variable Y
    columnas_numericas = df.select_dtypes(include=[np.number]).columns.tolist()
    if col_y in columnas_numericas:
        columnas_numericas.remove(col_y)

    if logger:
        logger.log(f"Graficando grilla de dispersión multivariada para: {columnas_numericas} vs {col_y}")

    # Agrupar las variables en lotes de 6
    for i in range(0, len(columnas_numericas), 6):
        batch = columnas_numericas[i:i+6]

        fig, axes = plt.subplots(2, 3, figsize=(18, 12))
        axes = axes.flatten()

        for idx, col_x in enumerate(batch):
            ax = axes[idx]
            df_filtrado = df[[col_x, col_y]].dropna()

            # Graficar dispersión normal
            ax.scatter(data=df_filtrado, x=col_x, y=col_y, alpha=0.5, s=20)

            # Desactivar notación científica en los ejes
            ax.ticklabel_format(style='plain', axis='both', useOffset=False)
            ax.set_title(f'{col_x} vs {col_y}', fontsize=11)
            ax.set_xlabel(col_x)
            ax.set_ylabel(col_y)

            # Evitar solapamiento rotando los valores del eje x
            ax.tick_params(axis='x', labelrotation=45)

            # Permitir que matplotlib maneje automáticamente los límites de forma estrecha basados estrictamente en los datos de la columna
            ax.autoscale(enable=True, axis='both', tight=False)

        # Eliminar subplots vacíos si el lote tiene menos de 6 columnas
        for j in range(len(batch), len(axes)):
            fig.delaxes(axes[j])

        plt.tight_layout()
        if img_dir:
            os.makedirs(img_dir, exist_ok=True)
            plt.savefig(os.path.join(img_dir, f"dispersion_grid_batch_{i//6}.png"), bbox_inches='tight')

        if verbose_console:
            plt.show()
        else:
            plt.close(fig)


def plot_numerical_distributions(df: pd.DataFrame, columns_to_evaluate: list, logger=None, verbose_console=True, img_dir=None):
    # Filtrar solo las columnas numéricas que realmente existen en el DataFrame
    valid_cols = [col for col in columns_to_evaluate if col in df.columns and pd.api.types.is_numeric_dtype(df[col])]

    if not valid_cols:
        if logger:
            logger.log("No se encontraron columnas numéricas válidas para evaluar distribuciones.")
        return

    if logger:
        logger.log(f"Graficando distribuciones continuas para variables numéricas: {valid_cols}")

    num_cols = len(valid_cols)
    fig, axes = plt.subplots(nrows=(num_cols + 1) // 2, ncols=2, figsize=(16, 4 * ((num_cols + 1) // 2)))
    axes = axes.flatten()

    for idx, col in enumerate(valid_cols):
        ax = axes[idx]
        datos_validos = df[col].dropna()

        # Graficar densidad de línea KDE
        sns.kdeplot(data=datos_validos, ax=ax, fill=True, color="#1f77b4", alpha=0.4, linewidth=2)

        ax.set_title(f'Distribución de {col}', fontsize=12, fontweight='bold')
        ax.set_xlabel(col)
        ax.set_ylabel('Densidad')

        # Desactivar notación científica en los valores
        ax.ticklabel_format(style='plain', axis='both', useOffset=False)

        # Rotar etiquetas del eje X a 45 grados
        ax.tick_params(axis='x', labelrotation=45)

        # Ajustar límites de visibilidad al mínimo y máximo exactos de los datos sin omitir ninguno
        if not datos_validos.empty:
            ax.set_xlim(datos_validos.min(), datos_validos.max())

        ax.grid(True, linestyle='--', alpha=0.6)

    # Ocultar subplots sobrantes si el número de gráficos es impar
    for j in range(num_cols, len(axes)):
        fig.delaxes(axes[j])

    plt.tight_layout()
    if img_dir:
        os.makedirs(img_dir, exist_ok=True)
        plt.savefig(os.path.join(img_dir, "distribuciones_numericas.png"), bbox_inches='tight')

    if verbose_console:
        plt.show()
    else:
        plt.close(fig)


def plotHeatMap(matriz_corr, logger=None, verbose_console=True, img_dir=None):
    if logger:
        logger.log("Graficando Mapa de Calor de la matriz de correlación de Spearman")

    # Crear un mapa de calor visual para la matriz de correlación
    fig = plt.figure(figsize=(14, 9))
    sns.heatmap(matriz_corr, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, square=True, linewidths=0.5)
    plt.title("Mapa de Calor de Correlación de Spearman", fontsize=14, fontweight='bold', pad=15)
    plt.tight_layout()

    if img_dir:
        os.makedirs(img_dir, exist_ok=True)
        plt.savefig(os.path.join(img_dir, "mapa_calor_correlacion.png"), bbox_inches='tight')

    if verbose_console:
        plt.show()
    else:
        plt.close(fig)


# =====================================================================
# Fase 1.4: Matrices de correlación
# =====================================================================

def estandarizar_por_log(df: pd.DataFrame, excluir_columnas: list = [], logger=None) -> pd.DataFrame:
    copia = df.copy()
    columnas_numericas = copia.select_dtypes(include=[np.number]).columns

    for col in columnas_numericas:
        if col not in excluir_columnas:
            # Aplicar log(x + 1) manejando valores mínimos para evitar errores en números negativos
            desplazamiento = abs(copia[col].min()) if copia[col].min() < 0 else 0
            copia[col] = np.log1p(copia[col] + desplazamiento)

    if logger:
        logger.log("Estandarización por transformación logarítmica ln(x + 1) completada.")
    return copia

def calcular_matriz_correlacion(df: pd.DataFrame, metodo: str = 'pearson') -> pd.DataFrame:
    metodo = metodo.lower()
    if metodo not in ['pearson', 'spearman', 'kendall']:
        raise ValueError("El método debe ser 'pearson', 'spearman' o 'kendall'")

    df_numerico = df.select_dtypes(include=[np.number])
    return df_numerico.corr(method=metodo)

def ordenar_correlaciones_por_absoluto(matriz_corr: pd.DataFrame, variable_objetivo: str, umbral: float = 30.0) -> pd.DataFrame:
    if variable_objetivo not in matriz_corr.columns:
        raise ValueError(f"La variable '{variable_objetivo}' no está en la matriz de correlación.")

    correlaciones = matriz_corr[variable_objetivo].drop(variable_objetivo).to_frame(name='Correlacion')
    correlaciones['Correlacion_Absoluta'] = correlaciones['Correlacion'].abs()

    # Ordenar por el valor absoluto de forma descendente
    correlaciones_ordenadas = correlaciones.sort_values(by='Correlacion_Absoluta', ascending=False).copy()

    # Convertir a formato porcentaje conservando el signo original
    correlaciones_ordenadas['Porcentaje_Correlacion'] = correlaciones_ordenadas['Correlacion'] * 100
    correlaciones_ordenadas['Porcentaje_Absoluto'] = correlaciones_ordenadas['Correlacion_Absoluta'] * 100

    # Filtrar por el umbral especificado en porcentaje absoluto
    correlaciones_filtradas = correlaciones_ordenadas[correlaciones_ordenadas['Porcentaje_Absoluto'] >= umbral].copy()

    # Eliminar la columna de referencia absoluta y temporal utilizada para ordenar
    correlaciones_filtradas.drop(columns=['Correlacion_Absoluta', 'Porcentaje_Absoluto'], inplace=True)

    return correlaciones_filtradas

def analizar_y_comparar_correlaciones(df, variable_objetivo, umbral_porcentaje=30.0, excluir_columnas_log=[], columnas_protegidas=[], logger=None):
    # 1. Preparar dataframes para las transformaciones
    df_log = estandarizar_por_log(df, excluir_columnas=excluir_columnas_log, logger=logger)

    # 2. Calcular matrices de correlación
    corr_pearson = calcular_matriz_correlacion(df, metodo='pearson')
    corr_spearman = calcular_matriz_correlacion(df, metodo='spearman')
    corr_kendall = calcular_matriz_correlacion(df, metodo='kendall')
    corr_pearson_log = calcular_matriz_correlacion(df_log, metodo='pearson')

    # 3. Ordenar correlaciones con respecto a la variable objetivo utilizando el valor absoluto
    res_pearson = ordenar_correlaciones_por_absoluto(corr_pearson, variable_objetivo, umbral=umbral_porcentaje)
    res_spearman = ordenar_correlaciones_por_absoluto(corr_spearman, variable_objetivo, umbral=umbral_porcentaje)
    res_kendall = ordenar_correlaciones_por_absoluto(corr_kendall, variable_objetivo, umbral=umbral_porcentaje)
    res_pearson_log = ordenar_correlaciones_por_absoluto(corr_pearson_log, variable_objetivo, umbral=umbral_porcentaje)

    metodos = {
        'pearson': res_pearson,
        'spearman': res_spearman,
        'kendall': res_kendall,
        'pearson_log': res_pearson_log
    }

    # 4. Encontrar el método ganador en base a la cantidad de variables significativas que pasan el umbral
    ganador = max(metodos, key=lambda k: len(metodos[k]) if not metodos[k].empty else 0)
    res_ganador = metodos[ganador]

    # 5. Asegurar que las columnas protegidas sobrevivan al filtro
    base_df = df_log if ganador == 'pearson_log' else df
    columnas_seleccionadas = list(res_ganador.index) if not res_ganador.empty else []

    # Añadir las columnas protegidas que existan en el dataframe original, evitando duplicados
    for col_prot in columnas_protegidas:
        if col_prot in df.columns and col_prot not in columnas_seleccionadas:
            columnas_seleccionadas.append(col_prot)

    # Añadir el target final
    columnas_seleccionadas.append(variable_objetivo)

    df_ganador_filtrado = base_df[columnas_seleccionadas]

    # Retorna únicamente el nombre del ganador, la lista ordenada de variables con sus valores y porcentajes, y el dataframe filtrado resultante
    return ganador, res_ganador, df_ganador_filtrado


# =====================================================================
# Fase 2: Modelos de regresión
# =====================================================================

# Definición de transformaciones para modelos de regresión lineal
def transform_target(y, transformation='linear', lmbda=None):
    if transformation == 'log':
        return np.log1p(y), None
    elif transformation == 'sqrt':
        return np.sqrt(y), None
    elif transformation == 'yeo-johnson':
        y_transformed, fitted_lmbda = yeojohnson(y)
        return y_transformed, fitted_lmbda
    return y, None

def inverse_transform_target(y_pred, transformation='linear', lmbda=None):
    if transformation == 'log':
        return np.expm1(y_pred)
    elif transformation == 'sqrt':
        return np.square(y_pred)
    elif transformation == 'yeo-johnson':
        if lmbda is None:
            return y_pred

        y_inv = np.zeros_like(y_pred, dtype=float)

        # For positive or zero values
        pos = y_pred >= 0
        if lmbda != 0:
            y_inv[pos] = (y_pred[pos] * lmbda + 1) ** (1 / lmbda) - 1
        else:
            y_inv[pos] = np.exp(y_pred[pos]) - 1

        # For negative values
        neg = ~pos
        if lmbda != 2:
            y_inv[neg] = 1 - (1 - y_pred[neg] * (2 - lmbda)) ** (1 / (2 - lmbda))
        else:
            y_inv[neg] = 1 - np.exp(-y_pred[neg])

        return y_inv
    return y_pred

def fit_ols_model(X, y):
    model = LinearRegression()
    model.fit(X, y)
    return model

# Definición de transformaciones para modelos de regresión avanzada
def fit_polynomial_model(X, y, degree=2):
    poly = PolynomialFeatures(degree=degree, include_bias=False)
    X_poly = poly.fit_transform(X)
    model = LinearRegression()
    model.fit(X_poly, y)
    return poly, model


# Regresión Estándar
class StandardLinearModel(BaseEstimator, RegressorMixin):
    def __init__(self, transformation='linear'):
        self.transformation = transformation
        self.model = None
        self.scaler = None
        self.lmbda_ = None

    def fit(self, X, y):
        X_df = pd.DataFrame(X)
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X_df)

        y_trans, self.lmbda_ = transform_target(y, self.transformation)
        self.model = fit_ols_model(X_scaled, y_trans)
        return self

    def predict(self, X):
        X_df = pd.DataFrame(X)
        X_scaled = self.scaler.transform(X_df)
        preds = self.model.predict(X_scaled)
        return inverse_transform_target(preds, self.transformation, self.lmbda_)


# Regresión Avanzada
class AdvancedRegressionModel(BaseEstimator, RegressorMixin):
    def __init__(self, model_type='polynomial', transformation='linear', degree=2):
        self.model_type = model_type
        self.transformation = transformation
        self.degree = degree
        self.model = None
        self.poly = None
        self.scaler = None
        self.lmbda_ = None

    def fit(self, X, y):
        X_df = pd.DataFrame(X)
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X_df)

        y_trans, self.lmbda_ = transform_target(y, self.transformation)

        self.poly, self.model = fit_polynomial_model(X_scaled, y_trans, self.degree)

        return self

    def predict(self, X):
        X_df = pd.DataFrame(X)
        X_scaled = self.scaler.transform(X_df)
        X_poly = self.poly.transform(X_scaled)
        preds = self.model.predict(X_poly)
        return inverse_transform_target(preds, self.transformation, self.lmbda_)


class BestRegressionModelSelector(BaseEstimator, RegressorMixin):
    def __init__(self, metric_criteria='r2', test_size=0.2, random_state=42, log_filepath=DEFAULT_LOG_PATH, verbose_console=True, correlation_method='spearman'):
        self.metric_criteria = metric_criteria
        self.test_size = test_size
        self.random_state = random_state
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.correlation_method = correlation_method
        self.best_model_ = None
        self.best_params_ = {}
        self.evaluation_results_ = []
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None):
      X_df = pd.DataFrame(X).copy()
      y_arr = np.array(y) if y is not None else None
      target_name = y.name if hasattr(y, 'name') else 'Produccion (t)'

      # Unir temporalmente la variable objetivo (y) al DataFrame de características para el cálculo
      X_df_with_target = X_df.copy()
      X_df_with_target[target_name] = y_arr

      # Reducido a 5 pliegues para disminuir el tiempo de cómputo y la cantidad total de ajustes
      kfold = KFold(n_splits=5, shuffle=True, random_state=self.random_state)

      # 1. Calcular la matriz de correlación usando el método ganador dinámico
      correlation_matrix = X_df_with_target.corr(method=self.correlation_method)

      # Obtener la columna de correlaciones con el target, eliminar la autocorrelación (último valor) y calcular la media
      if target_name in correlation_matrix.columns:
          correlations = correlation_matrix[target_name].drop(target_name)
      else:
          # Fallback en caso de que ocurra algún inconveniente con el nombre de la serie
          correlations = pd.Series([np.corrcoef(X_df[col], y_arr)[0, 1] for col in X_df.columns if pd.api.types.is_numeric_dtype(X_df[col])])
          correlations = correlations.dropna()

      mean_corr = np.mean(correlations) if not correlations.empty else 0.0
      range_min = mean_corr - 0.05
      range_max = mean_corr + 0.05

      self.logger.log(f"  -> [Model Selection] Correlación promedio ({self.correlation_method}): {mean_corr:.4f}")
      self.logger.log(f"  -> [Model Selection] Rango de aceptación objetivo: [{range_min:.4f}, {range_max:.4f}]")

      # Internal split for validation to choose the best configuration
      X_train, X_val, y_train, y_val = train_test_split(X_df, y_arr, test_size=self.test_size, random_state=self.random_state)

      transformations = ['linear', 'log', 'sqrt', 'yeo-johnson']
      candidates = []

      # 1. Standard Linear Model Candidates
      for trans in transformations:
          candidates.append({
            'name': f'StandardLinearModel(transformation={trans})',
            'model': StandardLinearModel(transformation=trans),
            'params': {'model_type': 'standard', 'transformation': trans}
          })

      # 2. Advanced Polynomial Model Candidates
      for trans in transformations:
          for deg in [2, 3]:
              candidates.append({
                'name': f'AdvancedRegressionModel(polynomial, degree={deg}, transformation={trans})',
                'model': AdvancedRegressionModel(model_type='polynomial', transformation=trans, degree=deg),
                'params': {'model_type': 'polynomial', 'transformation': trans, 'degree': deg}
              })

      # 3. Decision Tree Regressor
      candidates.append({
        'name': 'DecisionTreeRegressor (Arbol de Decision)',
        'model': DecisionTreeRegressor(max_depth=10, random_state=self.random_state),
        'params': {'model_type': 'decision_tree', 'max_depth': 10}
      })

      # Con hiperparámetros
      dt_params = {
        'max_depth': sp_randInt(4, 20),
        'criterion': ['squared_error', 'friedman_mse'],
        'max_features': [None, 'sqrt', 'log2', 0.8],
        'min_samples_split': sp_randInt(2, 20),
        'min_samples_leaf': sp_randInt(1, 15),
        'min_impurity_decrease': sp_randFloat(0, 0.05)
      }

      candidates.append({
        'name': 'DecisionTreeRegressor (Tuned)',
        'model': RandomizedSearchCV(
          estimator=DecisionTreeRegressor(random_state=self.random_state),
          param_distributions=dt_params,
          cv=kfold,
          n_iter=10,
          scoring='r2' if self.metric_criteria == 'r2' else 'neg_root_mean_squared_error',
          verbose=1,
          n_jobs=-1,
          random_state=self.random_state
        ),
        'params': {'model_type': 'decision_tree_tuned'}
      })

      # Random Forest
      candidates.append({
        'name': 'RandomForestRegressor (No Lineal)',
        'model': RandomForestRegressor(n_estimators=150, max_depth=10, random_state=self.random_state, n_jobs=-1),
        'params': {'model_type': 'rf'}
      })

      # Con hiperparámetros
      rf_params = {
        'n_estimators': sp_randInt(100, 500),
        'max_depth': sp_randInt(5, 25),
        'criterion': ['squared_error', 'friedman_mse'],
        'max_features': [None, 'sqrt', 'log2', 0.7],
        'min_samples_split': sp_randInt(2, 15),
        'min_samples_leaf': sp_randInt(1, 10),
        'min_impurity_decrease': sp_randFloat(0, 0.05)
      }

      candidates.append({
        'name': 'RandomForestRegressor (Tuned)',
        'model': RandomizedSearchCV(
          estimator=RandomForestRegressor(random_state=self.random_state, n_jobs=-1),
          param_distributions=rf_params,
          cv=kfold,
          n_iter=10,
          scoring='r2' if self.metric_criteria == 'r2' else 'neg_root_mean_squared_error',
          verbose=1,
          n_jobs=-1,
          random_state=self.random_state
        ),
        'params': {'model_type': 'rf_tuned'}
      })

      # XGBoost
      candidates.append({
        'name': 'XGBoostRegressor (Gradient Boosting)',
        'model': XGBRegressor(n_estimators=150, max_depth=6, learning_rate=0.1, random_state=self.random_state, n_jobs=-1),
        'params': {'model_type': 'xgb'}
      })

      # Con hiperparámetros
      xgb_params = {
        'n_estimators': sp_randInt(100, 600),
        'max_depth': sp_randInt(3, 12),
        'learning_rate': sp_randFloat(0.01, 0.29),
        'subsample': sp_randFloat(0.6, 0.4),
        'colsample_bytree': sp_randFloat(0.6, 0.4),
        'reg_alpha': sp_randFloat(0, 1.0),
        'reg_lambda': sp_randFloat(0.5, 2.0)
      }

      candidates.append({
        'name': 'XGBoostRegressor (Tuned)',
        'model': RandomizedSearchCV(
          estimator=XGBRegressor(random_state=self.random_state, n_jobs=-1),
          param_distributions=xgb_params,
          cv=kfold,
          n_iter=10,
          scoring='r2' if self.metric_criteria == 'r2' else 'neg_root_mean_squared_error',
          verbose=1,
          n_jobs=-1,
          random_state=self.random_state
        ),
        'params': {'model_type': 'xgb_tuned'}
      })

      # Los hiperparámetros fueron calculados con RandomizedSearchCV


      self.evaluation_results_ = []
      dict_resultados = {'name': [], 'r2': [], 'rmse': [], 'status': []}

      self.logger.log("\n--- Iniciando Evaluación de Candidatos de Regresión ---")
      for cand in candidates:
        try:
          # Fit candidate
          cand['model'].fit(X_train, y_train)

          if isinstance(cand['model'], RandomizedSearchCV):
            cand['params'].update(cand['model'].best_params_)
            modelo_evaluado = cand['model'].best_estimator_
          else:
            modelo_evaluado = cand['model']

          # Predict on internal validation
          preds = modelo_evaluado.predict(X_val)

          # Calculate metrics
          r2 = r2_score(y_val, preds)
          rmse = np.sqrt(mean_squared_error(y_val, preds))

          # Custom validation rule check: r2 must be between 0.78 and 0.95 inclusively
          is_valid = 0.78 <= r2 <= 0.95
          status_str = "Válido [0.78, 0.95]" if is_valid else "Invalido"

          self.evaluation_results_.append({
              'name': cand['name'],
              'r2': r2,
              'rmse': rmse,
              'params': cand['params'],
              'is_valid': is_valid
          })

          dict_resultados['name'].append(cand['name'])
          dict_resultados['r2'].append(round(r2, 4))
          dict_resultados['rmse'].append(round(rmse, 2))
          dict_resultados['status'].append(status_str)
        except Exception as e:
          self.logger.log(f"  - Error evaluando {cand['name']}: {str(e)}")

      # Selection Process based on custom constraints:
      valid_results = [res for res in self.evaluation_results_ if res['is_valid']]

      selected_res = None
      if valid_results:
        # Prioritize the higher r2 among the valid ones
        selected_res = max(valid_results, key=lambda x: x['r2'])
        self.logger.log("  -> [Selector] Se seleccionó el mejor modelo con R² válido en el rango [0.78, 0.95].")
      else:
        # No valid models inside [0.78, 0.95], resort to closest one to the mean (on the higher spectrum)
        # That means prioritizing values >= mean_corr, then sorting by distance to mean
        def calculate_distance_to_mean(res):
          val = res['r2']
          dist = abs(val - mean_corr)
          # Prioritize higher spectrum: if it's >= mean, give it preference (lower tie-breaker group)
          is_higher = 0 if val >= mean_corr else 1
          return (is_higher, dist)

        selected_res = min(self.evaluation_results_, key=calculate_distance_to_mean)
        self.logger.log("  -> [Selector] Ningún modelo en el rango [0.78, 0.95]. Seleccionando el más cercano a la media con preferencia al espectro superior.")

      # Assign the best model
      for cand in candidates:
        if cand['name'] == selected_res['name']:
          self.best_model_ = cand['model']
          self.best_params_ = cand['params']
          self.best_name_ = cand['name']
          break

      df_resultados = pd.DataFrame(dict_resultados)

      # Log summary table to file
      self.logger.log(df_resultados.to_string())
      self.logger.log(f"\n>>> Modelo Ganador Seleccionado: {self.best_model_.__class__.__name__} con parámetros {self.best_params_} <<<")

      if self.verbose_console:
        display(df_resultados)
        print(f"\n>>> Modelo Ganador Seleccionado: {self.best_model_.__class__.__name__} con parámetros {self.best_params_} <<<")

      # Refit the best model on the complete training set
      self.best_model_.fit(X_df, y_arr)
      return self

    def predict(self, X):
        if self.best_model_ is None:
            raise ValueError("This model selector instance is not fitted yet.")
        return self.best_model_.predict(X)

    def get_results_df(self):
        return pd.DataFrame(self.evaluation_results_).sort_values(
            by='r2' if self.metric_criteria == 'r2' else 'rmse',
            ascending=(self.metric_criteria == 'rmse')
        )


# =====================================================================
# Fase 3: Transformadores para el pipeline
# =====================================================================

# Fase 1:
class ColumnDropper(BaseEstimator, TransformerMixin):
    def __init__(self, cols, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.cols = cols
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = eliminarColumnas(X, self.cols, logger=self.logger)
        return X_t

class Pivoter(BaseEstimator, TransformerMixin):
    def __init__(self, pivot_col, val_cols, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.pivot_col = pivot_col
        self.val_cols = val_cols
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = desnormalizarColumna(X, self.pivot_col, self.val_cols, logger=self.logger)
        return X_t

class Renamer(BaseEstimator, TransformerMixin):
    def __init__(self, mapping, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.mapping = mapping
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = renombrarColumnas(X, self.mapping, logger=self.logger)
        self.logger.log(f"  -> [Renombrar] Columnas renombradas de manera exitosa.")
        return X_t

class Merger(BaseEstimator, TransformerMixin):
    def __init__(self, df_right, on_cols, how='left', nombre_dataset="Dataset Extra", log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.df_right = df_right
        self.on_cols = on_cols
        self.how = how
        self.nombre = nombre_dataset
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = unir_datasets(X, self.df_right, self.on_cols, self.how)
        self.logger.log(f"  -> [Unión] Join {self.how} con {self.nombre} en {self.on_cols}. Filas resultantes: {X_t.shape[0]}")
        return X_t

class PesticideFilter(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None): return self
    def transform(self, X):
        return X[X['Element'] == "Agricultural Use"]

class AgrupacionesFilter(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None): return self
    def transform(self, X):
        copia = X.copy()
        copia = copia[copia['Domain'] == "Crops and livestock products"]
        copia = copia[~copia['Item Group'].isin(['Crops and livestock products'])]
        cultivos_primarios = copia[copia['Item Group'] == 'Crops, primary']['Item'].unique()
        copia = copia[copia['Item'].isin(cultivos_primarios)]
        for word in ['Total', 'primary', 'and', 'Food', 'Primary']:
            copia = copia[~copia['Item Group'].str.contains(word, na=False)]
        return copia

class DatasetExporter(BaseEstimator, TransformerMixin):
    def __init__(self, output_name, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.output_name = output_name
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    # sklearn >= 1.8: Pipeline.transform exige que su último paso se declare "fitted"; este transformador no tiene estado.
    def __sklearn_is_fitted__(self): return True

    def fit(self, X, y=None): return self
    def transform(self, X):
        exportarA_CSV(X, self.output_name)
        self.logger.log(f"  -> [Exportador] Dataset exportado con el nombre: {self.output_name}.csv")
        return X

# Fase 2:
class NullDropper(BaseEstimator, TransformerMixin):
    def __init__(self, umbral, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.umbral = umbral
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = eliminar_columnas_por_nulos(X, df_nulos = analizar_nulos(X), umbral = self.umbral)
        return X_t

class NullRegisterDropper(BaseEstimator, TransformerMixin):
    def __init__(self, columns, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.columns = columns
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = X.copy()
        for col in self.columns:
            X_t = eliminar_registros_nulos(X, col)
        return X_t

class DuplicateDropper(BaseEstimator, TransformerMixin):
    def __init__(self, subset, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.subset = subset
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = eliminar_duplicados_columnas(X, self.subset)
        return X_t

class GroupImputer(BaseEstimator, TransformerMixin):
    def __init__(self, method, cols_to_not_impute, ref_cols, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.method = method
        self.cols_to_not_impute = cols_to_not_impute
        self.ref_cols = ref_cols
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        cols = [col for col in X.columns if col not in self.cols_to_not_impute]
        X_t = imputar_estadistica(X, self.method, cols, self.ref_cols)
        return X_t

class NullImputer(BaseEstimator, TransformerMixin):
    def __init__(self, value, cols, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.value = value
        self.cols = cols
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = imputar_valor_fijo(X, self.value, self.cols)
        return X_t

class LowFreqDropper(BaseEstimator, TransformerMixin):
    def __init__(self, col, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.col = col
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        if self.col is not None:
            X_t = eliminar_cultivos_frecuencia_baja(X, self.col)
        else:
            X_t = eliminar_cultivos_frecuencia_baja(X)
        return X_t

class YearFilter(BaseEstimator, TransformerMixin):
    def __init__(self, min_year=2002, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.min_year = min_year
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = X[X['Year'] >= self.min_year].copy()
        return X_t

class PestFertStandardizer(BaseEstimator, TransformerMixin):
    def __init__(self, columnas_evitar: list, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.columnas_evitar = columnas_evitar
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        X_t = estandarizar_pesticidas_fertilizantes(X, self.columnas_evitar)
        self.logger.log(f"  -> [Estandarización] Se estandarizaron las columnas de pesticidas y fertilizantes con la regla de 3.")
        return X_t

# Fase 3:
class EDAPlotsVisualizer(BaseEstimator, TransformerMixin):
    def __init__(self, log_filepath=DEFAULT_LOG_PATH, verbose_console=True, img_dir=DEFAULT_IMG_DIR):
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.img_dir = img_dir
        self.logger = LoggerWriter(log_filepath, verbose_console)
        if img_dir:
            os.makedirs(img_dir, exist_ok=True)

    def fit(self, X, y=None): return self
    def transform(self, X):
        self.logger.log("\n--- [Visualización de validación EDA] ---")

        # 1. Proporción de categorías en Agrupación
        if 'Agrupacion' in X.columns:
            self.logger.log("\n1. Proporción de Categorías en Agrupación:")
            fig1 = plt.figure(figsize=(10, 4))
            X['Agrupacion'].value_counts(ascending=True).plot.barh(color='skyblue')
            plt.title('Distribución de Agrupaciones de Cultivos')
            plt.xlabel('Frecuencia')

            if self.img_dir:
                plt.savefig(os.path.join(self.img_dir, "distribucion_agrupaciones.png"), bbox_inches='tight')
            if self.verbose_console:
                plt.show()
            else:
                plt.close(fig1)

            # 2. Stripplot de Agrupación vs Producción
            self.logger.log("\n2. Stripplot de Agrupación vs Producción:")
            fig2 = plt.figure(figsize=(14, 5))
            sns.stripplot(data=X, x='Agrupacion', y='Produccion (t)', hue='Agrupacion', palette='viridis')
            plt.title('Producción por Agrupación de Cultivos')
            plt.xticks(rotation=45)

            if self.img_dir:
                plt.savefig(os.path.join(self.img_dir, "agrupacion_vs_produccion.png"), bbox_inches='tight')
            if self.verbose_console:
                plt.show()
            else:
                plt.close(fig2)

        # 3. Gráficos de Distribución
        self.logger.log("\n3. Gráficos de Distribución:")
        plot_numerical_distributions(X, columns_to_evaluate=['Produccion (t)', 'Area Cosechada (ha)',
                                                             'Area Total (1000 ha)', 'Cambio Temp. (C°)'],
                                     logger=self.logger, verbose_console=self.verbose_console, img_dir=self.img_dir)

        # 4. Gráfico de dispersión
        self.logger.log("\n4. Gráficos de Dispersión Multivariados (Variables vs Producción):")
        plot_multiples_displot_grid(X, col_y='Produccion (t)',
                                    logger=self.logger, verbose_console=self.verbose_console, img_dir=self.img_dir)

        return X

# Fase 4:
class OneHotEncoderWrapper(BaseEstimator, TransformerMixin):
    def __init__(self, col, log_filepath=DEFAULT_LOG_PATH, verbose_console=True):
        self.col = col
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None): return self
    def transform(self, X):
        self.logger.log(f"  -> [One-Hot Encoding] Codificando columna categórica '{self.col}' sin relación de orden.")
        X_t = pd.get_dummies(X, columns=[self.col], prefix=self.col, drop_first=False, dtype=float)
        return X_t


def imprimirResultados(df, metodo):
  print("\n\n\n--------------------------------------")
  print(f"Resultados {metodo}:")
  display(df)
  print(f"Resultados {metodo}:")
  display(df)

class Correlogram(BaseEstimator, TransformerMixin):
    def __init__(self, target_col, umbral_porcentaje, columnas_protegidas=None, log_filepath=DEFAULT_LOG_PATH, verbose_console=True, img_dir=DEFAULT_IMG_DIR):
        self.target_col = target_col
        self.umbral_porcentaje = umbral_porcentaje
        self.columnas_protegidas = columnas_protegidas if columnas_protegidas else []
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.img_dir = img_dir
        self.logger = LoggerWriter(log_filepath, verbose_console)
        if img_dir:
            os.makedirs(img_dir, exist_ok=True)

    def fit(self, X, y=None): return self
    def transform(self, X):
        cat_ganadora, matriz_ganadora, X_t = analizar_y_comparar_correlaciones(
            X,
            self.target_col,
            self.umbral_porcentaje,
            columnas_protegidas=self.columnas_protegidas
        )
        self.logger.log(f"  -> [Correlación] Matrices de correlación generadas. Categoría ganadora: {cat_ganadora}")
        self.winner_method_ = cat_ganadora

        if self.verbose_console:
          print(f"  -> [Correlación] Matrices de correlación generadas. Categoría ganadora: {cat_ganadora}")
          imprimirResultados(matriz_ganadora, cat_ganadora)
        else:
            # Log table to file
            self.logger.log(matriz_ganadora.to_string())

        matriz_corr = X_t.corr(method=cat_ganadora)
        plotHeatMap(matriz_corr, logger=self.logger, verbose_console=self.verbose_console, img_dir=self.img_dir)

        return X_t


# =====================================================================
# Integrador de Fase 1 y pipeline completo
# =====================================================================

class MultiDatasetMerger(BaseEstimator, TransformerMixin):
    def __init__(self,
                 pipeline_cultivos,
                 pipeline_fertilizantes,
                 pipeline_uso_tierra,
                 pipeline_pesticidas,
                 pipeline_temperatura,
                 pipeline_agrupaciones,
                 raw_fertilizantes,
                 raw_uso_tierra,
                 raw_pesticidas,
                 raw_temperatura,
                 raw_agrupaciones,
                 log_filepath=DEFAULT_LOG_PATH,
                 verbose_console=config.VERBOSE):
        # Guardar pipelines base
        self.pipeline_cultivos = pipeline_cultivos
        self.pipeline_fertilizantes = pipeline_fertilizantes
        self.pipeline_uso_tierra = pipeline_uso_tierra
        self.pipeline_pesticidas = pipeline_pesticidas
        self.pipeline_temperatura = pipeline_temperatura
        self.pipeline_agrupaciones = pipeline_agrupaciones

        # Almacenar dataframes en bruto
        self.raw_fertilizantes = raw_fertilizantes
        self.raw_uso_tierra = raw_uso_tierra
        self.raw_pesticidas = raw_pesticidas
        self.raw_temperatura = raw_temperatura
        self.raw_agrupaciones = raw_agrupaciones

        # Logger config
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None):
        # Clonar y entrenar los estimadores de forma interna y robusta para evitar mutar el estado global
        self.pipeline_cultivos_ = clone(self.pipeline_cultivos).fit(X, y)
        self.pipeline_fertilizantes_ = clone(self.pipeline_fertilizantes).fit(self.raw_fertilizantes, y)
        self.pipeline_uso_tierra_ = clone(self.pipeline_uso_tierra).fit(self.raw_uso_tierra, y)
        self.pipeline_pesticidas_ = clone(self.pipeline_pesticidas).fit(self.raw_pesticidas, y)
        self.pipeline_temperatura_ = clone(self.pipeline_temperatura).fit(self.raw_temperatura, y)
        self.pipeline_agrupaciones_ = clone(self.pipeline_agrupaciones).fit(self.raw_agrupaciones, y)
        return self

    def transform(self, X_raw_cultivos):
        if not hasattr(self, 'pipeline_cultivos_'):
            raise ValueError("Este MultiDatasetMerger aún no se ha entrenado (fit).")

        self.logger.log("--- Limpiando datasets independientes con sus respectivos pipelines ---")
        self.logger.log("\n\n---Limpiando Cultivos ---")
        df_c = self.pipeline_cultivos_.transform(X_raw_cultivos)
        self.logger.log("\n\n---Limpiando Fertilizantes ---")
        df_f = self.pipeline_fertilizantes_.transform(self.raw_fertilizantes)
        self.logger.log("\n\n---Limpiando Uso Tierra ---")
        df_u = self.pipeline_uso_tierra_.transform(self.raw_uso_tierra)
        self.logger.log("\n\n---Limpiando Pesticidas ---")
        df_p = self.pipeline_pesticidas_.transform(self.raw_pesticidas)
        self.logger.log("\n\n---Limpiando Cambios de Temperatura ---")
        df_t = self.pipeline_temperatura_.transform(self.raw_temperatura)
        self.logger.log("\n\n---Limpiando Agrupaciones de Cultivos ---")
        df_a = self.pipeline_agrupaciones_.transform(self.raw_agrupaciones)

        prioridad_grupos = ['Cereals', 'Vegetables', 'Fruit', 'Oilcrops', 'Pulses',
                            'Sugar Crops', 'Fibre Crops', 'Nuts', 'Tobacco',
                            'Natural Rubber', 'Oilseeds', 'Textile Fibres']
        df_a = df_a[df_a['Agrupacion'].isin(prioridad_grupos)]

        self.logger.log("--- Uniendo datasets limpios ---")
        df_cultivos_completo = unir_datasets(df_c, df_a, ['Cultivo'], 'left')
        df_consolidado = unir_datasets(df_u, df_t, ['Pais', 'Year'], 'inner')
        df_consolidado = unir_datasets(df_consolidado, df_f, ['Pais', 'Year'], 'left')
        df_consolidado = unir_datasets(df_consolidado, df_p, ['Pais', 'Year'], 'left')
        df_consolidado = unir_datasets(df_consolidado, df_cultivos_completo, ['Pais', 'Year'], 'left')

        if 'Rendimiento (t/ha)' in df_consolidado.columns:
            df_consolidado['Rendimiento (t/ha)'] = df_consolidado['Rendimiento (t/ha)'] / 1000

        return df_consolidado


# Creamos un estimador/pipeline unificado de procesamiento y predicción final
class CompletePredictivePipeline(BaseEstimator, RegressorMixin):
    def __init__(self, preprocessing_pipeline, model_pipeline, target_col='Produccion (t)', clean_data_path: str = str(config.regression_dataset_path()), log_filepath=DEFAULT_LOG_PATH, verbose_console=config.VERBOSE):
        self.preprocessing_pipeline = preprocessing_pipeline
        self.model_pipeline = model_pipeline
        self.target_col = target_col
        self.clean_data_path = clean_data_path
        self.log_filepath = log_filepath
        self.verbose_console = verbose_console
        self.logger = LoggerWriter(log_filepath, verbose_console)

    def fit(self, X, y=None):
        # 1. Ejecutar el pipeline maestro de limpieza y preprocesamiento
        df_processed = self.preprocessing_pipeline.fit_transform(X)

        # 2. Separar características (X) y el target (y)
        if self.target_col in df_processed.columns:
            y_train = df_processed[self.target_col]
            X_train = df_processed.drop(columns=[self.target_col])
        else:
            raise KeyError(f"La columna objetivo '{self.target_col}' no está en el DataFrame preprocesado.")

        # 3. Ajustar el pipeline de modelado con el mejor selector de regresión
        self.model_pipeline.fit(X_train, y_train)
        return self

    def predict(self, X):
        model_selector = self.model_pipeline.named_steps.get('Seleccion del Mejor Modelo')
        if model_selector and self.clean_data_path:
            self.logger.log("  -> [Complete Pipeline] Usando dataset limpio pre-existente para predicción. Omitiendo transformación maestro.")
            df_clean = pd.read_csv(self.clean_data_path)
            if self.target_col in df_clean.columns:
                df_processed = df_clean.drop(columns=[self.target_col])
            else:
                df_processed = df_clean
        else:
            # 1. Transformar características de entrada usando el pipeline maestro de preprocesamiento
            df_processed = self.preprocessing_pipeline.transform(X)
            if self.target_col in df_processed.columns:
                df_processed = df_processed.drop(columns=[self.target_col])

        # 2. Predecir usando el mejor modelo seleccionado
        return self.model_pipeline.predict(df_processed)


def build_pipelines(datasets: dict, verbose: bool = config.VERBOSE):
    """Construye los pipelines tal como se definían en las celdas finales del notebook.

    Devuelve (pipeline_maestro, pipeline_modelado, pipeline_maestro_con_modelo).
    """
    # Definición de pipelines para datasets independientes
    pipeline_raw_cultivos = Pipeline([
        ('Eliminador de Columnas', ColumnDropper(cols=["Domain", "Unit"], verbose_console=verbose)),
        ('Desagrupador de Categorías', Pivoter(pivot_col="Element", val_cols=["Value"], verbose_console=verbose)),
        ('Renombrador de Columnas', Renamer(mapping={'Area': 'Pais', 'Item': 'Cultivo',
                                     'Area harvested': 'Area Cosechada (ha)',
                                     'Production': 'Produccion (t)',
                                     'Yield': 'Rendimiento (t/ha)'},
                                            verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name="cultivos_tratado", verbose_console=verbose))
    ])

    pipeline_raw_fertilizantes = Pipeline([
        ('Eliminador de Columnas', ColumnDropper(cols=["Domain", "Unit", "Element"], verbose_console=verbose)),
        ('Desagrupador de Categorías', Pivoter(pivot_col="Item", val_cols=["Value"], verbose_console=verbose)),
        ('Renombrador de Columnas', Renamer(mapping={'Area': 'Pais'}, verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name="fertilizantes_tratado", verbose_console=verbose))
    ])

    pipeline_raw_uso_tierra = Pipeline([
        ('Eliminador de Columnas', ColumnDropper(cols=["Domain", "Unit", "Element", "Item"], verbose_console=verbose)),
        ('Renombrador de Columnas', Renamer(mapping={'Area': 'Pais', 'Value': 'Area Total (1000 ha)'}, verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name="uso_tierra_tratado", verbose_console=verbose))
    ])

    pipeline_raw_pesticidas = Pipeline([
        ('Filtrador Especial de Pesticidas', PesticideFilter()),
        ('Eliminador de Columnas', ColumnDropper(cols=["Domain", "Unit", "Element"], verbose_console=verbose)),
        ('Desagrupador de Categorías', Pivoter(pivot_col="Item", val_cols=["Value"], verbose_console=verbose)),
        ('Renombrador de Columnas', Renamer(mapping={'Area': 'Pais'}, verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name="pesticidas_tratado"))
    ])

    pipeline_raw_temperatura = Pipeline([
        ('Eliminador de Columnas', ColumnDropper(cols=["Domain", "Unit", "Element", "Months"], verbose_console=verbose)),
        ('Renombrador de Columnas', Renamer(mapping={'Area': 'Pais', 'Value': 'Cambio Temp. (C°)'}, verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name="anomalias_temperatura_tratado", verbose_console=verbose))
    ])

    pipeline_raw_agrupaciones = Pipeline([
        ('Filtrador Especial de Agrupaciones', AgrupacionesFilter()),
        ('Eliminador de Columnas', ColumnDropper(cols=['Domain', 'Domain Code', 'Item Group Code',
                                          'Item Code', 'Factor', 'CPC Code', 'HS Code',
                                          'HS07 Code', 'HS12 Code'], verbose_console=verbose)),
        ('Renombrador de Columnas', Renamer(mapping={'Item Group': 'Agrupacion', 'Item': 'Cultivo'}, verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name="agrupaciones_tratado", verbose_console=verbose))
    ])

    # Definición de pipelines de cada etapa, vinculando los subpipelines a la Fase 1
    pipeline_fase1 = Pipeline([
        ('Integrador', MultiDatasetMerger(
            pipeline_cultivos=pipeline_raw_cultivos,
            pipeline_fertilizantes=pipeline_raw_fertilizantes,
            pipeline_uso_tierra=pipeline_raw_uso_tierra,
            pipeline_pesticidas=pipeline_raw_pesticidas,
            pipeline_temperatura=pipeline_raw_temperatura,
            pipeline_agrupaciones=pipeline_raw_agrupaciones,
            raw_fertilizantes=datasets['fertilizantes'],
            raw_uso_tierra=datasets['uso_tierra'],
            raw_pesticidas=datasets['pesticidas'],
            raw_temperatura=datasets['temperatura'],
            raw_agrupaciones=datasets['agrupaciones'],
            log_filepath=DEFAULT_LOG_PATH,
            verbose_console=verbose
        )),
        ('Exportador', DatasetExporter(output_name="df_consolidado_inicial", log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose))
    ])

    pipeline_fase2 = Pipeline([
        ('Filtrador de Años Iniciales', YearFilter(min_year=2002, log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Limpiado de Registros por Valores Nulos en Target', NullRegisterDropper(['Produccion (t)'], log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Estandarizador de Fertilizantes y Pesticidas', PestFertStandardizer(columnas_evitar=[
            'Year', 'Pais', 'Cultivo', 'Agrupacion', 'Area Cosechada (ha)',
            'Area Total (1000 ha)', 'Cambio Temp. (C°)', 'Produccion (t)', 'Rendimiento (t/ha)'
        ], log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Eliminador de Columnas con % de Nulos Altos', NullDropper(umbral=65.0, log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Eliminador de Duplicados', DuplicateDropper(subset=['Year', 'Pais', 'Cultivo'], log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Reemplazador de Caterías Nulas por Otros', NullImputer(value='Others', cols=['Agrupacion'], log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Reemplazo de Valores Nulos por la Mediana', GroupImputer(method='median',
                                           cols_to_not_impute=[
                                               'Produccion (t)',
                                               'Rendimiento (t/ha)', 'Pais',
                                               'Agrupacion', 'Cultivo'
                                               ],
                                           ref_cols=['Cultivo', 'Pais'],
                                           log_filepath=DEFAULT_LOG_PATH,
                                           verbose_console=verbose)),
        ('Eliminador de Cultivos con Baja Frecuencia', LowFreqDropper(col='Cultivo', log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name=config.CLEAN_DATASET, log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose))
    ])

    pipeline_fase3 = Pipeline([
        ('Eliminador de Columnas Descriptivas', ColumnDropper(cols=['Year', 'Pais', 'Rendimiento (t/ha)'], log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Visualizador de Gráficos', EDAPlotsVisualizer(log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name="df_eda", log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose))
    ])

    pipeline_fase4 = Pipeline([
        ('Transformación de Texto a Número', OneHotEncoderWrapper(col='Agrupacion', log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Generación de Matrices de Correlación', Correlogram(target_col='Produccion (t)',
                                            umbral_porcentaje=70.0,
                                            log_filepath=DEFAULT_LOG_PATH,
                                            verbose_console=verbose)),
        ('Eliminador de Columna Agrupada', ColumnDropper(cols=["Pesticides (total)", "NPK fertilizers", "Other NP compounds",
                                                               "Other pesticides nes"], log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose)),
        ('Exportador', DatasetExporter(output_name=config.REGRESSION_DATASET, log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose))
    ])

    # Pipeline intermedio de modelado que aplica la selección automática
    pipeline_modelado = Pipeline([
        ('Seleccion del Mejor Modelo', BestRegressionModelSelector(metric_criteria=config.METRIC_CRITERIA, test_size=config.TEST_SIZE, random_state=config.RANDOM_STATE, log_filepath=DEFAULT_LOG_PATH, verbose_console=verbose))
    ])

    # Pipeline Maestro integrado con el modelo predictivo final
    pipeline_maestro = Pipeline([
        ('Fase 1: Limpieza y Unión de Datasets', pipeline_fase1),
        ('Fase 2: Quality Cleaning', pipeline_fase2),
        ('Fase 3: EDA', pipeline_fase3),
        ('Fase 4: Correlación', pipeline_fase4)
    ])

    pipeline_maestro_con_modelo = CompletePredictivePipeline(
        preprocessing_pipeline=pipeline_maestro,
        model_pipeline=pipeline_modelado,
        target_col=config.TARGET_COL,
        log_filepath=DEFAULT_LOG_PATH,
        verbose_console=verbose
    )

    return pipeline_maestro, pipeline_modelado, pipeline_maestro_con_modelo
