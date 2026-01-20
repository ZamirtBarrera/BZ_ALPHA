"""
BZ Alpha - Entrenador de Modelos
Módulo para entrenar modelos de machine learning.
"""

import pandas as pd
import joblib
import os
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.metrics import accuracy_score, classification_report, precision_score
from typing import Optional, Dict, List, Union, Tuple, Any
import xgboost as xgb
from src.core.logger_config import get_logger
from src.strategies.btc_swing_v1.feature_selector import FeatureSelector

# Obtener logger configurado
logger = get_logger()


# ============================================================================
# FUNCIÓN OBJETIVO ASIMÉTRICA PERSONALIZADA
# ============================================================================

def asymmetric_focal_loss(y_pred: np.ndarray, dtrain: xgb.DMatrix) -> Tuple[np.ndarray, np.ndarray]:
    """
    Función objetivo personalizada para XGBoost que penaliza agresivamente los falsos positivos.
    
    En trading, un falso positivo (predecir compra cuando el precio baja) es mucho más costoso
    que un falso negativo (perderse una subida). Esta función aplica una penalización asimétrica.
    
    Args:
        y_pred: Array con las predicciones en formato raw (antes de softmax)
                Shape: (n_samples * n_classes,) - XGBoost aplana el array
        dtrain: DMatrix de XGBoost con las etiquetas verdaderas
    
    Returns:
        Tuple (grad, hess):
        - grad: Gradiente de la función de pérdida (shape: n_samples * n_classes)
        - hess: Hessiano (segunda derivada) de la función de pérdida (shape: n_samples * n_classes)
    """
    # Parámetros de la función asimétrica
    alpha = 2.0  # Multiplicador de penalización para falsos positivos (Long mal predicho)
    gamma = 1.5  # Factor de focalización (enfoca en ejemplos difíciles)
    
    # Obtener etiquetas verdaderas del DMatrix
    y_true = dtrain.get_label().astype(int)
    n_samples = len(y_true)
    n_classes = 3
    
    # Reshape y_pred a (n_samples, n_classes)
    y_pred_reshaped = y_pred.reshape(n_samples, n_classes)
    
    # Convertir predicciones raw a probabilidades usando softmax
    # Evitar overflow restringiendo el rango
    y_pred_shifted = y_pred_reshaped - np.max(y_pred_reshaped, axis=1, keepdims=True)
    exp_pred = np.exp(y_pred_shifted)
    probs = exp_pred / (np.sum(exp_pred, axis=1, keepdims=True) + 1e-15)
    
    # Inicializar gradiente y hessiano
    grad = np.zeros_like(y_pred_reshaped)
    hess = np.zeros_like(y_pred_reshaped)
    
    # Convertir y_true a one-hot encoding
    y_true_onehot = np.zeros((n_samples, n_classes))
    for i, label in enumerate(y_true):
        y_true_onehot[i, int(label)] = 1.0
    
    # Calcular gradiente y hessiano para cada clase
    for c in range(n_classes):
        # Probabilidad de la clase c
        p_c = probs[:, c]
        y_c = y_true_onehot[:, c]
        
        # Aplicar penalización asimétrica para falsos positivos en Long (clase 1)
        if c == 1:  # Clase Long
            # Si predice Long pero la verdad NO es Long, aplicar penalización alpha
            false_positive_mask = (p_c > 0.5) & (y_c == 0)
            penalty = np.where(false_positive_mask, alpha, 1.0)
        else:
            penalty = np.ones(n_samples)
        
        # Aplicar focal loss para enfocarse en ejemplos difíciles
        focal_weight = (1 - p_c) ** gamma
        
        # Gradiente: derivada de la pérdida (cross-entropy modificado)
        grad[:, c] = (p_c - y_c) * penalty * focal_weight
        
        # Hessiano: segunda derivada (aproximación)
        hess[:, c] = p_c * (1 - p_c) * penalty * focal_weight * (1 + gamma * (1 - p_c))
    
    # Aplanar para devolver en formato que XGBoost espera
    return grad.flatten(), hess.flatten()


def optimizar_umbral_precision(
    modelo: xgb.XGBClassifier, 
    X_val: pd.DataFrame, 
    y_val: pd.Series, 
    clase_target: int = 1
) -> float:
    """
    Optimiza el umbral de decisión para maximizar la Precision de la clase objetivo.
    
    Busca el mejor umbral en el rango [0.3, 0.9] con paso de 0.01 para maximizar
    la precisión de la clase objetivo (por defecto Long=1).
    
    Args:
        modelo: Modelo XGBoost entrenado
        X_val: Características del conjunto de validación
        y_val: Etiquetas verdaderas del conjunto de validación
        clase_target: Clase para la cual optimizar el umbral (default: 1 = Long)
    
    Returns:
        Mejor umbral encontrado (0.0 a 1.0). Si hay error, retorna 0.5 por defecto.
    """
    try:
        # Obtener probabilidades predichas
        y_proba = modelo.predict_proba(X_val)
        
        # Probabilidades de la clase objetivo (Long)
        proba_target = y_proba[:, clase_target]
        
        # Crear máscara binaria: 1 si la verdad es la clase objetivo, 0 si no
        y_true_binary = (y_val == clase_target).astype(int)
        
        # Buscar mejor umbral en el rango [0.3, 0.9] con paso de 0.01
        best_threshold = 0.5
        best_precision = 0.0
        
        thresholds = np.arange(0.3, 0.9, 0.01)
        
        for threshold in thresholds:
            # Predicciones binarias con este umbral
            y_pred_binary = (proba_target >= threshold).astype(int)
            
            # Calcular precision (evitar división por cero)
            if y_pred_binary.sum() > 0:
                precision = precision_score(y_true_binary, y_pred_binary, zero_division=0)
                
                if precision > best_precision:
                    best_precision = precision
                    best_threshold = threshold
        
        logger.info(f"[THRESHOLD] Umbral optimizado para clase {clase_target} (Long): {best_threshold:.3f}")
        logger.info(f"[THRESHOLD] Precision alcanzada: {best_precision:.3f}")
        
        return best_threshold
        
    except Exception as e:
        logger.warning(f"[WARNING] Error optimizando umbral, usando 0.5 por defecto: {str(e)}")
        return 0.5


def entrenar_modelo_xgboost(
    datos: pd.DataFrame, 
    fecha_inicio_train: str, 
    fecha_fin_train: str,
    params_optimizados: Optional[Dict[str, Any]] = None,
    features: Optional[List[str]] = None,
    target: str = 'Target',
    custom_params: Optional[Dict[str, Any]] = None,
    use_asymmetric_loss: bool = True,
    fecha_inicio_val: Optional[str] = None,
    fecha_fin_val: Optional[str] = None
) -> Tuple[Optional[xgb.XGBClassifier], Optional[float]]:
    """
    Entrena un XGBClassifier usando las features especificadas.
    
    Soporta entrenamiento con hiperparámetros optimizados, personalizados o por defecto.
    Puede usar una función objetivo asimétrica personalizada para penalizar falsos positivos.
    Opcionalmente optimiza el umbral de decisión usando un conjunto de validación.
    
    Args:
        datos: DataFrame con características y target
        fecha_inicio_train: Fecha de inicio del período de entrenamiento (formato string)
        fecha_fin_train: Fecha de fin del período de entrenamiento (formato string)
        params_optimizados: Diccionario con hiperparámetros optimizados por Optuna (opcional)
        features: Lista de características a usar. Requerido.
        target: Nombre de la columna objetivo (default: 'Target')
        custom_params: Diccionario con hiperparámetros manuales (opcional). 
                      Si existe, tiene prioridad sobre params_optimizados.
        use_asymmetric_loss: Si True, usa función objetivo asimétrica personalizada 
                            que penaliza falsos positivos (default: True)
        fecha_inicio_val: Fecha de inicio del conjunto de validación para optimizar 
                         umbral (opcional)
        fecha_fin_val: Fecha de fin del conjunto de validación para optimizar 
                     umbral (opcional)
    
    Returns:
        Tuple (modelo, umbral_optimizado, selected_features):
        - modelo: Modelo XGBClassifier entrenado o None si hay error
        - umbral_optimizado: Umbral optimizado para clase Long (1) o 0.5 por defecto
        - selected_features: Lista con las características seleccionadas por el FeatureSelector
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
        
        # ========================================================================
        # SMART FEATURE SELECTION: Seleccionar las mejores features usando RFE
        # ========================================================================
        logger.info("\n" + "=" * 70)
        logger.info("[FEATURE_SELECTION] Aplicando selección inteligente de features...")
        logger.info("=" * 70)
        
        # Instanciar FeatureSelector
        feature_selector = FeatureSelector(
            model_type='xgboost',  # Usar XGBoost ligero para selección
            n_estimators=50,       # Modelo ligero para selección rápida
            max_depth=4,           # Profundidad moderada
            random_state=42
        )
        
        # Seleccionar las mejores features (por defecto 20)
        n_features_select = 20  # Número de features a seleccionar
        selected_features = feature_selector.select_best_features(
            X_train=X_train,
            y_train=y_train,
            n_features=n_features_select
        )
        
        # Filtrar X_train para mantener solo las features seleccionadas
        X_train = X_train[selected_features].copy()
        logger.info(f"[FEATURE_SELECTION] ✅ X_train filtrado: {len(X_train.columns)} features seleccionadas")
        
        # Actualizar la lista de features para que contenga solo las seleccionadas
        # (Esto se usará al guardar el modelo)
        features = selected_features.copy()
        
        # Verificar distribución de clases para clasificación ternaria
        clases_unicas = sorted(y_train.unique())
        logger.info(f"[MODEL] Clases detectadas en el target: {clases_unicas}")
        logger.info("[MODEL] Distribución de clases:")
        for clase in clases_unicas:
            count = (y_train == clase).sum()
            porcentaje = count / len(y_train) * 100
            clase_nombre = {0: "Neutral", 1: "Long", 2: "Short"}.get(clase, f"Clase_{clase}")
            logger.info(f"        - {clase_nombre} ({clase}): {count} ({porcentaje:.1f}%)")
        
        # Calcular pesos de clases para favorecer Long y Short sobre Neutral (Configuración Agresiva V2)
        # El peso se calcula como: total_samples / (n_classes * samples_per_class)
        # Ajustamos para dar más peso a Long (1) y Short (2) que a Neutral (0)
        total_samples = len(y_train)
        n_clases = len(clases_unicas)
        class_weights = {}
        for clase in clases_unicas:
            samples_clase = (y_train == clase).sum()
            if samples_clase > 0:
                peso_base = total_samples / (n_clases * samples_clase)
                # Ajuste agresivo: Neutral tiene peso 1.0, Long y Short tienen peso 1.5x
                if clase == 0:  # Neutral
                    class_weights[clase] = 1.0
                else:  # Long o Short
                    class_weights[clase] = peso_base * 1.5
            else:
                class_weights[clase] = 1.0
        
        logger.info("[MODEL] Pesos de clases calculados (favoreciendo Long/Short):")
        for clase, peso in class_weights.items():
            clase_nombre = {0: "Neutral", 1: "Long", 2: "Short"}.get(clase, f"Clase_{clase}")
            logger.info(f"        - {clase_nombre}: {peso:.3f}")
        
        # Preparar conjunto de validación para optimización de umbral (si se proporciona)
        X_val = None
        y_val = None
        umbral_optimizado = None
        
        if fecha_inicio_val and fecha_fin_val:
            try:
                datos_val = datos.loc[fecha_inicio_val:fecha_fin_val].copy()
                if len(datos_val) > 0:
                    # Filtrar X_val con las features seleccionadas
                    X_val = datos_val[selected_features].copy()
                    y_val = datos_val[target].copy()
                    # Eliminar valores nulos
                    mask = ~(X_val.isnull().any(axis=1) | y_val.isnull())
                    X_val = X_val[mask]
                    y_val = y_val[mask]
                    logger.info(f"[MODEL] Conjunto de validación preparado: {len(X_val)} muestras")
                    logger.info(f"[MODEL] Conjunto de validación usando {len(selected_features)} features seleccionadas")
            except Exception as e:
                logger.warning(f"[WARNING] Error preparando conjunto de validación: {str(e)}")
        
        # Crear y entrenar el modelo XGBoost
        # PRIORIDAD: custom_params > params_optimizados > default
        if custom_params is not None:
            logger.info("[MODEL] ⚡ Usando hiperparámetros manuales (Fast Track):")
            for param, value in custom_params.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            # Si usamos función objetivo personalizada, usar API de bajo nivel (xgb.train)
            if use_asymmetric_loss:
                logger.info("[MODEL] 🎯 Usando función objetivo ASIMÉTRICA personalizada (API de bajo nivel)")
                
                # Preparar DMatrix para entrenamiento
                dtrain = xgb.DMatrix(X_train, label=y_train)
                
                # Parámetros para xgb.train (obj es para función personalizada)
                params_train = {
                    'num_class': 3,
                    'eval_metric': 'mlogloss',
                    'max_depth': custom_params.get('max_depth', 4) if custom_params else 4,
                    'learning_rate': custom_params.get('learning_rate', 0.05) if custom_params else 0.05,
                    'subsample': custom_params.get('subsample', 0.8) if custom_params else 0.8,
                    'colsample_bytree': custom_params.get('colsample_bytree', 0.8) if custom_params else 0.8,
                    'random_state': 42
                }
                
                # Entrenar con API de bajo nivel usando obj para función personalizada
                booster = xgb.train(
                    params_train,
                    dtrain,
                    num_boost_round=custom_params.get('n_estimators', 100) if custom_params else 100,
                    obj=asymmetric_focal_loss  # Función objetivo personalizada
                )
                
                # Convertir a XGBClassifier para compatibilidad
                # Crear modelo base y entrenarlo brevemente para inicializar atributos
                modelo_base = xgb.XGBClassifier(
                    n_estimators=1,  # Mínimo para inicializar
                    max_depth=params_train['max_depth'],
                    learning_rate=params_train['learning_rate'],
                    objective='multi:softmax',
                    num_class=3,
                    random_state=42
                )
                modelo_base.fit(X_train.iloc[:min(10, len(X_train))], y_train.iloc[:min(10, len(y_train))])
                # Reemplazar el booster con el entrenado con función personalizada
                modelo_base._Booster = booster
                modelo = modelo_base
            else:
                params_fijos = {
                    'objective': 'multi:softmax',
                    'num_class': 3,
                    'eval_metric': 'mlogloss',
                    'random_state': 42,
                    'n_jobs': -1
                }
                params_finales = {**custom_params, **params_fijos}
                modelo = xgb.XGBClassifier(**params_finales)
                # Aplicar pesos de clases si el modelo lo soporta
                try:
                    sample_weights = y_train.map(class_weights).values
                    logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo con pesos de clases...")
                    modelo.fit(X_train, y_train, sample_weight=sample_weights)
                except Exception as e:
                    logger.warning(f"[WARNING] No se pudieron aplicar pesos de clases: {str(e)}")
                    logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo sin pesos...")
                    modelo.fit(X_train, y_train)
        elif params_optimizados is not None:
            logger.info("[MODEL] ✅ Usando hiperparámetros OPTIMIZADOS por Optuna:")
            for param, value in params_optimizados.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            # Si usamos función objetivo personalizada, usar API de bajo nivel
            if use_asymmetric_loss:
                logger.info("[MODEL] 🎯 Usando función objetivo ASIMÉTRICA personalizada (API de bajo nivel)")
                
                # Preparar DMatrix
                dtrain = xgb.DMatrix(X_train, label=y_train)
                
                # Parámetros para xgb.train (obj es para función personalizada)
                params_train = {
                    'num_class': 3,
                    'eval_metric': 'mlogloss',
                    'max_depth': params_optimizados.get('max_depth', 8),
                    'learning_rate': params_optimizados.get('learning_rate', 0.1),
                    'subsample': params_optimizados.get('subsample', 0.9),
                    'colsample_bytree': params_optimizados.get('colsample_bytree', 0.9),
                    'gamma': params_optimizados.get('gamma', 0.1),
                    'min_child_weight': params_optimizados.get('min_child_weight', 1),
                    'reg_alpha': params_optimizados.get('reg_alpha', 0.1),
                    'reg_lambda': params_optimizados.get('reg_lambda', 1.0),
                    'random_state': 42
                }
                
                # Entrenar con API de bajo nivel usando obj para función personalizada
                booster = xgb.train(
                    params_train,
                    dtrain,
                    num_boost_round=params_optimizados.get('n_estimators', 100),
                    obj=asymmetric_focal_loss  # Función objetivo personalizada
                )
                
                # Convertir a XGBClassifier para compatibilidad
                # Crear modelo base y entrenarlo brevemente para inicializar atributos
                modelo_base = xgb.XGBClassifier(
                    n_estimators=1,  # Mínimo para inicializar
                    max_depth=params_train['max_depth'],
                    learning_rate=params_train['learning_rate'],
                    objective='multi:softmax',
                    num_class=3,
                    random_state=42
                )
                modelo_base.fit(X_train.iloc[:min(10, len(X_train))], y_train.iloc[:min(10, len(y_train))])
                # Reemplazar el booster con el entrenado con función personalizada
                modelo_base._Booster = booster
                modelo = modelo_base
            else:
                params_fijos = {
                    'objective': 'multi:softmax',
                    'num_class': 3,
                    'eval_metric': 'mlogloss',
                    'random_state': 42,
                    'n_jobs': -1
                }
                params_finales = {**params_optimizados, **params_fijos}
                modelo = xgb.XGBClassifier(**params_finales)
                # Aplicar pesos de clases si el modelo lo soporta
                try:
                    sample_weights = y_train.map(class_weights).values
                    logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo con pesos de clases...")
                    modelo.fit(X_train, y_train, sample_weight=sample_weights)
                except Exception as e:
                    logger.warning(f"[WARNING] No se pudieron aplicar pesos de clases: {str(e)}")
                    logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo sin pesos...")
                    modelo.fit(X_train, y_train)
        else:
            # Configuración Agresiva V2: Hiperparámetros por defecto optimizados para mayor agresividad
            logger.warning("[MODEL] ⚠️ Usando hiperparámetros POR DEFECTO - Configuración Agresiva V2:")
            default_params = {
                'n_estimators': 100,
                'max_depth': 8,  # Aumentado de 5 a 8 para detectar patrones más complejos
                'learning_rate': 0.1,
                'subsample': 0.9,  # Aumentado de 0.8 a 0.9 para usar más información
                'colsample_bytree': 0.9,  # Aumentado de 0.8 a 0.9 para usar más features
                'gamma': 0.1,  # Reducido para ser menos estricto al dividir nodos
                'min_child_weight': 1,  # Reducido para permitir entrar con menos confirmación
                'reg_alpha': 0.1,  # Regularización L1 ligera
                'reg_lambda': 1.0  # Regularización L2 estándar
            }
            for param, value in default_params.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            if use_asymmetric_loss:
                logger.info("[MODEL] 🎯 Usando función objetivo ASIMÉTRICA personalizada (API de bajo nivel)")
                
                # Preparar DMatrix
                dtrain = xgb.DMatrix(X_train, label=y_train)
                
                # Parámetros para xgb.train (obj es para función personalizada)
                params_train = {
                    'num_class': 3,
                    'eval_metric': 'mlogloss',
                    'max_depth': 8,
                    'learning_rate': 0.1,
                    'subsample': 0.9,
                    'colsample_bytree': 0.9,
                    'gamma': 0.1,
                    'min_child_weight': 1,
                    'reg_alpha': 0.1,
                    'reg_lambda': 1.0,
                    'random_state': 42
                }
                
                # Entrenar con API de bajo nivel usando obj para función personalizada
                booster = xgb.train(
                    params_train,
                    dtrain,
                    num_boost_round=100,
                    obj=asymmetric_focal_loss  # Función objetivo personalizada
                )
                
                # Convertir a XGBClassifier para compatibilidad
                # Crear modelo base y entrenarlo brevemente para inicializar atributos
                modelo_base = xgb.XGBClassifier(
                    n_estimators=1,  # Mínimo para inicializar
                    max_depth=params_train['max_depth'],
                    learning_rate=params_train['learning_rate'],
                    objective='multi:softmax',
                    num_class=3,
                    random_state=42
                )
                modelo_base.fit(X_train.iloc[:min(10, len(X_train))], y_train.iloc[:min(10, len(y_train))])
                # Reemplazar el booster con el entrenado con función personalizada
                modelo_base._Booster = booster
                modelo = modelo_base
            else:
                modelo = xgb.XGBClassifier(
                    n_estimators=100,
                    max_depth=8,
                    learning_rate=0.1,
                    subsample=0.9,
                    colsample_bytree=0.9,
                    gamma=0.1,
                    min_child_weight=1,
                    reg_alpha=0.1,
                    reg_lambda=1.0,
                    objective='multi:softmax',
                    num_class=3,
                    eval_metric='mlogloss',
                    random_state=42,
                    n_jobs=-1
                )
                # Aplicar pesos de clases si el modelo lo soporta
                try:
                    sample_weights = y_train.map(class_weights).values
                    logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo con pesos de clases...")
                    modelo.fit(X_train, y_train, sample_weight=sample_weights)
                except Exception as e:
                    logger.warning(f"[WARNING] No se pudieron aplicar pesos de clases: {str(e)}")
                    logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo sin pesos...")
                    modelo.fit(X_train, y_train)
        
        # Calcular accuracy en el conjunto de entrenamiento
        y_pred_train = modelo.predict(X_train)
        accuracy_train = accuracy_score(y_train, y_pred_train)
        
        logger.info(f"[MODEL] ✅ XGBoost entrenado con {len(X_train)} muestras")
        logger.info(f"[MODEL] Accuracy en entrenamiento: {accuracy_train:.4f}")
        
        # Mostrar reporte de clasificación para las 3 clases
        try:
            report = classification_report(y_train, y_pred_train, 
                                         target_names=['Neutral', 'Long', 'Short'],
                                         output_dict=True, zero_division=0)
            logger.info("[MODEL] 📊 Métricas por clase (Configuración Agresiva V2):")
            for clase in ['Neutral', 'Long', 'Short']:
                if clase in report:
                    precision = report[clase]['precision']
                    recall = report[clase]['recall']
                    f1 = report[clase]['f1-score']
                    support = report[clase]['support']
                    logger.info(
                        f"        - {clase}: Precision={precision:.3f}, "
                        f"Recall={recall:.3f}, F1={f1:.3f}, "
                        f"Support={int(support)}"
                    )
        except Exception as e:
            logger.warning(f"[WARNING] No se pudo generar reporte detallado: {str(e)}")
        
        # Verificar y loggear los hiperparámetros que realmente se usaron
        logger.info("[MODEL] 📋 Hiperparámetros realmente utilizados en el entrenamiento:")
        params_usados = modelo.get_params()
        params_clave = ['n_estimators', 'max_depth', 'learning_rate', 'subsample', 
                        'colsample_bytree', 'min_child_weight', 'gamma', 'reg_alpha', 'reg_lambda',
                        'objective', 'num_class']
        for param in params_clave:
            if param in params_usados:
                obj_value = params_usados[param]
                if callable(obj_value):
                    logger.info(f"[MODEL]    - {param}: <función personalizada: asymmetric_focal_loss>")
                else:
                    logger.info(f"[MODEL]    - {param}: {obj_value}")
        
        # Optimizar umbral si hay conjunto de validación
        if X_val is not None and y_val is not None and len(X_val) > 0:
            logger.info("[MODEL] 🔍 Optimizando umbral para maximizar Precision de clase Long...")
            umbral_optimizado = optimizar_umbral_precision(modelo, X_val, y_val, clase_target=1)
        else:
            logger.info("[MODEL] ⚠️ No se proporcionó conjunto de validación, usando umbral por defecto 0.5")
            umbral_optimizado = 0.5
        
        # Retornar modelo, umbral y features seleccionadas
        return modelo, umbral_optimizado, features
        
    except Exception as e:
        logger.error(f"[ERROR] Error entrenando modelo XGBoost: {str(e)}")
        return None, None, None


def analizar_importancia_features(
    modelo: Union[RandomForestClassifier, xgb.XGBClassifier], 
    features: List[str]
) -> pd.DataFrame:
    """
    Analiza la importancia de cada característica en el modelo entrenado.
    
    Extrae las importancias de las features del modelo y las ordena de mayor
    a menor importancia.
    
    Args:
        modelo: Modelo entrenado (RandomForestClassifier o XGBClassifier)
        features: Lista con nombres de las características (debe coincidir con
                 el orden usado en el entrenamiento)
    
    Returns:
        DataFrame con columnas 'Característica' e 'Importancia', ordenado por
        importancia descendente. Retorna DataFrame vacío si hay error.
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


def optimizar_hiperparametros(
    datos: pd.DataFrame, 
    param_grid: Dict[str, List[Any]],
    features: Optional[List[str]] = None,
    target: str = 'Target'
) -> Dict[str, Any]:
    """
    Optimiza los hiperparámetros del RandomForestClassifier usando GridSearchCV.
    
    Utiliza validación cruzada temporal (TimeSeriesSplit) para respetar el orden
    cronológico de los datos y evitar data leakage.
    
    Args:
        datos: DataFrame con características y target (subconjunto para optimización)
        param_grid: Diccionario con la grilla de parámetros a probar.
                   Ejemplo: {'n_estimators': [100, 200], 'max_depth': [5, 8]}
        features: Lista de características a usar. Si es None, retorna parámetros
                 por defecto.
        target: Nombre de la columna objetivo (default: 'Target')
    
    Returns:
        Diccionario con los mejores hiperparámetros encontrados por GridSearchCV.
        Si hay error, retorna parámetros por defecto.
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
        clases_unicas = sorted(y.unique())
        for clase in clases_unicas:
            count = (y == clase).sum()
            porcentaje = count / len(y) * 100
            clase_nombre = {0: "Neutral", 1: "Long", 2: "Short"}.get(clase, f"Clase_{clase}")
            logger.info(f"        - {clase_nombre} ({clase}): {count} ({porcentaje:.1f}%)")
        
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
            logger.info(
                f"        {row['rank_test_score']}. Score: "
                f"{row['mean_test_score']:.4f} "
                f"(+/- {row['std_test_score']:.4f})"
            )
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


def entrenar_modelo_ventana(
    datos: pd.DataFrame, 
    fecha_inicio_train: str, 
    fecha_fin_train: str, 
    params_optimizados: Optional[Dict[str, Any]] = None,
    features: Optional[List[str]] = None,
    target: str = 'Target'
) -> Optional[RandomForestClassifier]:
    """
    Entrena un RandomForestClassifier usando las features especificadas.
    
    Utiliza pesos de clases personalizados para favorecer Long y Short sobre Neutral.
    Soporta hiperparámetros optimizados o valores por defecto.
    
    Args:
        datos: DataFrame con características y target
        fecha_inicio_train: Fecha de inicio del período de entrenamiento (formato string)
        fecha_fin_train: Fecha de fin del período de entrenamiento (formato string)
        params_optimizados: Diccionario con hiperparámetros optimizados (opcional)
        features: Lista de características a usar. Requerido.
        target: Nombre de la columna objetivo (default: 'Target')
    
    Returns:
        Modelo RandomForestClassifier entrenado o None si hay error o datos insuficientes.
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
        
        # Verificar distribución de clases para clasificación ternaria
        clases_unicas = sorted(y_train.unique())
        logger.info(f"[MODEL] Clases detectadas en el target: {clases_unicas}")
        logger.info("[MODEL] Distribución de clases:")
        for clase in clases_unicas:
            count = (y_train == clase).sum()
            porcentaje = count / len(y_train) * 100
            clase_nombre = {0: "Neutral", 1: "Long", 2: "Short"}.get(clase, f"Clase_{clase}")
            logger.info(f"        - {clase_nombre} ({clase}): {count} ({porcentaje:.1f}%)")
        
        # Calcular pesos de clases para favorecer Long y Short sobre Neutral (Configuración Agresiva V2)
        total_samples = len(y_train)
        n_clases = len(clases_unicas)
        class_weights_dict = {}
        for clase in clases_unicas:
            samples_clase = (y_train == clase).sum()
            if samples_clase > 0:
                peso_base = total_samples / (n_clases * samples_clase)
                # Ajuste agresivo: Neutral tiene peso 1.0, Long y Short tienen peso 1.5x
                if clase == 0:  # Neutral
                    class_weights_dict[clase] = 1.0
                else:  # Long o Short
                    class_weights_dict[clase] = peso_base * 1.5
            else:
                class_weights_dict[clase] = 1.0
        
        logger.info("[MODEL] Pesos de clases calculados (favoreciendo Long/Short):")
        for clase, peso in class_weights_dict.items():
            clase_nombre = {0: "Neutral", 1: "Long", 2: "Short"}.get(clase, f"Clase_{clase}")
            logger.info(f"        - {clase_nombre}: {peso:.3f}")
        
        # Usar parámetros optimizados si están disponibles, sino usar valores por defecto
        # Configuración Agresiva V2: Hiperparámetros optimizados para aumentar frecuencia de operaciones
        if params_optimizados is not None:
            logger.info("[MODEL] ✅ Usando hiperparámetros OPTIMIZADOS:")
            for param, value in params_optimizados.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            modelo = RandomForestClassifier(
                n_estimators=params_optimizados.get('n_estimators', 200),  # Configuración Agresiva V2: Aumentado a 200
                max_depth=params_optimizados.get('max_depth', 8),
                # Configuración Agresiva V2: Reducido a 2
                min_samples_leaf=params_optimizados.get('min_samples_leaf', 2),
                max_features=params_optimizados.get('max_features', 'sqrt'),
                random_state=42,
                n_jobs=-1,
                class_weight=class_weights_dict  # Configuración Agresiva V2: Pesos personalizados
            )
        else:
            # Configuración Agresiva V2: Parámetros por defecto optimizados para mayor agresividad
            logger.warning("[MODEL] ⚠️ Usando hiperparámetros POR DEFECTO - Configuración Agresiva V2:")
            default_params = {
                'n_estimators': 200,  # Configuración Agresiva V2: Aumentado de 100 a 200 para reducir varianza
                'max_depth': 8,
                'min_samples_split': 10,
                'min_samples_leaf': 2  # Configuración Agresiva V2: Reducido de 5 a 2 para ajustes más finos
            }
            for param, value in default_params.items():
                logger.info(f"[MODEL]    - {param}: {value}")
            
            modelo = RandomForestClassifier(
                n_estimators=200,  # Configuración Agresiva V2: Aumentado para reducir varianza en decisiones agresivas
                max_depth=8,
                min_samples_split=10,
                min_samples_leaf=2,  # Configuración Agresiva V2: Reducido para permitir ajustes más finos
                random_state=42,
                n_jobs=-1,
                # Configuración Agresiva V2: Pesos personalizados para favorecer Long/Short
                class_weight=class_weights_dict
            )
        
        logger.info("[MODEL] 🚀 Iniciando entrenamiento del modelo...")
        modelo.fit(X_train, y_train)
        
        # Calcular accuracy en el conjunto de entrenamiento
        y_pred_train = modelo.predict(X_train)
        accuracy_train = accuracy_score(y_train, y_pred_train)
        
        logger.info(f"[MODEL] ✅ Modelo RandomForest entrenado con {len(X_train)} muestras")
        logger.info(f"[MODEL] Accuracy en entrenamiento: {accuracy_train:.4f}")
        
        # Mostrar reporte de clasificación para las 3 clases
        try:
            report = classification_report(y_train, y_pred_train, 
                                         target_names=['Neutral', 'Long', 'Short'],
                                         output_dict=True, zero_division=0)
            logger.info("[MODEL] 📊 Métricas por clase (Configuración Agresiva V2):")
            for clase in ['Neutral', 'Long', 'Short']:
                if clase in report:
                    precision = report[clase]['precision']
                    recall = report[clase]['recall']
                    f1 = report[clase]['f1-score']
                    support = report[clase]['support']
                    logger.info(
                        f"        - {clase}: Precision={precision:.3f}, "
                        f"Recall={recall:.3f}, F1={f1:.3f}, "
                        f"Support={int(support)}"
                    )
        except Exception as e:
            logger.warning(f"[WARNING] No se pudo generar reporte detallado: {str(e)}")
        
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


def predecir_ventana(
    modelo: Union[RandomForestClassifier, xgb.XGBClassifier], 
    datos: pd.DataFrame, 
    fecha_inicio_test: str, 
    fecha_fin_test: str,
    features: Optional[List[str]] = None,
    umbral_long: float = 0.5
) -> Optional[pd.Series]:
    """
    Realiza predicciones para un período específico usando umbral optimizado.
    
    Para modelos XGBoost, puede usar un umbral optimizado para la clase Long.
    Si la probabilidad de Long >= umbral_long, predice Long. En caso contrario,
    elige entre Neutral y Short según la mayor probabilidad.
    
    Args:
        modelo: Modelo entrenado (RandomForestClassifier o XGBClassifier)
        datos: DataFrame con características
        fecha_inicio_test: Fecha de inicio del período de prueba (formato string)
        fecha_fin_test: Fecha de fin del período de prueba (formato string)
        features: Lista de características a usar. Requerido.
        umbral_long: Umbral para decidir clase Long (1). Si proba[Long] >= umbral_long,
                    predice Long. Default: 0.5
    
    Returns:
        Serie con predicciones (0=Neutral, 1=Long, 2=Short) indexada por fecha,
        o None si hay error o no hay datos para el período.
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
        
        # Si es XGBoost y tenemos umbral optimizado, usar probabilidades
        if isinstance(modelo, xgb.XGBClassifier) and umbral_long != 0.5:
            # Obtener probabilidades
            y_proba = modelo.predict_proba(X_test)
            
            # Aplicar umbral optimizado para clase Long (1)
            proba_long = y_proba[:, 1]  # Probabilidad de clase Long
            
            # Inicializar predicciones con Neutral (0)
            predicciones = np.zeros(len(X_test), dtype=int)
            
            # Si probabilidad de Long >= umbral, predecir Long (1)
            predicciones[proba_long >= umbral_long] = 1
            
            # Para Short (2), usar la clase con mayor probabilidad entre Neutral y Short
            # pero solo si no es Long
            mask_no_long = predicciones == 0
            if mask_no_long.sum() > 0:
                # Entre Neutral (0) y Short (2), elegir el de mayor probabilidad
                proba_neutral = y_proba[:, 0]
                proba_short = y_proba[:, 2]
                predicciones[mask_no_long] = np.where(
                    proba_short[mask_no_long] > proba_neutral[mask_no_long],
                    2,  # Short
                    0   # Neutral
                )
            
            logger.info(f"[PREDICT] Usando umbral optimizado {umbral_long:.3f} para clase Long")
        else:
            # Predicción estándar (sin umbral optimizado)
            predicciones = modelo.predict(X_test)
        
        # Crear serie con las predicciones
        serie_predicciones = pd.Series(predicciones, index=datos_test.index, name='Prediccion')
        
        logger.info(f"[PREDICT] Predicciones generadas: {len(serie_predicciones)} registros")
        
        return serie_predicciones
        
    except Exception as e:
        logger.error(f"[ERROR] Error realizando predicciones: {str(e)}")
        return None


def guardar_modelo(
    modelo: Union[RandomForestClassifier, xgb.XGBClassifier], 
    ruta_archivo: str, 
    metadata: Optional[Dict[str, Any]] = None,
    features: Optional[List[str]] = None,
    target: str = 'Target'
) -> None:
    """
    Guarda un modelo entrenado en el disco usando joblib.
    
    Siempre guarda en el directorio models/. Si la ruta no incluye 'models/',
    se ajustará automáticamente para guardar en models/. El modelo se guarda
    comprimido junto con metadata, features y target.
    
    Args:
        modelo: Modelo entrenado (RandomForestClassifier o XGBClassifier)
        ruta_archivo: Ruta donde guardar el modelo. Si no incluye 'models/', 
                     se ajustará automáticamente.
                     Ejemplo: 'models/bz_alpha_model.joblib' o 'bz_alpha_model.joblib'
        metadata: Diccionario opcional con información adicional (fecha, métricas, 
                 parámetros, etc.)
        features: Lista de características usadas en el modelo
        target: Nombre de la columna objetivo
    
    Returns:
        None
    
    Raises:
        Exception: Si ocurre un error al guardar el modelo.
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


def cargar_modelo(
    ruta_archivo: str, 
    expected_features: Optional[List[str]] = None
) -> Optional[Union[RandomForestClassifier, xgb.XGBClassifier]]:
    """
    Carga un modelo previamente guardado desde el disco.
    
    Valida que el archivo exista y opcionalmente verifica que las features
    del modelo coincidan con las esperadas.
    
    Args:
        ruta_archivo: Ruta completa del archivo del modelo.
                     Ejemplo: 'models/bz_alpha_model.joblib'
        expected_features: Lista de features esperadas para validar compatibilidad.
                          Si se proporciona y no coinciden, se emite un warning.
    
    Returns:
        Modelo cargado (RandomForestClassifier o XGBClassifier) o None si hay error
        o el archivo no existe.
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