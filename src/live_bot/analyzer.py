"""
BZ Alpha - Analyzer para Live Trading
Módulo responsable de cargar el modelo, calcular features, aplicar filtros y generar predicciones.
"""

from typing import Optional, Dict, Any, Tuple
import glob
import os
import joblib
import pandas as pd
from datetime import datetime
import importlib

from src.core.logger_config import get_logger
from src.utils.market_utils import is_market_open

logger = get_logger()


def encontrar_modelo_mas_reciente(asset_name: str) -> Optional[str]:
    """
    Encuentra el modelo más reciente para un activo.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
    
    Returns:
        Ruta al modelo más reciente o None si no se encuentra
    """
    pattern = f"models/bz_alpha_model_{asset_name}.joblib"
    modelos = glob.glob(pattern)
    
    if not modelos:
        logger.error(f"[MODEL] ❌ No se encontró modelo para {asset_name}")
        logger.error(f"[MODEL] Buscando archivos que coincidan con: {pattern}")
        return None
    
    # Ordenar por fecha de modificación (más reciente primero)
    modelo_mas_reciente = max(modelos, key=os.path.getmtime)
    logger.debug(f"[MODEL] Modelo encontrado: {modelo_mas_reciente}")
    
    return modelo_mas_reciente


def cargar_modelo_con_metadata(ruta_modelo: str) -> Optional[Dict[str, Any]]:
    """
    Carga el modelo y extrae toda la información incluyendo metadata.
    
    Args:
        ruta_modelo: Ruta al archivo .joblib
    
    Returns:
        Diccionario con 'modelo', 'metadata', 'features', 'target', 'adx_threshold' o None si hay error
    """
    try:
        logger.debug(f"[MODEL] Cargando modelo desde: {ruta_modelo}")
        modelo_cargado = joblib.load(ruta_modelo)
        
        modelo = modelo_cargado.get('modelo')
        metadata = modelo_cargado.get('metadata', {})
        features = modelo_cargado.get('features', [])
        target = modelo_cargado.get('target', 'Target')
        
        if modelo is None:
            logger.error("[MODEL] ❌ El modelo cargado no contiene un modelo válido")
            return None
        
        # Extraer adx_threshold de los best_params_optuna en metadata
        adx_threshold = None
        if 'best_params_optuna' in metadata and metadata['best_params_optuna']:
            best_params = metadata['best_params_optuna']
            if isinstance(best_params, dict) and 'adx_threshold' in best_params:
                adx_threshold = best_params['adx_threshold']
                logger.debug(f"[MODEL] ADX Threshold extraído: {adx_threshold}")
            else:
                logger.debug("[MODEL] best_params_optuna no contiene adx_threshold")
        else:
            logger.debug("[MODEL] No se encontró best_params_optuna en metadata, usando valor por defecto")
            adx_threshold = 20  # Valor conservador por defecto
        
        if adx_threshold is None:
            adx_threshold = 20  # Fallback a valor por defecto
        
        # Logs de metadata movidos a DEBUG
        logger.debug(f"[MODEL] Features: {len(features)} características")
        logger.debug(f"[MODEL] Target: {target}")
        if metadata:
            logger.debug("[MODEL] Metadata del modelo:")
            for key, value in metadata.items():
                logger.debug(f"        - {key}: {value}")
        
        logger.info("[MODEL] ✅ Modelo cargado")
        
        return {
            'modelo': modelo,
            'metadata': metadata,
            'features': features,
            'target': target,
            'adx_threshold': adx_threshold
        }
        
    except Exception as e:
        logger.error(f"[MODEL] ❌ Error cargando modelo: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def cargar_modulos_estrategia(strategy_name: str) -> Dict[str, object]:
    """
    Carga dinámicamente los módulos core de una estrategia específica.
    """
    try:
        logger.info(f"[STRATEGY] Cargando estrategia: {strategy_name}")
        base_path = f"src.strategies.{strategy_name}"
        feature_engineering = importlib.import_module(f"{base_path}.feature_engineering")
        
        logger.info("[STRATEGY] ✅ Estrategia cargada exitosamente")
        return {
            "feature_engineering": feature_engineering,
        }
    except ModuleNotFoundError as exc:
        logger.error(f"[STRATEGY] ❌ No se encontró la estrategia: {strategy_name}")
        logger.error(f"[STRATEGY] Error: {str(exc)}")
        return {}
    except Exception as exc:
        logger.error(f"[STRATEGY] ❌ Error cargando estrategia: {str(exc)}")
        return {}


def calcular_features(datos_raw: pd.DataFrame, strategy_modules: Dict[str, object], 
                     target_column: str) -> Optional[pd.DataFrame]:
    """
    Calcula las características técnicas usando el módulo de feature engineering.
    
    Args:
        datos_raw: DataFrame con datos OHLCV
        strategy_modules: Diccionario con módulos de la estrategia
        target_column: Nombre de la columna objetivo
    
    Returns:
        DataFrame con features calculadas o None si hay error
    """
    try:
        logger.debug("[FEATURES] Calculando características técnicas...")
        feature_engineering = strategy_modules.get('feature_engineering')
        
        if feature_engineering is None:
            logger.error("[FEATURES] ❌ Módulo feature_engineering no disponible")
            return None
        
        datos_con_features = feature_engineering.crear_caracteristicas(datos_raw, target_column=target_column)
        
        if datos_con_features is None or datos_con_features.empty:
            logger.error("[FEATURES] ❌ No se pudieron calcular las características")
            return None
        
        logger.debug(f"[FEATURES] Features calculadas: {len(datos_con_features.columns)} columnas")
        return datos_con_features
        
    except Exception as e:
        logger.error(f"[FEATURES] ❌ Error calculando features: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def aplicar_filtros(fecha: datetime, datos: pd.DataFrame, adx_threshold: float, ticker: Optional[str] = None) -> Tuple[bool, str]:
    """
    Aplica los filtros de trading (Mercado abierto, Domingo y ADX).
    
    Args:
        fecha: Fecha actual
        datos: DataFrame con datos (debe tener ADX_14)
        adx_threshold: Umbral de ADX del modelo
        ticker: Símbolo del activo (opcional, para verificar mercado abierto)
    
    Returns:
        Tupla (puede_operar: bool, razon: str)
    """
    # Filtro de mercado abierto (solo si se proporciona ticker)
    if ticker:
        mercado_abierto = is_market_open(ticker)
        if not mercado_abierto:
            return False, "Mercado cerrado"
    
    # Filtro Domingo
    dia_semana = fecha.weekday()  # 0=Lunes, 6=Domingo
    if dia_semana == 6:
        return False, "Domingo - Trading no permitido"
    
    # Filtro ADX
    if 'ADX_14' not in datos.columns:
        logger.warning("[FILTER] ⚠️ ADX_14 no disponible, saltando filtro ADX")
        return True, "Filtros pasados (ADX no disponible)"
    
    # Obtener ADX más reciente
    adx_actual = datos['ADX_14'].iloc[-1]
    
    if pd.isna(adx_actual):
        logger.warning("[FILTER] ⚠️ ADX_14 es NaN, saltando filtro ADX")
        return True, "Filtros pasados (ADX NaN)"
    
    if adx_actual < adx_threshold:
        return False, f"ADX insuficiente ({adx_actual:.2f} < {adx_threshold})"
    
    return True, f"Filtros pasados (ADX={adx_actual:.2f} >= {adx_threshold})"


def generar_prediccion(modelo_info: Dict[str, Any], datos_con_features: pd.DataFrame, 
                      features: list) -> Optional[int]:
    """
    Genera una predicción usando el modelo cargado.
    
    Args:
        modelo_info: Diccionario con información del modelo
        datos_con_features: DataFrame con features calculadas
        features: Lista de nombres de features requeridas
    
    Returns:
        Predicción (1 o 0) o None si hay error
    """
    try:
        modelo = modelo_info['modelo']
        
        # Verificar que tenemos todas las features necesarias
        features_faltantes = [f for f in features if f not in datos_con_features.columns]
        if features_faltantes:
            logger.error(f"[PREDICT] ❌ Features faltantes: {features_faltantes}")
            return None
        
        # Obtener la última fila de datos (más reciente)
        ultima_fila = datos_con_features.iloc[-1:].copy()
        X_prediccion = ultima_fila[features].copy()
        
        # Rellenar NaN si hay alguno
        if X_prediccion.isnull().any().any():
            logger.warning("[PREDICT] ⚠️ Valores NaN detectados, rellenando con 0")
            X_prediccion = X_prediccion.fillna(0)
        
        # Obtener umbral optimizado de metadata si está disponible
        metadata = modelo_info.get('metadata', {})
        umbral_long = metadata.get('umbral_long_optimizado', 0.5)
        
        # Realizar predicción
        logger.debug("[PREDICT] Realizando predicción con el modelo...")
        
        # Si es XGBoost y tenemos umbral optimizado, usar probabilidades
        import xgboost as xgb
        if isinstance(modelo, xgb.XGBClassifier) and umbral_long != 0.5:
            y_proba = modelo.predict_proba(X_prediccion)
            proba_long = y_proba[0, 1]  # Probabilidad de clase Long
            
            # Aplicar umbral optimizado
            if proba_long >= umbral_long:
                prediccion = 1  # Long
            else:
                # Entre Neutral (0) y Short (2), elegir el de mayor probabilidad
                if y_proba[0, 2] > y_proba[0, 0]:
                    prediccion = 2  # Short
                else:
                    prediccion = 0  # Neutral
            
            logger.debug(f"[PREDICT] Probabilidad Long: {proba_long:.3f}, Umbral: {umbral_long:.3f}")
            logger.debug(f"[PREDICT] Predicción del modelo: {prediccion} ({'COMPRA' if prediccion == 1 else 'VENTA' if prediccion == 2 else 'MANTENER'})")
        else:
            prediccion = modelo.predict(X_prediccion)[0]
            logger.debug(f"[PREDICT] Predicción del modelo: {prediccion} ({'COMPRA' if prediccion == 1 else 'VENTA/MANTENER'})")
        
        return prediccion
        
    except Exception as e:
        logger.error(f"[PREDICT] ❌ Error realizando predicción: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return None




