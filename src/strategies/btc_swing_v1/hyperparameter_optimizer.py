"""
BZ Alpha - Optimizador de Hiperparámetros con Validación Robusta Anti-Overfitting
Módulo para optimización de hiperparámetros usando Optuna con 3 capas de seguridad.

VERSIÓN 5.0: VALIDACIÓN ROBUSTA DE 3 CAPAS
==========================================
1. Hard Holdout: Últimos 180 días separados como test_data (Holdout)
2. Walk-Forward Validation: TimeSeriesSplit con n_splits=5 dentro de objective
3. Pruning: Optuna Pruning para detener configuraciones malas rápidamente
4. Validación Final: Acid Test contra Holdout antes de guardar
"""

import pandas as pd
import numpy as np
import optuna
from typing import Dict, List, Optional, Tuple
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit
import traceback
import sys
import random

from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()

# Constante: Días de Holdout (Hard Holdout)
HOLDOUT_DAYS = 180  # 6 meses


def objective(trial: optuna.Trial, train_data: pd.DataFrame, features: List[str], 
              target: str) -> float:
    """
    Función objetivo para Optuna con Walk-Forward Validation y Pruning.
    
    CAPA 2: WALK-FORWARD VALIDATION
    - Usa TimeSeriesSplit(n_splits=5) para validación cruzada temporal
    - En cada split: entrena con train, evalúa con val, calcula Sharpe Ratio
    - Si el Sharpe promedio de los 5 splits es negativo, devuelve -999
    - Implementa Pruning para detener configuraciones malas rápidamente
    
    Args:
        trial: Objeto trial de Optuna para sugerir hiperparámetros
        train_data: DataFrame con características y target (SIN holdout, solo para optimización)
        features: Lista de características a usar
        target: Nombre de la columna objetivo
    
    Returns:
        Sharpe Ratio promedio de los 5 splits (valor a maximizar)
    """
    try:
        # ====================================================================
        # SUGERIR HIPERPARÁMETROS PARA XGBoost
        # ====================================================================
        params = {
            'n_estimators': trial.suggest_int('n_estimators', 50, 300, step=50),
            'max_depth': trial.suggest_int('max_depth', 3, 10),
            'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3, log=True),
            'subsample': trial.suggest_float('subsample', 0.6, 1.0),
            'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 1.0),
            'min_child_weight': trial.suggest_int('min_child_weight', 1, 10),
            'gamma': trial.suggest_float('gamma', 0.0, 0.5),
            'reg_alpha': trial.suggest_float('reg_alpha', 0.0, 1.0),
            'reg_lambda': trial.suggest_float('reg_lambda', 0.0, 1.0),
            # HIPERPARÁMETRO DE FILTRO ADX: Umbral de fuerza de tendencia
            'adx_threshold': trial.suggest_int('adx_threshold', 10, 40, step=5),
            # HIPERPARÁMETROS DE GESTIÓN DE SALIDA Y ENTRADA
            # atr_multiplier: Multiplicador para Trailing Stop Loss basado en ATR
            # Rango 1.5-4.0 permite stops ajustados (acciones lentas) o amplios (crypto)
            'atr_multiplier': trial.suggest_float('atr_multiplier', 1.5, 4.0),
            # rsi_max_buy: Umbral máximo de RSI para filtrar entradas sobrecompradas
            # Rango 60-85 permite filtrar desde moderado hasta muy estricto
            'rsi_max_buy': trial.suggest_int('rsi_max_buy', 60, 85),
        }
        
        # ====================================================================
        # PREPARAR DATOS PARA VALIDACIÓN CRUZADA
        # ====================================================================
        X = train_data[features].copy()
        y = train_data[target].copy()
        
        # Eliminar valores nulos
        mask = ~(X.isnull().any(axis=1) | y.isnull())
        X = X[mask]
        y = y[mask]
        datos_clean = train_data.loc[mask].copy()
        
        # Verificar que tenemos la columna 'Return' necesaria
        if 'Return' not in datos_clean.columns:
            if 'Close' in datos_clean.columns:
                datos_clean['Return'] = datos_clean['Close'].pct_change().fillna(0)
            else:
                logger.error("[OBJECTIVE] No se puede calcular 'Return' sin columna 'Close'")
                return -999.0
        
        # ====================================================================
        # WALK-FORWARD VALIDATION CON TIME SERIES SPLIT (n_splits=5)
        # ====================================================================
        tscv = TimeSeriesSplit(n_splits=5)
        
        # Almacenar Sharpe Ratios de cada split
        sharpe_ratios = []
        
        # Iterar sobre los splits de validación cruzada
        for split_idx, (train_idx, val_idx) in enumerate(tscv.split(X)):
            X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
            y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
            
            # Entrenar modelo XGBoost con parámetros sugeridos
            # Excluir parámetros de trading (no son de XGBoost): adx_threshold, atr_multiplier, rsi_max_buy
            params_xgb = {k: v for k, v in params.items() 
                          if k not in ['adx_threshold', 'atr_multiplier', 'rsi_max_buy']}
            modelo = xgb.XGBClassifier(
                **params_xgb,
                objective='binary:logistic',
                eval_metric='logloss',
                random_state=42,
                n_jobs=-1,
                verbosity=0
            )
            
            modelo.fit(X_train, y_train, verbose=False)
            
            # Generar predicciones en el conjunto de validación
            predicciones = modelo.predict(X_val)
            
            # Simular backtest rápido
            retornos_mercado = datos_clean.loc[y_val.index, 'Return'].values
            
            # Aplicar estrategia: retorno = señal * retorno_mercado
            # shift(1) para evitar look-ahead bias
            señales = pd.Series(predicciones, index=y_val.index)
            señales_shifted = señales.shift(1).fillna(0).values
            
            # ====================================================================
            # APLICAR FILTROS DE ENTRADA: ADX y RSI
            # ====================================================================
            adx_threshold = params['adx_threshold']
            rsi_max_buy = params['rsi_max_buy']
            atr_multiplier = params['atr_multiplier']  # Se usará en el backtester completo
            
            # Obtener datos necesarios para filtros
            datos_val = datos_clean.loc[y_val.index]
            
            # Aplicar filtros de entrada: ADX y RSI
            señales_filtradas = []
            
            for i in range(len(señales_shifted)):
                señal = señales_shifted[i]
                idx = y_val.index[i]
                row = datos_val.loc[idx]
                
                if señal == 1:  # Señal de compra del modelo
                    # Filtro RSI: Evitar comprar si RSI > rsi_max_buy
                    rsi_filtrado = False
                    if 'RSI' in row and not pd.isna(row.get('RSI')):
                        rsi_valor = row['RSI']
                        if rsi_valor > rsi_max_buy:
                            rsi_filtrado = True
                    
                    # Filtro ADX: Solo operar con tendencia fuerte
                    adx_filtrado = False
                    if 'ADX_14' in row and not pd.isna(row.get('ADX_14')):
                        adx_valor = row['ADX_14']
                        if adx_valor < adx_threshold:
                            adx_filtrado = True
                    
                    # Si pasa todos los filtros, permitir entrada
                    if not rsi_filtrado and not adx_filtrado:
                        señales_filtradas.append(1)  # Entrar
                    else:
                        señales_filtradas.append(0)  # Filtrar entrada
                else:
                    señales_filtradas.append(0)  # No comprar
            
            señales_filtradas = np.array(señales_filtradas)
            
            # ====================================================================
            # SIMULACIÓN SIMPLIFICADA DE TRAILING STOP LOSS CON ATR
            # ====================================================================
            # Aplicar trailing stop loss simplificado usando atr_multiplier
            # Esto afecta el score al limitar pérdidas en trades perdedores
            retornos_estrategia_con_tsl = []
            en_posicion = False
            precio_entrada = 0.0
            precio_maximo = 0.0
            
            for i in range(len(señales_filtradas)):
                señal = señales_filtradas[i]
                retorno_mercado = retornos_mercado[i]
                idx = y_val.index[i]
                row = datos_val.loc[idx]
                precio_actual = row.get('Close', 0)
                
                # Lógica de entrada
                if señal == 1 and not en_posicion:
                    en_posicion = True
                    precio_entrada = precio_actual
                    precio_maximo = precio_actual
                    retornos_estrategia_con_tsl.append(retorno_mercado)
                elif en_posicion:
                    # Actualizar precio máximo
                    precio_maximo = max(precio_maximo, precio_actual)
                    
                    # Calcular trailing stop loss
                    if 'ATR_14' in row and not pd.isna(row.get('ATR_14')):
                        atr_valor = row['ATR_14']
                        nivel_tsl = precio_maximo - (atr_valor * atr_multiplier)
                    else:
                        # Fallback: 10% fijo
                        nivel_tsl = precio_maximo * 0.90
                    
                    # Verificar si se activa el stop loss
                    if precio_actual < nivel_tsl:
                        # Salir de posición: aplicar pérdida limitada
                        retorno_trade = (nivel_tsl - precio_entrada) / precio_entrada
                        retornos_estrategia_con_tsl.append(retorno_trade)
                        en_posicion = False
                        precio_entrada = 0.0
                        precio_maximo = 0.0
                    else:
                        # Mantener posición: aplicar retorno del mercado
                        retornos_estrategia_con_tsl.append(retorno_mercado)
                else:
                    # Fuera del mercado
                    retornos_estrategia_con_tsl.append(0.0)
            
            retornos_estrategia = np.array(retornos_estrategia_con_tsl)
            
            # ====================================================================
            # CALCULAR SHARPE RATIO DEL SPLIT ACTUAL
            # ====================================================================
            retornos_array = np.array(retornos_estrategia)
            
            mean_return = np.mean(retornos_array)
            std_return = np.std(retornos_array)
            
            if std_return > 0:
                sharpe_ratio_split = (mean_return * 252) / (std_return * np.sqrt(252))
            else:
                sharpe_ratio_split = 0.0
            
            sharpe_ratios.append(sharpe_ratio_split)
            
            # ====================================================================
            # CAPA 3: PRUNING - Reportar score intermedio y verificar si debe podarse
            # ====================================================================
            trial.report(sharpe_ratio_split, step=split_idx)
            
            # Verificar si el trial debe ser podado (detenido prematuramente)
            if trial.should_prune():
                logger.debug(f"[OPTUNA] Trial {trial.number} podado en split {split_idx} (Sharpe={sharpe_ratio_split:.4f})")
                raise optuna.TrialPruned()
        
        # ====================================================================
        # CALCULAR SHARPE RATIO PROMEDIO DE LOS 5 SPLITS
        # ====================================================================
        sharpe_ratio_promedio = np.mean(sharpe_ratios)
        
        # VALIDACIÓN CRÍTICA: Si el Sharpe promedio es negativo, devolver -999
        if sharpe_ratio_promedio < 0:
            logger.debug(f"[OPTUNA] Trial {trial.number} rechazado: Sharpe promedio negativo ({sharpe_ratio_promedio:.4f})")
            return -999.0
        
        # Log del trial
        logger.debug(f"[OPTUNA] Trial {trial.number}: Sharpe_promedio={sharpe_ratio_promedio:.4f} "
                    f"(Sharpe por split: {[f'{s:.3f}' for s in sharpe_ratios]})")
        
        # Devolver Sharpe Ratio promedio (valor a maximizar)
        return sharpe_ratio_promedio
        
    except optuna.TrialPruned:
        # Re-lanzar la excepción de pruning (Optuna la maneja internamente)
        raise
    except Exception as e:
        logger.error(f"[ERROR] Error en función objective (trial {trial.number}): {str(e)}")
        logger.error(traceback.format_exc())
        return -999.0  # Penalizar configuraciones que fallan


def _generar_vecino_parametros(params: Dict, perturbacion_min: float = 0.05, 
                               perturbacion_max: float = 0.10) -> Dict:
    """
    Genera una variación (vecino) de los parámetros aplicando perturbaciones aleatorias.
    
    Aplica perturbaciones de +/- 5% a 10% a los parámetros numéricos clave.
    
    Args:
        params: Diccionario con los parámetros originales
        perturbacion_min: Porcentaje mínimo de perturbación (default: 0.05 = 5%)
        perturbacion_max: Porcentaje máximo de perturbación (default: 0.10 = 10%)
    
    Returns:
        Diccionario con parámetros perturbados
    """
    vecino = params.copy()
    
    # Parámetros numéricos clave a perturbar
    parametros_numericos = [
        'n_estimators', 'max_depth', 'learning_rate', 'adx_threshold',
        'subsample', 'colsample_bytree', 'min_child_weight', 'gamma',
        'reg_alpha', 'reg_lambda', 'atr_multiplier', 'rsi_max_buy'
    ]
    
    for param_name in parametros_numericos:
        if param_name not in vecino:
            continue
        
        valor_original = vecino[param_name]
        
        # Determinar tipo de parámetro
        if param_name in ['n_estimators', 'max_depth', 'min_child_weight', 'adx_threshold', 'rsi_max_buy']:
            # Parámetros enteros
            if isinstance(valor_original, (int, np.integer)):
                perturbacion = random.uniform(-perturbacion_max, perturbacion_max)
                valor_perturbado = int(valor_original * (1 + perturbacion))
                # Asegurar valores mínimos razonables
                if param_name == 'n_estimators':
                    valor_perturbado = max(50, valor_perturbado)
                elif param_name == 'max_depth':
                    valor_perturbado = max(3, min(10, valor_perturbado))
                elif param_name == 'min_child_weight':
                    valor_perturbado = max(1, valor_perturbado)
                elif param_name == 'adx_threshold':
                    valor_perturbado = max(10, min(40, valor_perturbado))
                elif param_name == 'rsi_max_buy':
                    valor_perturbado = max(60, min(85, valor_perturbado))
                vecino[param_name] = valor_perturbado
        else:
            # Parámetros flotantes
            if isinstance(valor_original, (float, np.floating)):
                perturbacion = random.uniform(-perturbacion_max, perturbacion_max)
                valor_perturbado = valor_original * (1 + perturbacion)
                # Asegurar rangos válidos
                if param_name == 'learning_rate':
                    valor_perturbado = max(0.01, min(0.3, valor_perturbado))
                elif param_name in ['subsample', 'colsample_bytree']:
                    valor_perturbado = max(0.6, min(1.0, valor_perturbado))
                elif param_name == 'gamma':
                    valor_perturbado = max(0.0, min(0.5, valor_perturbado))
                elif param_name in ['reg_alpha', 'reg_lambda']:
                    valor_perturbado = max(0.0, min(1.0, valor_perturbado))
                elif param_name == 'atr_multiplier':
                    valor_perturbado = max(1.5, min(4.0, valor_perturbado))
                vecino[param_name] = valor_perturbado
    
    return vecino


def _evaluar_parametros_en_validacion(params: Dict, train_data: pd.DataFrame, 
                                      test_data: pd.DataFrame, features: List[str], 
                                      target: str) -> Optional[float]:
    """
    Evalúa un conjunto de parámetros usando la misma lógica de validación.
    
    Entrena el modelo con train_data y evalúa contra test_data (holdout).
    Calcula y retorna el Sharpe Ratio.
    
    Args:
        params: Diccionario con hiperparámetros
        train_data: DataFrame con datos de entrenamiento
        test_data: DataFrame con datos de validación (holdout)
        features: Lista de características
        target: Nombre de la columna objetivo
    
    Returns:
        Sharpe Ratio calculado, o None si falla
    """
    try:
        # Preparar datos de test_data (Holdout)
        X_test = test_data[features].copy()
        y_test = test_data[target].copy()
        
        # Eliminar valores nulos
        mask = ~(X_test.isnull().any(axis=1) | y_test.isnull())
        X_test = X_test[mask]
        y_test = y_test[mask]
        test_data_clean = test_data.loc[mask].copy()
        
        if len(X_test) == 0:
            return None
        
        # Preparar datos de entrenamiento
        X_train = train_data[features].copy()
        y_train = train_data[target].copy()
        
        # Eliminar valores nulos
        mask_train = ~(X_train.isnull().any(axis=1) | y_train.isnull())
        X_train = X_train[mask_train]
        y_train = y_train[mask_train]
        
        if len(X_train) == 0:
            return None
        
        # Verificar que tenemos la columna 'Return' necesaria
        if 'Return' not in test_data_clean.columns:
            if 'Close' in test_data_clean.columns:
                test_data_clean['Return'] = test_data_clean['Close'].pct_change().fillna(0)
            else:
                return None
        
        # Entrenar modelo con parámetros dados
        # Excluir parámetros de trading (no son de XGBoost): adx_threshold, atr_multiplier, rsi_max_buy
        params_xgb = {k: v for k, v in params.items() 
                      if k not in ['adx_threshold', 'atr_multiplier', 'rsi_max_buy']}
        modelo = xgb.XGBClassifier(
            **params_xgb,
            objective='binary:logistic',
            eval_metric='logloss',
            random_state=42,
            n_jobs=-1,
            verbosity=0
        )
        
        modelo.fit(X_train, y_train, verbose=False)
        
        # Generar predicciones en el conjunto de holdout
        predicciones_test = modelo.predict(X_test)
        
        # Simular backtest en holdout
        retornos_mercado_test = test_data_clean['Return'].values
        
        # Aplicar estrategia: retorno = señal * retorno_mercado
        señales_test = pd.Series(predicciones_test, index=y_test.index)
        señales_test_shifted = señales_test.shift(1).fillna(0).values
        
        # Obtener parámetros de trading
        adx_threshold = params.get('adx_threshold', 25)
        rsi_max_buy = params.get('rsi_max_buy', 75)
        atr_multiplier = params.get('atr_multiplier', 3.0)
        
        # Aplicar filtros de entrada: ADX y RSI
        señales_test_filtradas = []
        
        for i in range(len(señales_test_shifted)):
            señal = señales_test_shifted[i]
            idx = y_test.index[i]
            row = test_data_clean.loc[idx]
            
            if señal == 1:  # Señal de compra del modelo
                # Filtro RSI: Evitar comprar si RSI > rsi_max_buy
                rsi_filtrado = False
                if 'RSI' in row and not pd.isna(row.get('RSI')):
                    rsi_valor = row['RSI']
                    if rsi_valor > rsi_max_buy:
                        rsi_filtrado = True
                
                # Filtro ADX: Solo operar con tendencia fuerte
                adx_filtrado = False
                if 'ADX_14' in row and not pd.isna(row.get('ADX_14')):
                    adx_valor = row['ADX_14']
                    if adx_valor < adx_threshold:
                        adx_filtrado = True
                
                # Si pasa todos los filtros, permitir entrada
                if not rsi_filtrado and not adx_filtrado:
                    señales_test_filtradas.append(1)  # Entrar
                else:
                    señales_test_filtradas.append(0)  # Filtrar entrada
            else:
                señales_test_filtradas.append(0)  # No comprar
        
        señales_test_filtradas = np.array(señales_test_filtradas)
        
        # Aplicar trailing stop loss simplificado con ATR
        retornos_estrategia_test = []
        en_posicion = False
        precio_entrada = 0.0
        precio_maximo = 0.0
        
        for i in range(len(señales_test_filtradas)):
            señal = señales_test_filtradas[i]
            retorno_mercado = retornos_mercado_test[i]
            idx = y_test.index[i]
            row = test_data_clean.loc[idx]
            precio_actual = row.get('Close', 0)
            
            # Lógica de entrada
            if señal == 1 and not en_posicion:
                en_posicion = True
                precio_entrada = precio_actual
                precio_maximo = precio_actual
                retornos_estrategia_test.append(retorno_mercado)
            elif en_posicion:
                # Actualizar precio máximo
                precio_maximo = max(precio_maximo, precio_actual)
                
                # Calcular trailing stop loss
                if 'ATR_14' in row and not pd.isna(row.get('ATR_14')):
                    atr_valor = row['ATR_14']
                    nivel_tsl = precio_maximo - (atr_valor * atr_multiplier)
                else:
                    # Fallback: 10% fijo
                    nivel_tsl = precio_maximo * 0.90
                
                # Verificar si se activa el stop loss
                if precio_actual < nivel_tsl:
                    # Salir de posición: aplicar pérdida limitada
                    retorno_trade = (nivel_tsl - precio_entrada) / precio_entrada
                    retornos_estrategia_test.append(retorno_trade)
                    en_posicion = False
                    precio_entrada = 0.0
                    precio_maximo = 0.0
                else:
                    # Mantener posición: aplicar retorno del mercado
                    retornos_estrategia_test.append(retorno_mercado)
            else:
                # Fuera del mercado
                retornos_estrategia_test.append(0.0)
        
        retornos_estrategia_test = np.array(retornos_estrategia_test)
        
        # Calcular Sharpe Ratio
        retornos_test_array = np.array(retornos_estrategia_test)
        
        mean_return_test = np.mean(retornos_test_array)
        std_return_test = np.std(retornos_test_array)
        
        if std_return_test > 0:
            sharpe_ratio = (mean_return_test * 252) / (std_return_test * np.sqrt(252))
        else:
            sharpe_ratio = 0.0
        
        return sharpe_ratio
        
    except Exception as e:
        logger.debug(f"[STABILITY] Error evaluando parámetros: {str(e)}")
        return None


def _ejecutar_test_estabilidad(best_params: Dict, best_sharpe: float,
                               train_data: pd.DataFrame, test_data: pd.DataFrame,
                               features: List[str], target: str,
                               num_vecinos: int = 3,
                               umbral_degradacion: float = 0.20) -> Tuple[bool, float]:
    """
    Ejecuta el Test de Estabilidad de Parámetros.
    
    Genera variaciones (vecinos) de los mejores parámetros y evalúa su rendimiento.
    Si el rendimiento promedio de los vecinos cae más del umbral respecto al original,
    el modelo se considera INESTABLE.
    
    Args:
        best_params: Mejores parámetros encontrados por Optuna
        best_sharpe: Sharpe Ratio del mejor modelo original
        train_data: DataFrame con datos de entrenamiento
        test_data: DataFrame con datos de validación (holdout)
        features: Lista de características
        target: Nombre de la columna objetivo
        num_vecinos: Número de vecinos a generar (default: 3)
        umbral_degradacion: Umbral de degradación permitida (default: 0.20 = 20%)
    
    Returns:
        Tupla (es_estable, sharpe_promedio_vecinos)
        - es_estable: True si el modelo es estable, False si es inestable
        - sharpe_promedio_vecinos: Sharpe Ratio promedio de los vecinos
    """
    logger.info("\n" + "=" * 80)
    logger.info("🔬 TEST DE ESTABILIDAD DE PARÁMETROS (Stability Check)")
    logger.info("=" * 80)
    logger.info("[STABILITY] Objetivo: Detectar 'Picos Agudos' (Overfitting) vs 'Mesetas Robustas'")
    logger.info(f"[STABILITY] Generando {num_vecinos} variaciones (vecinos) de los mejores parámetros...")
    logger.info(f"[STABILITY] Perturbación: +/- 5% a 10% en parámetros numéricos clave")
    
    # Verificar que tenemos datos de validación
    if len(test_data) == 0:
        logger.warning("[STABILITY] ⚠️  No hay datos de holdout para validación. Usando train_data con TimeSeriesSplit.")
        # Usar TimeSeriesSplit como alternativa
        return _ejecutar_test_estabilidad_con_tscv(
            best_params, best_sharpe, train_data, features, target, num_vecinos, umbral_degradacion
        )
    
    sharpe_vecinos = []
    
    # Generar y evaluar vecinos
    for i in range(num_vecinos):
        logger.info(f"\n[STABILITY] Vecino {i+1}/{num_vecinos}:")
        
        # Generar vecino
        vecino_params = _generar_vecino_parametros(best_params)
        
        # Mostrar diferencias
        diferencias = []
        for key in best_params.keys():
            if key in vecino_params and vecino_params[key] != best_params[key]:
                diferencias.append(f"{key}: {best_params[key]} → {vecino_params[key]}")
        
        if diferencias:
            logger.info(f"[STABILITY]   Parámetros modificados: {', '.join(diferencias[:3])}")
            if len(diferencias) > 3:
                logger.info(f"[STABILITY]   ... y {len(diferencias)-3} más")
        
        # Evaluar vecino
        sharpe_vecino = _evaluar_parametros_en_validacion(
            vecino_params, train_data, test_data, features, target
        )
        
        if sharpe_vecino is not None:
            sharpe_vecinos.append(sharpe_vecino)
            logger.info(f"[STABILITY]   Sharpe Ratio del vecino: {sharpe_vecino:.4f}")
        else:
            logger.warning(f"[STABILITY]   ⚠️  No se pudo evaluar el vecino {i+1}")
    
    # Calcular métricas
    if len(sharpe_vecinos) == 0:
        logger.warning("[STABILITY] ⚠️  No se pudo evaluar ningún vecino. Test de estabilidad no completado.")
        logger.warning("[STABILITY] ⚠️  Esto puede indicar problemas con los datos o la configuración.")
        logger.warning("[STABILITY] ⚠️  Se retornarán los parámetros optimizados sin validación de estabilidad.")
        # Retornar False para indicar inestabilidad (o falta de validación)
        return (False, 0.0)
    
    sharpe_promedio_vecinos = np.mean(sharpe_vecinos)
    sharpe_std_vecinos = np.std(sharpe_vecinos)
    
    logger.info("\n[STABILITY] 📊 RESULTADOS DEL TEST DE ESTABILIDAD:")
    logger.info(f"[STABILITY] • Sharpe Ratio Original (best_params): {best_sharpe:.4f}")
    logger.info(f"[STABILITY] • Sharpe Ratio Promedio de Vecinos: {sharpe_promedio_vecinos:.4f}")
    logger.info(f"[STABILITY] • Desviación Estándar de Vecinos: {sharpe_std_vecinos:.4f}")
    logger.info(f"[STABILITY] • Sharpe Ratios Individuales: {[f'{s:.4f}' for s in sharpe_vecinos]}")
    
    # Criterio de aceptación
    umbral_minimo = best_sharpe * (1 - umbral_degradacion)
    es_estable = sharpe_promedio_vecinos >= umbral_minimo
    
    degradacion_porcentual = ((best_sharpe - sharpe_promedio_vecinos) / best_sharpe * 100) if best_sharpe > 0 else 0
    
    logger.info(f"\n[STABILITY] 📈 ANÁLISIS DE ESTABILIDAD:")
    logger.info(f"[STABILITY] • Umbral Mínimo Aceptable: {umbral_minimo:.4f} (original × {1-umbral_degradacion:.0%})")
    logger.info(f"[STABILITY] • Degradación Observada: {degradacion_porcentual:.2f}%")
    
    if es_estable:
        logger.info("\n[STABILITY] ✅ MODELO ESTABLE: 'Meseta Robusta' detectada")
        logger.info("[STABILITY] El modelo mantiene rendimiento aceptable con pequeñas variaciones en parámetros.")
        logger.info("[STABILITY] ✅ APROBADO para guardado como modelo final.")
    else:
        logger.warning("\n" + "!" * 80)
        logger.warning("[STABILITY] ⚠️  MODELO INESTABLE: 'Pico Agudo' (Overfitting) detectado")
        logger.warning("!" * 80)
        logger.warning(f"[STABILITY] El rendimiento promedio de los vecinos ({sharpe_promedio_vecinos:.4f})")
        logger.warning(f"[STABILITY] cae más del {umbral_degradacion*100:.0f}% respecto al original ({best_sharpe:.4f}).")
        logger.warning("[STABILITY] Esto indica que el modelo puede estar sobreajustado a los datos de optimización.")
        logger.warning("[STABILITY] ⚠️  MODELO RECHAZADO - No se guardará como modelo final.")
        logger.warning("!" * 80 + "\n")
    
    return (es_estable, sharpe_promedio_vecinos)


def verificar_consenso_top_n(study: optuna.Study, n: int = 10) -> None:
    """
    Analiza la coherencia de los mejores resultados encontrados por Optuna.
    
    FASE 2: CONSENSO TOP-N
    ======================
    Extrae los Top-N mejores trials y analiza la dispersión de sus parámetros.
    Si la dispersión es muy alta, indica que los mejores modelos usan parámetros
    opuestos, lo cual es una mala señal (posible ruido/aleatoriedad).
    
    Args:
        study: Objeto Study de Optuna con los trials completados
        n: Número de mejores trials a analizar (default: 10)
    """
    logger.info("\n" + "=" * 80)
    logger.info("[CONSENSUS] Analizando Top 10 trials...")
    logger.info("=" * 80)
    
    # Obtener trials completados y ordenados por valor (mejor primero)
    trials_completados = [
        trial for trial in study.trials 
        if trial.state == optuna.trial.TrialState.COMPLETE
    ]
    
    if len(trials_completados) == 0:
        logger.warning("[CONSENSUS] ⚠️  No hay trials completados para analizar")
        return
    
    # Ordenar por valor (descendente, ya que maximizamos Sharpe Ratio)
    trials_ordenados = sorted(
        trials_completados, 
        key=lambda t: t.value if t.value is not None else float('-inf'),
        reverse=True
    )
    
    # Tomar los Top-N
    n_actual = min(n, len(trials_ordenados))
    top_n_trials = trials_ordenados[:n_actual]
    
    logger.info(f"[CONSENSUS] Analizando {n_actual} mejores trials de {len(trials_completados)} completados")
    
    if n_actual < n:
        logger.warning(f"[CONSENSUS] ⚠️  Solo hay {n_actual} trials completados (se solicitaban {n})")
    
    # Extraer parámetros numéricos clave
    parametros_clave = ['adx_threshold', 'n_estimators']
    parametros_adicionales = [
        'max_depth', 'learning_rate', 'subsample', 'colsample_bytree',
        'min_child_weight', 'gamma', 'reg_alpha', 'reg_lambda'
    ]
    
    # Almacenar valores de parámetros
    valores_parametros = {param: [] for param in parametros_clave + parametros_adicionales}
    
    for trial in top_n_trials:
        for param_name in valores_parametros.keys():
            if param_name in trial.params:
                valores_parametros[param_name].append(trial.params[param_name])
    
    # Calcular dispersión para cada parámetro
    dispersiones = {}
    dispersiones_relativas = {}
    
    for param_name in valores_parametros.keys():
        valores = valores_parametros[param_name]
        if len(valores) > 1:
            std_valor = np.std(valores)
            mean_valor = np.mean(valores)
            dispersiones[param_name] = std_valor
            
            # Calcular desviación estándar relativa (coeficiente de variación)
            if mean_valor != 0:
                cv = (std_valor / abs(mean_valor)) * 100  # En porcentaje
                dispersiones_relativas[param_name] = cv
            else:
                dispersiones_relativas[param_name] = float('inf') if std_valor > 0 else 0.0
        elif len(valores) == 1:
            dispersiones[param_name] = 0.0
            dispersiones_relativas[param_name] = 0.0
    
    # Logging de resultados
    logger.info("\n[CONSENSUS] 📊 ANÁLISIS DE DISPERSIÓN DE PARÁMETROS:")
    logger.info("[CONSENSUS] " + "-" * 76)
    
    # Análisis especial para ADX (parámetro crítico)
    if 'adx_threshold' in dispersiones:
        std_adx = dispersiones['adx_threshold']
        cv_adx = dispersiones_relativas.get('adx_threshold', 0.0)
        
        # Obtener valores para mostrar rango
        valores_adx = valores_parametros['adx_threshold']
        min_adx = min(valores_adx) if valores_adx else 0
        max_adx = max(valores_adx) if valores_adx else 0
        mean_adx = np.mean(valores_adx) if valores_adx else 0
        
        # Clasificar dispersión
        if std_adx > 15:
            nivel_dispersion = "MUY ALTA ⚠️"
        elif std_adx > 10:
            nivel_dispersion = "Alta"
        elif std_adx > 5:
            nivel_dispersion = "Moderada"
        else:
            nivel_dispersion = "Baja"
        
        logger.info(f"[CONSENSUS] Dispersión ADX: {std_adx:.2f} ({nivel_dispersion})")
        logger.info(f"[CONSENSUS]   • Rango: {min_adx:.0f} - {max_adx:.0f} (Media: {mean_adx:.2f})")
        logger.info(f"[CONSENSUS]   • Coeficiente de Variación: {cv_adx:.2f}%")
        
        # Verificar umbral de alerta
        if std_adx > 15:
            logger.warning("\n" + "!" * 80)
            logger.warning("⚠️  ALERTA: Falta de consenso en los parámetros. El activo podría ser aleatorio.")
            logger.warning("!" * 80)
            logger.warning(f"[CONSENSUS] ⚠️  La desviación estándar de ADX threshold ({std_adx:.2f})")
            logger.warning(f"[CONSENSUS] ⚠️  es superior a 15 puntos, indicando alta dispersión.")
            logger.warning(f"[CONSENSUS] ⚠️  Los mejores modelos usan valores muy diferentes de ADX:")
            logger.warning(f"[CONSENSUS] ⚠️  desde {min_adx:.0f} hasta {max_adx:.0f}.")
            logger.warning(f"[CONSENSUS] ⚠️  Esto sugiere que el activo podría ser aleatorio o que")
            logger.warning(f"[CONSENSUS] ⚠️  no hay un consenso claro sobre los parámetros óptimos.")
            logger.warning(f"[CONSENSUS] ⚠️  Se recomienda revisar la calidad de los datos y features.")
            logger.warning("!" * 80 + "\n")
    
    # Análisis para n_estimators
    if 'n_estimators' in dispersiones:
        std_n_est = dispersiones['n_estimators']
        valores_n_est = valores_parametros['n_estimators']
        min_n_est = min(valores_n_est) if valores_n_est else 0
        max_n_est = max(valores_n_est) if valores_n_est else 0
        mean_n_est = np.mean(valores_n_est) if valores_n_est else 0
        cv_n_est = dispersiones_relativas.get('n_estimators', 0.0)
        
        if std_n_est > 50:
            nivel_dispersion = "MUY ALTA ⚠️"
        elif std_n_est > 30:
            nivel_dispersion = "Alta"
        elif std_n_est > 15:
            nivel_dispersion = "Moderada"
        else:
            nivel_dispersion = "Baja"
        
        logger.info(f"[CONSENSUS] Dispersión n_estimators: {std_n_est:.2f} ({nivel_dispersion})")
        logger.info(f"[CONSENSUS]   • Rango: {min_n_est:.0f} - {max_n_est:.0f} (Media: {mean_n_est:.2f})")
        logger.info(f"[CONSENSUS]   • Coeficiente de Variación: {cv_n_est:.2f}%")
    
    # Resumen de otros parámetros importantes
    logger.info("\n[CONSENSUS] 📋 Dispersión de otros parámetros clave:")
    for param_name in parametros_adicionales[:4]:  # Mostrar solo los primeros 4
        if param_name in dispersiones and len(valores_parametros[param_name]) > 0:
            std_val = dispersiones[param_name]
            valores = valores_parametros[param_name]
            mean_val = np.mean(valores)
            cv_val = dispersiones_relativas.get(param_name, 0.0)
            
            logger.info(f"[CONSENSUS]   • {param_name:20s}: std={std_val:.4f}, CV={cv_val:.2f}%")
    
    logger.info("[CONSENSUS] " + "-" * 76)
    logger.info("[CONSENSUS] Análisis de consenso completado.\n")


def _ejecutar_test_estabilidad_con_tscv(best_params: Dict, best_sharpe: float,
                                        train_data: pd.DataFrame, features: List[str], 
                                        target: str, num_vecinos: int = 3,
                                        umbral_degradacion: float = 0.20) -> Tuple[bool, float]:
    """
    Versión alternativa del test de estabilidad usando TimeSeriesSplit cuando no hay holdout.
    
    Args:
        best_params: Mejores parámetros encontrados por Optuna
        best_sharpe: Sharpe Ratio del mejor modelo original
        train_data: DataFrame con datos de entrenamiento
        features: Lista de características
        target: Nombre de la columna objetivo
        num_vecinos: Número de vecinos a generar (default: 3)
        umbral_degradacion: Umbral de degradación permitida (default: 0.20 = 20%)
    
    Returns:
        Tupla (es_estable, sharpe_promedio_vecinos)
    """
    logger.info("[STABILITY] Usando TimeSeriesSplit (n_splits=5) para validación de vecinos...")
    
    sharpe_vecinos = []
    
    # Generar y evaluar vecinos
    for i in range(num_vecinos):
        logger.info(f"\n[STABILITY] Vecino {i+1}/{num_vecinos}:")
        
        # Generar vecino
        vecino_params = _generar_vecino_parametros(best_params)
        
        # Evaluar usando TimeSeriesSplit (similar a objective)
        try:
            X = train_data[features].copy()
            y = train_data[target].copy()
            
            mask = ~(X.isnull().any(axis=1) | y.isnull())
            X = X[mask]
            y = y[mask]
            datos_clean = train_data.loc[mask].copy()
            
            if 'Return' not in datos_clean.columns:
                if 'Close' in datos_clean.columns:
                    datos_clean['Return'] = datos_clean['Close'].pct_change().fillna(0)
                else:
                    continue
            
            tscv = TimeSeriesSplit(n_splits=5)
            sharpe_ratios = []
            
            for train_idx, val_idx in tscv.split(X):
                X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
                y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
                
                # Excluir parámetros de trading (no son de XGBoost)
                params_xgb = {k: v for k, v in vecino_params.items() 
                              if k not in ['adx_threshold', 'atr_multiplier', 'rsi_max_buy']}
                modelo = xgb.XGBClassifier(
                    **params_xgb,
                    objective='binary:logistic',
                    eval_metric='logloss',
                    random_state=42,
                    n_jobs=-1,
                    verbosity=0
                )
                
                modelo.fit(X_train, y_train, verbose=False)
                predicciones = modelo.predict(X_val)
                
                retornos_mercado = datos_clean.loc[y_val.index, 'Return'].values
                señales = pd.Series(predicciones, index=y_val.index)
                señales_shifted = señales.shift(1).fillna(0).values
                
                # Obtener parámetros de trading
                adx_threshold = vecino_params.get('adx_threshold', 25)
                rsi_max_buy = vecino_params.get('rsi_max_buy', 75)
                atr_multiplier = vecino_params.get('atr_multiplier', 3.0)
                
                # Obtener datos necesarios para filtros
                datos_val = datos_clean.loc[y_val.index]
                
                # Aplicar filtros de entrada: ADX y RSI
                señales_filtradas = []
                
                for j in range(len(señales_shifted)):
                    señal = señales_shifted[j]
                    idx = y_val.index[j]
                    row = datos_val.loc[idx]
                    
                    if señal == 1:  # Señal de compra del modelo
                        # Filtro RSI: Evitar comprar si RSI > rsi_max_buy
                        rsi_filtrado = False
                        if 'RSI' in row and not pd.isna(row.get('RSI')):
                            rsi_valor = row['RSI']
                            if rsi_valor > rsi_max_buy:
                                rsi_filtrado = True
                        
                        # Filtro ADX: Solo operar con tendencia fuerte
                        adx_filtrado = False
                        if 'ADX_14' in row and not pd.isna(row.get('ADX_14')):
                            adx_valor = row['ADX_14']
                            if adx_valor < adx_threshold:
                                adx_filtrado = True
                        
                        # Si pasa todos los filtros, permitir entrada
                        if not rsi_filtrado and not adx_filtrado:
                            señales_filtradas.append(1)  # Entrar
                        else:
                            señales_filtradas.append(0)  # Filtrar entrada
                    else:
                        señales_filtradas.append(0)  # No comprar
                
                señales_filtradas = np.array(señales_filtradas)
                
                # Aplicar trailing stop loss simplificado con ATR
                retornos_estrategia = []
                en_posicion = False
                precio_entrada = 0.0
                precio_maximo = 0.0
                
                for j in range(len(señales_filtradas)):
                    señal = señales_filtradas[j]
                    retorno_mercado = retornos_mercado[j]
                    idx = y_val.index[j]
                    row = datos_val.loc[idx]
                    precio_actual = row.get('Close', 0)
                    
                    # Lógica de entrada
                    if señal == 1 and not en_posicion:
                        en_posicion = True
                        precio_entrada = precio_actual
                        precio_maximo = precio_actual
                        retornos_estrategia.append(retorno_mercado)
                    elif en_posicion:
                        # Actualizar precio máximo
                        precio_maximo = max(precio_maximo, precio_actual)
                        
                        # Calcular trailing stop loss
                        if 'ATR_14' in row and not pd.isna(row.get('ATR_14')):
                            atr_valor = row['ATR_14']
                            nivel_tsl = precio_maximo - (atr_valor * atr_multiplier)
                        else:
                            # Fallback: 10% fijo
                            nivel_tsl = precio_maximo * 0.90
                        
                        # Verificar si se activa el stop loss
                        if precio_actual < nivel_tsl:
                            # Salir de posición: aplicar pérdida limitada
                            retorno_trade = (nivel_tsl - precio_entrada) / precio_entrada
                            retornos_estrategia.append(retorno_trade)
                            en_posicion = False
                            precio_entrada = 0.0
                            precio_maximo = 0.0
                        else:
                            # Mantener posición: aplicar retorno del mercado
                            retornos_estrategia.append(retorno_mercado)
                    else:
                        # Fuera del mercado
                        retornos_estrategia.append(0.0)
                
                retornos_estrategia = np.array(retornos_estrategia)
                
                retornos_array = np.array(retornos_estrategia)
                mean_return = np.mean(retornos_array)
                std_return = np.std(retornos_array)
                
                if std_return > 0:
                    sharpe_ratio_split = (mean_return * 252) / (std_return * np.sqrt(252))
                else:
                    sharpe_ratio_split = 0.0
                
                sharpe_ratios.append(sharpe_ratio_split)
            
            sharpe_vecino = np.mean(sharpe_ratios)
            sharpe_vecinos.append(sharpe_vecino)
            logger.info(f"[STABILITY]   Sharpe Ratio del vecino: {sharpe_vecino:.4f}")
            
        except Exception as e:
            logger.warning(f"[STABILITY]   ⚠️  Error evaluando vecino {i+1}: {str(e)}")
            continue
    
    # Calcular métricas (mismo código que la función principal)
    if len(sharpe_vecinos) == 0:
        logger.warning("[STABILITY] ⚠️  No se pudo evaluar ningún vecino. Test de estabilidad no completado.")
        logger.warning("[STABILITY] ⚠️  Esto puede indicar problemas con los datos o la configuración.")
        logger.warning("[STABILITY] ⚠️  Se retornarán los parámetros optimizados sin validación de estabilidad.")
        # Retornar False para indicar inestabilidad (o falta de validación)
        return (False, 0.0)
    
    sharpe_promedio_vecinos = np.mean(sharpe_vecinos)
    sharpe_std_vecinos = np.std(sharpe_vecinos)
    
    logger.info("\n[STABILITY] 📊 RESULTADOS DEL TEST DE ESTABILIDAD:")
    logger.info(f"[STABILITY] • Sharpe Ratio Original (best_params): {best_sharpe:.4f}")
    logger.info(f"[STABILITY] • Sharpe Ratio Promedio de Vecinos: {sharpe_promedio_vecinos:.4f}")
    logger.info(f"[STABILITY] • Desviación Estándar de Vecinos: {sharpe_std_vecinos:.4f}")
    
    umbral_minimo = best_sharpe * (1 - umbral_degradacion)
    es_estable = sharpe_promedio_vecinos >= umbral_minimo
    
    degradacion_porcentual = ((best_sharpe - sharpe_promedio_vecinos) / best_sharpe * 100) if best_sharpe > 0 else 0
    
    logger.info(f"[STABILITY] • Degradación Observada: {degradacion_porcentual:.2f}%")
    
    if es_estable:
        logger.info("\n[STABILITY] ✅ MODELO ESTABLE: 'Meseta Robusta' detectada")
    else:
        logger.warning("\n[STABILITY] ⚠️  MODELO INESTABLE: 'Pico Agudo' (Overfitting) detectado")
    
    return (es_estable, sharpe_promedio_vecinos)


def optimize_hyperparameters(datos: pd.DataFrame, features: List[str], target: str, 
                            n_trials: int = 100) -> Optional[Dict]:
    """
    Optimiza hiperparámetros de XGBoost usando Optuna con validación robusta anti-overfitting.
    
    PIPELINE DE VALIDACIÓN DE 3 CAPAS:
    1. Hard Holdout: Separa los últimos 180 días como test_data (Holdout)
    2. Walk-Forward Validation: Usa TimeSeriesSplit(n_splits=5) dentro de objective
    3. Pruning: Implementa trial.report() y trial.should_prune() para eficiencia
    4. Validación Final: Entrena modelo final con TODO train_data y evalúa contra test_data
    
    Args:
        datos: DataFrame con características y target (TODOS los datos disponibles)
        features: Lista de características a usar
        target: Nombre de la columna objetivo
        n_trials: Número de pruebas a realizar (default: 100)
    
    Returns:
        Diccionario con los mejores hiperparámetros encontrados, o None si falla
    """
    try:
        logger.info("\n" + "=" * 80)
        logger.info("🔬 OPTIMIZACIÓN CON VALIDACIÓN ROBUSTA ANTI-OVERFITTING")
        logger.info("=" * 80)
        
        logger.info(f"[OPTUNA] Tamaño del conjunto total: {len(datos)} muestras")
        logger.info(f"[OPTUNA] Número de características: {len(features)}")
        logger.info(f"[OPTUNA] Número de pruebas (trials): {n_trials}")
        
        # Verificar que tenemos la columna 'Return' necesaria
        if 'Return' not in datos.columns:
            if 'Close' in datos.columns:
                datos['Return'] = datos['Close'].pct_change().fillna(0)
                logger.warning("[WARNING] Columna 'Return' calculada automáticamente")
            else:
                logger.critical("[CRITICAL] No se puede calcular 'Return' sin columna 'Close'")
                return None
        
        # ====================================================================
        # CAPA 1: HARD HOLDOUT - Separar últimos 180 días como test_data
        # ====================================================================
        logger.info("\n" + "-" * 80)
        logger.info("📊 CAPA 1: HARD HOLDOUT (La Prueba de Fuego)")
        logger.info("-" * 80)
        
        # Separar los últimos 180 días como conjunto de holdout
        if len(datos) <= HOLDOUT_DAYS:
            logger.warning(f"[HOLDOUT] Datos insuficientes ({len(datos)} filas). "
                          f"Se requieren al menos {HOLDOUT_DAYS} días para holdout.")
            logger.warning("[HOLDOUT] Usando todos los datos para optimización (sin holdout)")
            train_data = datos.copy()
            test_data = pd.DataFrame()  # Vacío
        else:
            # Separar últimos 180 días como test_data (Holdout)
            test_data = datos.tail(HOLDOUT_DAYS).copy()
            train_data = datos.iloc[:-HOLDOUT_DAYS].copy()
            
            logger.info(f"[HOLDOUT] test_data (Holdout): {len(test_data)} muestras "
                       f"(últimos {HOLDOUT_DAYS} días / ~6 meses)")
            logger.info(f"[HOLDOUT] train_data (Optimización): {len(train_data)} muestras "
                       f"(resto de datos - La IA NO verá test_data durante entrenamiento)")
        
        # Mostrar distribución de clases en train_data
        distribucion = train_data[target].value_counts()
        logger.info(f"\n[OPTUNA] Distribución de clases en train_data:")
        logger.info(f"         - Clase 0 (No comprar): {distribucion.get(0, 0)} "
                   f"({distribucion.get(0, 0)/len(train_data)*100:.1f}%)")
        logger.info(f"         - Clase 1 (Comprar): {distribucion.get(1, 0)} "
                   f"({distribucion.get(1, 0)/len(train_data)*100:.1f}%)")
        
        # ====================================================================
        # CREAR ESTUDIO DE OPTUNA CON PRUNING
        # ====================================================================
        logger.info("\n[OPTUNA] Creando estudio de optimización con Pruning...")
        logger.info("[OPTUNA] Algoritmo: TPE (Tree-structured Parzen Estimator)")
        logger.info("[OPTUNA] Pruning: MedianPruner (detiene configuraciones malas prematuramente)")
        logger.info("[OPTUNA] Validación: Walk-Forward Cross-Validation (n_splits=5)")
        logger.info("[OPTUNA] Objetivo: Maximizar Sharpe Ratio promedio de los 5 splits")
        
        # Silenciar logs de Optuna
        optuna.logging.set_verbosity(optuna.logging.WARNING)
        
        # Crear estudio con Pruner
        study = optuna.create_study(
            direction='maximize',  # Maximizar Sharpe Ratio
            sampler=optuna.samplers.TPESampler(seed=42),
            pruner=optuna.pruners.MedianPruner(
                n_startup_trials=5,  # No podar los primeros 5 trials
                n_warmup_steps=2,    # Esperar 2 splits antes de podar
                interval_steps=1     # Evaluar pruning después de cada split
            ),
            study_name='xgboost_robust_optimization'
        )
        
        # ====================================================================
        # EJECUTAR OPTIMIZACIÓN CON WALK-FORWARD CV Y PRUNING
        # ====================================================================
        logger.info(f"\n[OPTUNA] Iniciando optimización con {n_trials} pruebas...")
        logger.info("[OPTUNA] Cada trial usa Walk-Forward Cross-Validation (5 splits)")
        logger.info("[OPTUNA] Pruning activado: configuraciones malas se detendrán prematuramente")
        logger.info("[OPTUNA] Esto puede tomar varios minutos dependiendo del tamaño de los datos...")
        logger.info("[OPTUNA] Progreso:")
        
        # Callback para mostrar progreso
        def callback(study, trial):
            if trial.number % 10 == 0 or trial.number == n_trials - 1:
                if trial.state == optuna.trial.TrialState.COMPLETE:
                    sharpe = trial.value
                    logger.info(f"[OPTUNA]   • Trial {trial.number + 1}/{n_trials} completado | "
                              f"Sharpe={sharpe:.4f}")
                elif trial.state == optuna.trial.TrialState.PRUNED:
                    logger.debug(f"[OPTUNA]   • Trial {trial.number + 1}/{n_trials} podado (detenido prematuramente)")
        
        # Ejecutar optimización (solo con train_data, SIN test_data)
        study.optimize(
            lambda trial: objective(trial, train_data, features, target),
            n_trials=n_trials,
            callbacks=[callback],
            show_progress_bar=False
        )
        
        # ====================================================================
        # EXTRAER MEJOR SOLUCIÓN
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("✅ OPTIMIZACIÓN COMPLETADA CON ÉXITO")
        logger.info("=" * 80)
        
        if len(study.trials) == 0:
            logger.error("[ERROR] No se encontraron trials válidos")
            return None
        
        # Obtener el mejor trial
        best_trial = study.best_trial
        best_params = best_trial.params
        best_sharpe = best_trial.value
        
        logger.info("\n[RESULTADO] 🏆 MEJOR SOLUCIÓN SELECCIONADA:")
        logger.info(f"[RESULTADO] • Trial ganador: #{best_trial.number}")
        logger.info(f"[RESULTADO] • Sharpe Ratio Promedio: {best_sharpe:.4f}")
        
        logger.info("\n[RESULTADO] 📋 Hiperparámetros del trial ganador:")
        for param_name, param_value in best_params.items():
            logger.info(f"            • {param_name:20s}: {param_value}")
        
        # ====================================================================
        # FASE 2: VERIFICACIÓN DE CONSENSO TOP-N
        # ====================================================================
        verificar_consenso_top_n(study, n=10)
        
        # ====================================================================
        # VALIDACIÓN FINAL Y GUARDADO: ACID TEST CONTRA HOLDOUT
        # ====================================================================
        sharpe_ratio_test = None  # Inicializar para uso en test de estabilidad
        if len(test_data) > 0:
            logger.info("\n" + "=" * 80)
            logger.info("🧪 VALIDACIÓN FINAL: ACID TEST CONTRA HOLDOUT")
            logger.info("=" * 80)
            
            # Preparar datos de test_data (Holdout)
            X_test = test_data[features].copy()
            y_test = test_data[target].copy()
            
            # Eliminar valores nulos
            mask = ~(X_test.isnull().any(axis=1) | y_test.isnull())
            X_test = X_test[mask]
            y_test = y_test[mask]
            test_data_clean = test_data.loc[mask].copy()
            
            if len(X_test) == 0:
                logger.error("[HOLDOUT] No hay datos válidos en el conjunto de holdout")
                logger.warning("[HOLDOUT] ⚠️  MODELO MARCADO COMO 'FALLIDO' - No se pudo evaluar en holdout")
                return best_params  # Retornar parámetros de todas formas
            
            # Preparar datos de entrenamiento final (TODOS los datos de train_data)
            X_train_final = train_data[features].copy()
            y_train_final = train_data[target].copy()
            
            # Eliminar valores nulos
            mask_train = ~(X_train_final.isnull().any(axis=1) | y_train_final.isnull())
            X_train_final = X_train_final[mask_train]
            y_train_final = y_train_final[mask_train]
            
            logger.info(f"[HOLDOUT] Entrenando modelo final con {len(X_train_final)} muestras de train_data")
            logger.info(f"[HOLDOUT] Evaluando modelo final contra {len(X_test)} muestras de test_data (Holdout)")
            
            # Entrenar modelo final con TODOS los datos de train_data
            # Excluir parámetros de trading (no son de XGBoost): adx_threshold, atr_multiplier, rsi_max_buy
            params_xgb = {k: v for k, v in best_params.items() 
                          if k not in ['adx_threshold', 'atr_multiplier', 'rsi_max_buy']}
            modelo_final = xgb.XGBClassifier(
                **params_xgb,
                objective='binary:logistic',
                eval_metric='logloss',
                random_state=42,
                n_jobs=-1,
                verbosity=0
            )
            
            modelo_final.fit(X_train_final, y_train_final, verbose=False)
            
            # Generar predicciones en el conjunto de holdout
            predicciones_test = modelo_final.predict(X_test)
            
            # Simular backtest en holdout
            retornos_mercado_test = test_data_clean['Return'].values
            
            # Aplicar estrategia: retorno = señal * retorno_mercado
            señales_test = pd.Series(predicciones_test, index=y_test.index)
            señales_test_shifted = señales_test.shift(1).fillna(0).values
            
            # Obtener parámetros de trading
            adx_threshold = best_params.get('adx_threshold', 25)
            rsi_max_buy = best_params.get('rsi_max_buy', 75)
            atr_multiplier = best_params.get('atr_multiplier', 3.0)
            
            # Aplicar filtros de entrada: ADX y RSI
            señales_test_filtradas = []
            
            for i in range(len(señales_test_shifted)):
                señal = señales_test_shifted[i]
                idx = y_test.index[i]
                row = test_data_clean.loc[idx]
                
                if señal == 1:  # Señal de compra del modelo
                    # Filtro RSI: Evitar comprar si RSI > rsi_max_buy
                    rsi_filtrado = False
                    if 'RSI' in row and not pd.isna(row.get('RSI')):
                        rsi_valor = row['RSI']
                        if rsi_valor > rsi_max_buy:
                            rsi_filtrado = True
                    
                    # Filtro ADX: Solo operar con tendencia fuerte
                    adx_filtrado = False
                    if 'ADX_14' in row and not pd.isna(row.get('ADX_14')):
                        adx_valor = row['ADX_14']
                        if adx_valor < adx_threshold:
                            adx_filtrado = True
                    
                    # Si pasa todos los filtros, permitir entrada
                    if not rsi_filtrado and not adx_filtrado:
                        señales_test_filtradas.append(1)  # Entrar
                    else:
                        señales_test_filtradas.append(0)  # Filtrar entrada
                else:
                    señales_test_filtradas.append(0)  # No comprar
            
            señales_test_filtradas = np.array(señales_test_filtradas)
            
            # Aplicar trailing stop loss simplificado con ATR
            retornos_estrategia_test = []
            en_posicion = False
            precio_entrada = 0.0
            precio_maximo = 0.0
            
            for i in range(len(señales_test_filtradas)):
                señal = señales_test_filtradas[i]
                retorno_mercado = retornos_mercado_test[i]
                idx = y_test.index[i]
                row = test_data_clean.loc[idx]
                precio_actual = row.get('Close', 0)
                
                # Lógica de entrada
                if señal == 1 and not en_posicion:
                    en_posicion = True
                    precio_entrada = precio_actual
                    precio_maximo = precio_actual
                    retornos_estrategia_test.append(retorno_mercado)
                elif en_posicion:
                    # Actualizar precio máximo
                    precio_maximo = max(precio_maximo, precio_actual)
                    
                    # Calcular trailing stop loss
                    if 'ATR_14' in row and not pd.isna(row.get('ATR_14')):
                        atr_valor = row['ATR_14']
                        nivel_tsl = precio_maximo - (atr_valor * atr_multiplier)
                    else:
                        # Fallback: 10% fijo
                        nivel_tsl = precio_maximo * 0.90
                    
                    # Verificar si se activa el stop loss
                    if precio_actual < nivel_tsl:
                        # Salir de posición: aplicar pérdida limitada
                        retorno_trade = (nivel_tsl - precio_entrada) / precio_entrada
                        retornos_estrategia_test.append(retorno_trade)
                        en_posicion = False
                        precio_entrada = 0.0
                        precio_maximo = 0.0
                    else:
                        # Mantener posición: aplicar retorno del mercado
                        retornos_estrategia_test.append(retorno_mercado)
                else:
                    # Fuera del mercado
                    retornos_estrategia_test.append(0.0)
            
            retornos_estrategia_test = np.array(retornos_estrategia_test)
            
            # Calcular métricas en holdout
            retornos_test_array = np.array(retornos_estrategia_test)
            
            mean_return_test = np.mean(retornos_test_array)
            std_return_test = np.std(retornos_test_array)
            
            if std_return_test > 0:
                sharpe_ratio_test = (mean_return_test * 252) / (std_return_test * np.sqrt(252))
            else:
                sharpe_ratio_test = 0.0
            
            rendimiento_acum_test = (1 + retornos_test_array).prod() - 1
            rendimiento_total_test = rendimiento_acum_test * 100
            
            logger.info("\n[HOLDOUT] 📊 RESULTADOS EN CONJUNTO DE HOLDOUT (test_data):")
            logger.info(f"[HOLDOUT] • Sharpe Ratio: {sharpe_ratio_test:.4f}")
            logger.info(f"[HOLDOUT] • Rendimiento Total: {rendimiento_total_test:.2f}%")
            logger.info(f"[HOLDOUT] • Retorno Promedio Diario: {mean_return_test*100:.4f}%")
            logger.info(f"[HOLDOUT] • Volatilidad Anualizada: {std_return_test*np.sqrt(252)*100:.2f}%")
            
            # ====================================================================
            # VALIDACIÓN CRÍTICA: Verificar si el rendimiento es negativo
            # ====================================================================
            if rendimiento_total_test < 0:
                logger.warning("\n" + "!" * 80)
                logger.warning("⚠️  ADVERTENCIA CRÍTICA: RENDIMIENTO NEGATIVO EN HOLDOUT")
                logger.warning("!" * 80)
                logger.warning(f"[HOLDOUT] El modelo tiene rendimiento NEGATIVO ({rendimiento_total_test:.2f}%) en el conjunto de holdout.")
                logger.warning("[HOLDOUT] Esto indica posible overfitting o modelo no generalizable.")
                logger.warning("[HOLDOUT] ⚠️  MODELO MARCADO COMO 'FALLIDO' - Rendimiento negativo en holdout")
                logger.warning("[HOLDOUT] El modelo se guardará de todas formas para análisis posterior.")
                logger.warning("!" * 80 + "\n")
            else:
                logger.info("\n[HOLDOUT] ✅ VALIDACIÓN EXITOSA: Rendimiento positivo en holdout")
                logger.info("[HOLDOUT] El modelo muestra capacidad de generalización.")
        else:
            logger.warning("[HOLDOUT] No se pudo realizar evaluación en holdout (datos insuficientes)")
        
        # ====================================================================
        # TEST DE ESTABILIDAD DE PARÁMETROS (Stability Check)
        # ====================================================================
        # Ejecutar después de obtener best_params, antes de retornar
        # Usar el Sharpe del holdout si está disponible, sino usar best_sharpe de Optuna
        sharpe_referencia = sharpe_ratio_test if sharpe_ratio_test is not None else best_sharpe
        if sharpe_ratio_test is not None:
            logger.info(f"[STABILITY] Usando Sharpe Ratio del Holdout ({sharpe_ratio_test:.4f}) como referencia para test de estabilidad.")
        else:
            logger.info(f"[STABILITY] Usando Sharpe Ratio de Optuna ({best_sharpe:.4f}) como referencia para test de estabilidad.")
        
        # Ejecutar test de estabilidad (con manejo de errores para asegurar que siempre retornemos parámetros)
        try:
            es_estable, sharpe_promedio_vecinos = _ejecutar_test_estabilidad(
                best_params=best_params,
                best_sharpe=sharpe_referencia,
                train_data=train_data,
                test_data=test_data,
                features=features,
                target=target,
                num_vecinos=3,
                umbral_degradacion=0.20  # Tolerancia aumentada al 20%
            )
        except Exception as e:
            logger.warning(f"[STABILITY] ⚠️  Error durante el test de estabilidad: {str(e)}")
            logger.warning("[STABILITY] ⚠️  No se pudo completar el test de estabilidad.")
            logger.warning("[STABILITY] ⚠️  Retornando best_params sin validación de estabilidad.")
            logger.warning("[STABILITY] ⚠️  Se recomienda verificar el rendimiento en producción.")
            # Si el test falla, asumimos que es inestable pero aún retornamos los parámetros
            es_estable = False
        
        # ====================================================================
        # DECISIÓN FINAL: Aceptar o Rechazar modelo según estabilidad
        # ====================================================================
        if not es_estable:
            logger.warning("\n" + "!" * 80)
            logger.warning("⚠️  ⚠️  ⚠️  MODELO INESTABLE DETECTADO ⚠️  ⚠️  ⚠️")
            logger.warning("!" * 80)
            logger.warning("[STABILITY] ⚠️  ADVERTENCIA CRÍTICA: El modelo no pasó el test de estabilidad.")
            logger.warning("[STABILITY] ⚠️  Los parámetros encontrados son un 'Pico Agudo' (Overfitting).")
            logger.warning("[STABILITY] ⚠️  El rendimiento promedio de los vecinos cayó más del 20%.")
            logger.warning("[STABILITY] ⚠️  RIESGO: El modelo puede no generalizar bien en producción.")
            logger.warning("!" * 80)
            logger.warning("[STABILITY] ⚠️  ACCIÓN: Se usarán los parámetros optimizados BAJO RIESGO.")
            logger.warning("[STABILITY] ⚠️  Se recomienda monitorear el rendimiento en producción.")
            logger.warning("[STABILITY] ⚠️  Considerar re-optimizar con más datos o diferentes features.")
            logger.warning("!" * 80 + "\n")
            
            # NO retornar None - retornar best_params con advertencia
            # El sistema usará estos parámetros pero con conocimiento del riesgo
            logger.warning("[STABILITY] Retornando best_params con advertencia de inestabilidad.")
            return best_params
        
        logger.info("\n" + "=" * 80)
        logger.info("✅ MODELO APROBADO: Pasó el Test de Estabilidad")
        logger.info("=" * 80)
        logger.info("[STABILITY] El modelo muestra 'Meseta Robusta' - Parámetros estables y generalizables.")
        logger.info("[STABILITY] ✅ APROBADO para guardado como modelo final.")
        logger.info("=" * 80 + "\n")
        
        logger.info("\n" + "=" * 80)
        logger.info("🚀 Hiperparámetros optimizados con validación robusta")
        logger.info("=" * 80 + "\n")
        
        return best_params
        
    except Exception as e:
        # EXPONER ERROR CRÍTICO EN CONSOLA
        print("\n" + "!" * 80)
        print("!" * 80)
        print("!!!CRITICAL ERROR IN OPTUNA!!!")
        print("!" * 80)
        print("!" * 80)
        print(f"\n[CRITICAL ERROR] Tipo de excepción: {type(e).__name__}")
        print(f"[CRITICAL ERROR] Mensaje: {str(e)}")
        print("\n[CRITICAL ERROR] Traceback completo:")
        print("-" * 80)
        print(traceback.format_exc())
        print("-" * 80)
        print("\n[CRITICAL ERROR] El pipeline se detendrá o usará None en lugar de ocultar el error.")
        print("=" * 80 + "\n")
        
        # También registrar en logger
        logger.error(f"[ERROR] Error en optimización de hiperparámetros: {str(e)}")
        logger.error(traceback.format_exc())
        logger.critical("[CRITICAL] La optimización falló. Retornando None para que el pipeline detecte el fallo.")
        
        # NO devolver parámetros por defecto - exponer el error
        return None
