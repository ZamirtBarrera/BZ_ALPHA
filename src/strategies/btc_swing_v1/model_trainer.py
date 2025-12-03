"""
BZ Alpha - Entrenador de Modelos
Módulo para entrenar modelos de machine learning.
"""

import pandas as pd
import numpy as np
import joblib
import os
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.metrics import accuracy_score, classification_report
from typing import Optional, Tuple, Dict, List, Union
import xgboost as xgb
from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()


def entrenar_modelo_xgboost(datos: pd.DataFrame, fecha_inicio_train: str, fecha_fin_train: str,
                           params_optimizados: Optional[Dict] = None,
                           features: Optional[List[str]] = None,
                           target: str = 'Target') -> Optional[xgb.XGBClassifier]:
    """
    Entrena un XGBClassifier usando las features especificadas.
    
    Args:
        datos: DataFrame con características y target
        fecha_inicio_train: Fecha de inicio del período de entrenamiento
        fecha_fin_train: Fecha de fin del período de entrenamiento
        params_optimizados: Diccionario con hiperparámetros optimizados (opcional)
        features: Lista de características a usar (requerido)
        target: Nombre de la columna objetivo (default: 'Target')
    
    Returns:
        Modelo entrenado o None si hay error
    """
    if features is None:
        logger.error("[ERROR] Se requiere especificar las features para entrenar el modelo")
        return None
        
    try:
        # Filtrar datos para el período de entrenamiento
        datos_train = datos.loc[fecha_inicio_train:fecha_fin_train].copy()
        
        if len(datos_train) < 50:  # Mínimo de datos para entrenar
            logger.warning(f"[WARNING] Pocos datos para entrenar: {len(datos_train)} registros")
            return None
        
        # Preparar características y target
        X_train = datos_train[features].copy()
        y_train = datos_train[target].copy()
        
        # Verificar que no hay valores nulos
        if X_train.isnull().any().any() or y_train.isnull().any():
            logger.warning("[WARNING] Valores nulos detectados, eliminando...")
            mask = ~(X_train.isnull().any(axis=1) | y_train.isnull())
            X_train = X_train[mask]
            y_train = y_train[mask]
        
        if len(X_train) == 0:
            logger.error("[ERROR] No hay datos válidos para entrenar")
            return None
        
        # Crear y entrenar el modelo XGBoost
        # Versión v3.5 (OPTIMIZACIÓN MULTI-OBJETIVO): Hiperparámetros optimizados por Optuna
        # Usar parámetros optimizados si están disponibles, sino usar valores por defecto
        if params_optimizados is not None:
            logger.info("[MODEL] ✅ Usando hiperparámetros OPTIMIZADOS por Optuna:")
            for param, value in params_optimizados.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            # Parámetros fijos que siempre deben estar presentes
            params_fijos = {
                'objective': 'binary:logistic',
                'eval_metric': 'logloss',
                'random_state': 42,
                'n_jobs': -1
            }
            
            # Combinar parámetros optimizados con parámetros fijos (los fijos sobrescriben si hay conflicto)
            params_finales = {**params_optimizados, **params_fijos}
            
            # CORRECCIÓN CRÍTICA: Usar **params_finales para desempaquetar TODOS los parámetros
            print(f"DEBUG: Parámetros FINALES pasados a XGBoost: {params_finales}") # Línea de Debug Temporal
            modelo = xgb.XGBClassifier(**params_finales)
        else:
            # Parámetros por defecto si no hay optimización
            logger.warning("[MODEL] ⚠️ Usando hiperparámetros POR DEFECTO (NO optimizados):")
            default_params = {
                'n_estimators': 100,
                'max_depth': 5,
                'learning_rate': 0.1,
                'subsample': 0.8,
                'colsample_bytree': 0.8
            }
            for param, value in default_params.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            modelo = xgb.XGBClassifier(
                n_estimators=100,
                max_depth=5,
                learning_rate=0.1,
                subsample=0.8,
                colsample_bytree=0.8,
                objective='binary:logistic',
                eval_metric='logloss',
                random_state=42,
                n_jobs=-1
            )
        
        logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo...")
        modelo.fit(X_train, y_train)
        
        # Calcular accuracy en el conjunto de entrenamiento
        y_pred_train = modelo.predict(X_train)
        accuracy_train = accuracy_score(y_train, y_pred_train)
        
        logger.info(f"[MODEL] ✅ XGBoost entrenado con {len(X_train)} muestras")
        logger.info(f"[MODEL] Accuracy en entrenamiento: {accuracy_train:.4f}")
        
        # Verificar y loggear los hiperparámetros que realmente se usaron
        logger.info("[MODEL] 📋 Hiperparámetros realmente utilizados en el entrenamiento:")
        params_usados = modelo.get_params()
        params_clave = ['n_estimators', 'max_depth', 'learning_rate', 'subsample', 
                        'colsample_bytree', 'min_child_weight', 'gamma', 'reg_alpha', 'reg_lambda']
        for param in params_clave:
            if param in params_usados:
                logger.info(f"[MODEL]    - {param}: {params_usados[param]}")
        
        return modelo
        
    except Exception as e:
        logger.error(f"[ERROR] Error entrenando modelo XGBoost: {str(e)}")
        return None


def analizar_importancia_features(modelo: Union[RandomForestClassifier, xgb.XGBClassifier], features: List[str]) -> pd.DataFrame:
    """
    Analiza la importancia de cada característica en el modelo entrenado.
    
    Args:
        modelo: Modelo RandomForest entrenado
        features: Lista con nombres de las características
    
    Returns:
        DataFrame con características ordenadas por importancia
    """
    try:
        # Obtener importancias del modelo
        importances = modelo.feature_importances_
        
        # Crear DataFrame con resultados
        df_importancia = pd.DataFrame({
            'Característica': features,
            'Importancia': importances
        })
        
        # Ordenar de mayor a menor importancia
        df_importancia = df_importancia.sort_values('Importancia', ascending=False)
        df_importancia = df_importancia.reset_index(drop=True)
        
        return df_importancia
        
    except Exception as e:
        logger.error(f"[ERROR] Error analizando importancia: {str(e)}")
        return pd.DataFrame()


def optimizar_hiperparametros(datos: pd.DataFrame, param_grid: Dict,
                              features: Optional[List[str]] = None,
                              target: str = 'Target') -> Dict:
    """
    Optimiza los hiperparámetros del RandomForestClassifier usando GridSearchCV.
    
    Args:
        datos: DataFrame con características y target (subconjunto para optimización)
        param_grid: Diccionario con la grilla de parámetros a probar
        features: Lista de características a usar (requerido)
        target: Nombre de la columna objetivo (default: 'Target')
    
    Returns:
        Diccionario con los mejores hiperparámetros encontrados
    """
    if features is None:
        logger.error("[ERROR] Se requiere especificar las features para optimizar")
        return {
            'n_estimators': 100,
            'max_depth': 8,
            'min_samples_leaf': 5,
            'max_features': 'sqrt'
        }
        
    try:
        logger.info("\n[OPTIM] ===================================")
        logger.info("[OPTIM] INICIANDO OPTIMIZACIÓN DE HIPERPARÁMETROS")
        logger.info("[OPTIM] ===================================")
        
        # Preparar datos
        X = datos[features].copy()
        y = datos[target].copy()
        
        # Eliminar valores nulos
        mask = ~(X.isnull().any(axis=1) | y.isnull())
        X = X[mask]
        y = y[mask]
        
        logger.info(f"[OPTIM] Tamaño del conjunto de optimización: {len(X)} muestras")
        logger.info("[OPTIM] Distribución de clases:")
        logger.info(f"        - Clase 0 (No comprar): {(y == 0).sum()} ({(y == 0).sum()/len(y)*100:.1f}%)")
        logger.info(f"        - Clase 1 (Comprar): {(y == 1).sum()} ({(y == 1).sum()/len(y)*100:.1f}%)")
        
        # Configurar GridSearchCV con TimeSeriesSplit
        # TimeSeriesSplit respeta el orden temporal de los datos
        tscv = TimeSeriesSplit(n_splits=3)
        
        # Modelo base
        rf_base = RandomForestClassifier(
            random_state=42,
            n_jobs=-1,
            class_weight='balanced'
        )
        
        logger.info("\n[OPTIM] Configuración de la búsqueda:")
        logger.info("        - Método: GridSearchCV")
        logger.info("        - Validación: TimeSeriesSplit (3 splits)")
        logger.info("        - Métrica: Accuracy")
        logger.info("        - Parámetros a optimizar:")
        for param, values in param_grid.items():
            logger.info(f"          * {param}: {values}")
        
        # Calcular número total de combinaciones
        total_combinaciones = 1
        for values in param_grid.values():
            total_combinaciones *= len(values)
        
        logger.info(f"\n[OPTIM] Total de combinaciones a probar: {total_combinaciones}")
        logger.info("[OPTIM] Esto puede tomar varios minutos...")
        
        # Ejecutar búsqueda
        grid_search = GridSearchCV(
            estimator=rf_base,
            param_grid=param_grid,
            cv=tscv,
            scoring='accuracy',
            n_jobs=-1,
            verbose=1,
            return_train_score=True
        )
        
        grid_search.fit(X, y)
        
        # Extraer resultados
        best_params = grid_search.best_params_
        best_score = grid_search.best_score_
        
        logger.info("\n[OPTIM] ===================================")
        logger.info("[OPTIM] OPTIMIZACIÓN COMPLETADA")
        logger.info("[OPTIM] ===================================")
        logger.info("[OPTIM] Mejores hiperparámetros encontrados:")
        for param, value in best_params.items():
            logger.info(f"        - {param}: {value}")
        logger.info(f"[OPTIM] Mejor accuracy (CV): {best_score:.4f}")
        
        # Mostrar top 5 mejores configuraciones
        logger.info("\n[OPTIM] Top 5 mejores configuraciones:")
        results_df = pd.DataFrame(grid_search.cv_results_)
        top5 = results_df.nsmallest(5, 'rank_test_score')[['params', 'mean_test_score', 'std_test_score']]
        for idx, row in top5.iterrows():
            logger.info(f"        {row['rank_test_score']}. Score: {row['mean_test_score']:.4f} (+/- {row['std_test_score']:.4f})")
            logger.info(f"           Params: {row['params']}")
        
        return best_params
        
    except Exception as e:
        logger.error(f"[ERROR] Error en optimización de hiperparámetros: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        # Devolver parámetros por defecto en caso de error
        return {
            'n_estimators': 100,
            'max_depth': 8,
            'min_samples_leaf': 5,
            'max_features': 'sqrt'
        }


def entrenar_modelo_ventana(datos: pd.DataFrame, fecha_inicio_train: str, fecha_fin_train: str, 
                           params_optimizados: Optional[Dict] = None,
                           features: Optional[List[str]] = None,
                           target: str = 'Target') -> Optional[RandomForestClassifier]:
    """
    Entrena un RandomForestClassifier usando las features especificadas.
    
    Args:
        datos: DataFrame con características y target
        fecha_inicio_train: Fecha de inicio del período de entrenamiento
        fecha_fin_train: Fecha de fin del período de entrenamiento
        params_optimizados: Diccionario con hiperparámetros optimizados (opcional)
        features: Lista de características a usar (requerido)
        target: Nombre de la columna objetivo (default: 'Target')
    
    Returns:
        Modelo entrenado o None si hay error
    """
    if features is None:
        logger.error("[ERROR] Se requiere especificar las features para entrenar el modelo")
        return None
        
    try:
        # Filtrar datos para el período de entrenamiento
        datos_train = datos.loc[fecha_inicio_train:fecha_fin_train].copy()
        
        if len(datos_train) < 50:  # Mínimo de datos para entrenar
            logger.warning(f"[WARNING] Pocos datos para entrenar: {len(datos_train)} registros")
            return None
        
        # Preparar características y target
        X_train = datos_train[features].copy()
        y_train = datos_train[target].copy()
        
        # Verificar que no hay valores nulos
        if X_train.isnull().any().any() or y_train.isnull().any():
            logger.warning("[WARNING] Valores nulos detectados, eliminando...")
            mask = ~(X_train.isnull().any(axis=1) | y_train.isnull())
            X_train = X_train[mask]
            y_train = y_train[mask]
        
        if len(X_train) == 0:
            logger.error("[ERROR] No hay datos válidos para entrenar")
            return None
        
        # Usar parámetros optimizados si están disponibles, sino usar valores por defecto
        if params_optimizados is not None:
            logger.info("[MODEL] ✅ Usando hiperparámetros OPTIMIZADOS:")
            for param, value in params_optimizados.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            modelo = RandomForestClassifier(
                n_estimators=params_optimizados.get('n_estimators', 100),
                max_depth=params_optimizados.get('max_depth', 8),
                min_samples_leaf=params_optimizados.get('min_samples_leaf', 5),
                max_features=params_optimizados.get('max_features', 'sqrt'),
                random_state=42,
                n_jobs=-1,
                class_weight='balanced'
            )
        else:
            # Parámetros por defecto originales
            logger.warning("[MODEL] ⚠️ Usando hiperparámetros POR DEFECTO:")
            default_params = {
                'n_estimators': 100,
                'max_depth': 8,
                'min_samples_split': 10,
                'min_samples_leaf': 5
            }
            for param, value in default_params.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            modelo = RandomForestClassifier(
                n_estimators=100,
                max_depth=8,
                min_samples_split=10,
                min_samples_leaf=5,
                random_state=42,
                n_jobs=-1,
                class_weight='balanced'
            )
        
        logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo...")
        modelo.fit(X_train, y_train)
        
        # Calcular accuracy en el conjunto de entrenamiento
        y_pred_train = modelo.predict(X_train)
        accuracy_train = accuracy_score(y_train, y_pred_train)
        
        logger.info(f"[MODEL] ✅ Modelo RandomForest entrenado con {len(X_train)} muestras")
        logger.info(f"[MODEL] Accuracy en entrenamiento: {accuracy_train:.4f}")
        
        # Verificar y loggear los hiperparámetros que realmente se usaron
        logger.info("[MODEL] 📋 Hiperparámetros realmente utilizados en el entrenamiento:")
        params_usados = modelo.get_params()
        params_clave = ['n_estimators', 'max_depth', 'min_samples_split', 'min_samples_leaf', 'max_features']
        for param in params_clave:
            if param in params_usados:
                logger.info(f"[MODEL]    - {param}: {params_usados[param]}")
        
        return modelo
        
    except Exception as e:
        logger.error(f"[ERROR] Error entrenando modelo: {str(e)}")
        return None


def predecir_ventana(modelo: Union[RandomForestClassifier, xgb.XGBClassifier], datos: pd.DataFrame, 
                    fecha_inicio_test: str, fecha_fin_test: str,
                    features: Optional[List[str]] = None) -> Optional[pd.Series]:
    """
    Realiza predicciones binarias para un período específico.
    
    Args:
        modelo: Modelo entrenado
        datos: DataFrame con características
        fecha_inicio_test: Fecha de inicio del período de prueba
        fecha_fin_test: Fecha de fin del período de prueba
        features: Lista de características a usar (requerido)
    
    Returns:
        Serie con predicciones binarias (0 o 1) o None si hay error
    """
    if features is None:
        logger.error("[ERROR] Se requiere especificar las features para predecir")
        return None
        
    try:
        # Filtrar datos para el período de prueba
        datos_test = datos.loc[fecha_inicio_test:fecha_fin_test].copy()
        
        if len(datos_test) == 0:
            logger.warning(f"[WARNING] No hay datos para el período {fecha_inicio_test} a {fecha_fin_test}")
            return None
        
        # Preparar características
        X_test = datos_test[features].copy()
        
        # Verificar que no hay valores nulos
        if X_test.isnull().any().any():
            logger.warning("[WARNING] Valores nulos en datos de prueba, rellenando con 0")
            X_test = X_test.fillna(0)
        
        # Realizar predicciones binarias
        predicciones = modelo.predict(X_test)
        
        # Crear serie con las predicciones
        serie_predicciones = pd.Series(predicciones, index=datos_test.index, name='Prediccion')
        
        logger.info(f"[PREDICT] Predicciones generadas: {len(serie_predicciones)} registros")
        
        return serie_predicciones
        
    except Exception as e:
        logger.error(f"[ERROR] Error realizando predicciones: {str(e)}")
        return None


def guardar_modelo(modelo: Union[RandomForestClassifier, xgb.XGBClassifier], 
                   ruta_archivo: str, 
                   metadata: Optional[Dict] = None,
                   features: Optional[List[str]] = None,
                   target: str = 'Target') -> None:
    """
    Guarda un modelo entrenado en el disco usando joblib.
    
    Siempre guarda en el directorio models/. Si la ruta no incluye 'models/',
    se ajustará automáticamente para guardar en models/.
    
    Args:
        modelo: Modelo entrenado (RandomForest o XGBoost)
        ruta_archivo: Ruta donde guardar el modelo. Si no incluye 'models/', se ajustará automáticamente.
                     (ej: 'models/bz_alpha_model.joblib' o 'bz_alpha_model.joblib')
        metadata: Diccionario opcional con información adicional (fecha, métricas, parámetros)
        features: Lista de características usadas en el modelo
        target: Nombre de la columna objetivo
    
    Returns:
        None
    """
    try:
        # Asegurar que el archivo se guarde siempre en models/
        if 'models' not in ruta_archivo:
            # Si la ruta no incluye models/, extraer solo el nombre del archivo y ponerlo en models/
            nombre_archivo = os.path.basename(ruta_archivo)
            ruta_archivo = os.path.join('models', nombre_archivo)
            logger.info(f"[MODEL] Ruta ajustada para guardar en models/: {ruta_archivo}")
        
        # Crear directorio models/ si no existe
        directorio = os.path.dirname(ruta_archivo)
        if directorio and not os.path.exists(directorio):
            os.makedirs(directorio, exist_ok=True)
            logger.info(f"[MODEL] Directorio creado: {directorio}/")
        
        # Preparar objeto a guardar
        modelo_a_guardar = {
            'modelo': modelo,
            'metadata': metadata or {},
            'features': features or [],
            'target': target
        }
        
        # Guardar modelo usando joblib
        joblib.dump(modelo_a_guardar, ruta_archivo, compress=3)
        
        # Calcular tamaño del archivo
        tamaño_mb = os.path.getsize(ruta_archivo) / (1024 * 1024)
        
        logger.info(f"[MODEL] ✅ Modelo guardado exitosamente")
        logger.info(f"[MODEL] Ruta: {ruta_archivo}")
        logger.info(f"[MODEL] Tamaño: {tamaño_mb:.2f} MB")
        
        if metadata:
            logger.info("[MODEL] Metadata guardada:")
            for key, value in metadata.items():
                logger.info(f"        - {key}: {value}")
        
    except Exception as e:
        logger.error(f"[ERROR] Error guardando modelo: {str(e)}")
        raise


def cargar_modelo(ruta_archivo: str, 
                  expected_features: Optional[List[str]] = None) -> Union[RandomForestClassifier, xgb.XGBClassifier, None]:
    """
    Carga un modelo previamente guardado desde el disco.
    
    Args:
        ruta_archivo: Ruta completa del archivo del modelo (ej: 'models/bz_alpha_model.joblib')
        expected_features: Lista de features esperadas para validar compatibilidad
    
    Returns:
        Modelo cargado o None si hay error
    """
    try:
        if not os.path.exists(ruta_archivo):
            logger.error(f"[ERROR] El archivo no existe: {ruta_archivo}")
            return None
        
        # Cargar modelo usando joblib
        logger.info(f"[MODEL] Cargando modelo desde: {ruta_archivo}")
        modelo_cargado = joblib.load(ruta_archivo)
        
        # Extraer componentes
        modelo = modelo_cargado.get('modelo')
        metadata = modelo_cargado.get('metadata', {})
        features = modelo_cargado.get('features', [])
        target = modelo_cargado.get('target', '')
        
        # Calcular tamaño del archivo
        tamaño_mb = os.path.getsize(ruta_archivo) / (1024 * 1024)
        
        logger.info(f"[MODEL] ✅ Modelo cargado exitosamente")
        logger.info(f"[MODEL] Tamaño: {tamaño_mb:.2f} MB")
        logger.info(f"[MODEL] Features: {len(features)} características")
        logger.info(f"[MODEL] Target: {target}")
        
        if metadata:
            logger.info("[MODEL] Metadata del modelo:")
            for key, value in metadata.items():
                logger.info(f"        - {key}: {value}")
        
        # Validar que las features coinciden con las esperadas
        if expected_features and features != expected_features:
            logger.warning("[WARNING] Las features del modelo cargado no coinciden con las esperadas")
            logger.warning(f"[WARNING] Esperadas: {expected_features}")
            logger.warning(f"[WARNING] En el modelo: {features}")
        
        return modelo
        
    except Exception as e:
        logger.error(f"[ERROR] Error cargando modelo: {str(e)}")
        return None