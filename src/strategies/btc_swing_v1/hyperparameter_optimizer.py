"""
BZ Alpha - Optimizador de Hiperparámetros Multi-Objetivo con Optuna
Módulo para optimización multi-objetivo de hiperparámetros usando Optuna.

Este módulo implementa la optimización bayesiana multi-objetivo de hiperparámetros
para nuestro modelo XGBoost, maximizando simultáneamente Sharpe Ratio y Rendimiento Total.

VERSIÓN 3.4: OPTIMIZACIÓN MULTI-OBJETIVO
==========================================
- Optimiza 2 objetivos simultáneamente: Sharpe Ratio + Rendimiento Total
- Genera una Frontera de Pareto con soluciones óptimas
- Selecciona la mejor solución usando función de scoring ponderada
- Balance: 60% Sharpe (seguridad) + 40% Rendimiento (rentabilidad)
"""

import pandas as pd
import numpy as np
import optuna
from typing import Dict, List
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit
import traceback
import sys

from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()


def objective(trial: optuna.Trial, datos: pd.DataFrame, features: List[str], target: str) -> tuple:
    """
    Función objetivo multi-objetivo para Optuna. Evalúa un conjunto de hiperparámetros
    y devuelve el Sharpe Ratio y Rendimiento Total resultantes.
    
    OPTIMIZACIÓN MULTI-OBJETIVO:
    - Objetivo 1: Maximizar Sharpe Ratio (relación riesgo-retorno)
    - Objetivo 2: Maximizar Rendimiento Total (rentabilidad absoluta)
    
    Args:
        trial: Objeto trial de Optuna para sugerir hiperparámetros
        datos: DataFrame con características y target
        features: Lista de características a usar
        target: Nombre de la columna objetivo
    
    Returns:
        Tupla (sharpe_ratio, rendimiento_total) - ambos valores a maximizar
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
            # ====================================================================
            # HIPERPARÁMETRO DE FILTRO ADX: Umbral de fuerza de tendencia
            # ====================================================================
            'adx_threshold': trial.suggest_int('adx_threshold', 10, 40, step=5),
        }
        
        # ====================================================================
        # VALIDACIÓN CRUZADA CON TIME SERIES SPLIT
        # ====================================================================
        X = datos[features].copy()
        y = datos[target].copy()
        
        # Eliminar valores nulos
        mask = ~(X.isnull().any(axis=1) | y.isnull())
        X = X[mask]
        y = y[mask]
        
        # Usar TimeSeriesSplit para validación (respeta orden temporal)
        tscv = TimeSeriesSplit(n_splits=3)
        
        # Almacenar retornos para calcular Sharpe Ratio
        retornos_totales = []
        
        for train_idx, val_idx in tscv.split(X):
            X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
            y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
            
            # Entrenar modelo XGBoost con parámetros sugeridos
            modelo = xgb.XGBClassifier(
                **params,
                objective='binary:logistic',
                eval_metric='logloss',
                random_state=42,
                n_jobs=-1,
                verbosity=0  # Silenciar salida de XGBoost
            )
            
            modelo.fit(X_train, y_train, verbose=False)
            
            # Generar predicciones en el conjunto de validación
            predicciones = modelo.predict(X_val)
            
            # Simular backtest rápido (sin TSL para velocidad)
            # Estrategia simple: seguir las predicciones del modelo
            retornos_mercado = datos.loc[y_val.index, 'Return'].values
            
            # Aplicar estrategia: retorno = señal * retorno_mercado
            # shift(1) para evitar look-ahead bias
            señales = pd.Series(predicciones, index=y_val.index)
            señales_shifted = señales.shift(1).fillna(0).values
            
            # ====================================================================
            # FILTRO ADX: Aplicar filtro de fuerza de tendencia antes de operar
            # ====================================================================
            adx_threshold = params['adx_threshold']
            
            # Verificar si ADX_14 está disponible en los datos
            if 'ADX_14' in datos.columns:
                # Obtener valores de ADX para el período de validación
                adx_values = datos.loc[y_val.index, 'ADX_14'].values
                # Shift ADX también para evitar look-ahead bias
                adx_series = pd.Series(adx_values, index=y_val.index)
                adx_shifted = adx_series.shift(1).values
                
                # Aplicar filtro: si ADX < umbral, la señal debe ser 0 (no operar)
                # Solo mantener señales de compra (1) si ADX >= umbral
                señales_filtradas = []
                for i, señal in enumerate(señales_shifted):
                    if señal == 1:  # Señal de compra
                        adx_val = adx_shifted[i]
                        # Si ADX es NaN o no está disponible, asumir tendencia válida (no filtrar)
                        if pd.isna(adx_val) or adx_val == 0:
                            señales_filtradas.append(1)  # Mantener señal si ADX no disponible
                        elif adx_val >= adx_threshold:
                            señales_filtradas.append(1)  # Mantener señal de compra: tendencia fuerte
                        else:
                            señales_filtradas.append(0)  # Filtrar: tendencia débil (ADX < umbral)
                    else:
                        señales_filtradas.append(señal)  # Mantener señal 0
                
                señales_filtradas = np.array(señales_filtradas)
                retornos_estrategia = señales_filtradas * retornos_mercado
            else:
                # Si ADX no está disponible, usar señales sin filtrar (pero loguear warning)
                logger.warning(f"[OPTUNA] ADX_14 no encontrado en datos. Usando señales sin filtrar para trial {trial.number}.")
                retornos_estrategia = señales_shifted * retornos_mercado
            
            retornos_totales.extend(retornos_estrategia)
        
        # ====================================================================
        # CALCULAR MÉTRICAS MULTI-OBJETIVO
        # ====================================================================
        retornos_array = np.array(retornos_totales)
        
        # OBJETIVO 1: Sharpe Ratio (riesgo-retorno)
        mean_return = np.mean(retornos_array)
        std_return = np.std(retornos_array)
        
        if std_return > 0:
            # Sharpe Ratio = (Retorno Promedio * 252) / (Volatilidad * sqrt(252))
            sharpe_ratio = (mean_return * 252) / (std_return * np.sqrt(252))
        else:
            sharpe_ratio = 0.0
        
        # OBJETIVO 2: Rendimiento Total (rentabilidad absoluta)
        # Calcular el rendimiento acumulado de la estrategia
        rendimiento_acum = (1 + retornos_array).prod() - 1
        rendimiento_total = rendimiento_acum * 100  # Convertir a porcentaje
        
        # Log del trial
        logger.debug(f"[OPTUNA] Trial {trial.number}: Sharpe={sharpe_ratio:.4f}, Rendimiento={rendimiento_total:.2f}%")
        
        # Devolver tupla con ambos objetivos
        return sharpe_ratio, rendimiento_total
        
    except Exception as e:
        logger.error(f"[ERROR] Error en función objective (trial {trial.number}): {str(e)}")
        return -999.0, -999.0  # Penalizar configuraciones que fallan


def optimize_hyperparameters(datos: pd.DataFrame, features: List[str], target: str, 
                            n_trials: int = 50) -> Dict:
    """
    Optimiza hiperparámetros de XGBoost usando Optuna para maximizar el Sharpe Ratio.
    
    Args:
        datos: DataFrame con características y target (subconjunto para optimización)
        features: Lista de características a usar
        target: Nombre de la columna objetivo
        n_trials: Número de pruebas a realizar (default: 50)
    
    Returns:
        Diccionario con los mejores hiperparámetros encontrados
    """
    # DEBUG: Verificar datos de entrada
    print("\n" + "=" * 80)
    print("[DEBUG] VERIFICACIÓN DE DATOS DE ENTRADA EN optimize_hyperparameters")
    print("=" * 80)
    print(f"[DEBUG] Tamaño del DataFrame 'datos': {len(datos)} filas")
    print(f"[DEBUG] Columnas disponibles en 'datos': {list(datos.columns)}")
    print(f"[DEBUG] Features solicitadas: {features}")
    print(f"[DEBUG] Target solicitado: {target}")
    print(f"[DEBUG] Número de trials: {n_trials}")
    print("=" * 80 + "\n")
    
    try:
        logger.info("\n" + "=" * 80)
        logger.info("🔬 OPTIMIZACIÓN MULTI-OBJETIVO DE HIPERPARÁMETROS CON OPTUNA")
        logger.info("=" * 80)
        
        logger.info(f"[OPTUNA] Tamaño del conjunto de optimización: {len(datos)} muestras")
        logger.info(f"[OPTUNA] Número de características: {len(features)}")
        logger.info(f"[OPTUNA] Número de pruebas (trials): {n_trials}")
        logger.info(f"[OPTUNA] Tipo: Optimización Multi-Objetivo")
        logger.info(f"[OPTUNA] Objetivo 1: Maximizar Sharpe Ratio (seguridad)")
        logger.info(f"[OPTUNA] Objetivo 2: Maximizar Rendimiento Total (rentabilidad)")
        
        # Verificar que tenemos la columna 'Return' necesaria para calcular Sharpe
        if 'Return' not in datos.columns:
            logger.error("[ERROR] Columna 'Return' no encontrada en datos")
            # Calcular Return si no existe
            datos['Return'] = datos['Close'].pct_change().fillna(0)
            logger.warning("[WARNING] Columna 'Return' calculada automáticamente")
        
        # Mostrar distribución de clases
        distribucion = datos[target].value_counts()
        logger.info(f"\n[OPTUNA] Distribución de clases en datos de optimización:")
        logger.info(f"         - Clase 0 (No comprar): {distribucion.get(0, 0)} ({distribucion.get(0, 0)/len(datos)*100:.1f}%)")
        logger.info(f"         - Clase 1 (Comprar): {distribucion.get(1, 0)} ({distribucion.get(1, 0)/len(datos)*100:.1f}%)")
        
        # ====================================================================
        # CREAR ESTUDIO MULTI-OBJETIVO DE OPTUNA
        # ====================================================================
        logger.info("\n[OPTUNA] Creando estudio de optimización multi-objetivo...")
        logger.info("[OPTUNA] Algoritmo: MOTPE (Multi-Objective TPE)")
        logger.info("[OPTUNA] Direcciones: [MAXIMIZE, MAXIMIZE]")
        logger.info("[OPTUNA] Resultado: Frontera de Pareto con soluciones óptimas")
        
        # Silenciar logs de Optuna
        optuna.logging.set_verbosity(optuna.logging.WARNING)
        
        # Crear estudio MULTI-OBJETIVO
        study = optuna.create_study(
            directions=['maximize', 'maximize'],  # Maximizar ambos objetivos
            sampler=optuna.samplers.TPESampler(seed=42),
            study_name='xgboost_multi_objective_optimization'
        )
        
        # ====================================================================
        # EJECUTAR OPTIMIZACIÓN
        # ====================================================================
        logger.info(f"\n[OPTUNA] Iniciando optimización con {n_trials} pruebas...")
        logger.info("[OPTUNA] Esto puede tomar varios minutos dependiendo del tamaño de los datos...")
        logger.info("[OPTUNA] Progreso:")
        
        # Callback para mostrar progreso (adaptado para multi-objetivo)
        def callback(study, trial):
            if trial.number % 10 == 0 or trial.number == n_trials - 1:
                sharpe, rendimiento = trial.values
                logger.info(f"[OPTUNA]   • Trial {trial.number + 1}/{n_trials} completado | "
                          f"Sharpe={sharpe:.4f}, Rendimiento={rendimiento:.2f}% | "
                          f"Frontera de Pareto: {len(study.best_trials)} soluciones")
        
        # Ejecutar optimización
        study.optimize(
            lambda trial: objective(trial, datos, features, target),
            n_trials=n_trials,
            callbacks=[callback],
            show_progress_bar=False
        )
        
        # ====================================================================
        # EXTRAER FRONTERA DE PARETO Y SELECCIONAR MEJOR SOLUCIÓN
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("✅ OPTIMIZACIÓN MULTI-OBJETIVO COMPLETADA CON ÉXITO")
        logger.info("=" * 80)
        
        # Obtener trials en la Frontera de Pareto (soluciones óptimas de Pareto)
        best_trials = study.best_trials
        
        logger.info(f"\n[FRONTERA DE PARETO] {len(best_trials)} soluciones óptimas encontradas")
        logger.info("[FRONTERA DE PARETO] Estas son las mejores combinaciones riesgo-retorno:")
        
        # Mostrar todas las soluciones de Pareto
        logger.info("\n[PARETO] Soluciones óptimas:")
        for idx, trial in enumerate(best_trials[:10], 1):  # Mostrar top 10
            sharpe = trial.values[0]
            rendimiento = trial.values[1]
            logger.info(f"         {idx}. Trial #{trial.number}: Sharpe={sharpe:.4f}, Rendimiento={rendimiento:.2f}%")
        
        # ====================================================================
        # SELECCIONAR MEJOR SOLUCIÓN USANDO FUNCIÓN DE SCORING
        # ====================================================================
        logger.info("\n[SELECCIÓN] Aplicando función de scoring para seleccionar la mejor solución...")
        logger.info("[SELECCIÓN] Función: Score = 0.60 × Sharpe_normalizado + 0.40 × Rendimiento_normalizado")
        
        # Extraer valores de Sharpe y Rendimiento de todos los trials de Pareto
        sharpe_values = [trial.values[0] for trial in best_trials]
        rendimiento_values = [trial.values[1] for trial in best_trials]
        
        # Normalizar valores (min-max scaling)
        sharpe_min, sharpe_max = min(sharpe_values), max(sharpe_values)
        rendimiento_min, rendimiento_max = min(rendimiento_values), max(rendimiento_values)
        
        sharpe_range = sharpe_max - sharpe_min if sharpe_max > sharpe_min else 1.0
        rendimiento_range = rendimiento_max - rendimiento_min if rendimiento_max > rendimiento_min else 1.0
        
        # Calcular score para cada trial
        best_score = -999.0
        best_trial = None
        
        for trial in best_trials:
            sharpe = trial.values[0]
            rendimiento = trial.values[1]
            
            # Normalizar (escalar a [0, 1])
            sharpe_norm = (sharpe - sharpe_min) / sharpe_range
            rendimiento_norm = (rendimiento - rendimiento_min) / rendimiento_range
            
            # Calcular score ponderado (60% Sharpe, 40% Rendimiento)
            score = 0.60 * sharpe_norm + 0.40 * rendimiento_norm
            
            if score > best_score:
                best_score = score
                best_trial = trial
        
        # Extraer parámetros del mejor trial
        best_params = best_trial.params
        best_sharpe = best_trial.values[0]
        best_rendimiento = best_trial.values[1]
        
        logger.info("\n[RESULTADO] 🏆 MEJOR SOLUCIÓN SELECCIONADA:")
        logger.info(f"[RESULTADO] • Trial ganador: #{best_trial.number}")
        logger.info(f"[RESULTADO] • Sharpe Ratio: {best_sharpe:.4f}")
        logger.info(f"[RESULTADO] • Rendimiento Total: {best_rendimiento:.2f}%")
        logger.info(f"[RESULTADO] • Score compuesto: {best_score:.4f}")
        
        logger.info("\n[RESULTADO] 📋 Hiperparámetros del trial ganador:")
        for param_name, param_value in best_params.items():
            logger.info(f"            • {param_name:20s}: {param_value}")
        
        # ====================================================================
        # ANÁLISIS COMPARATIVO DE LA FRONTERA DE PARETO
        # ====================================================================
        logger.info("\n[ANÁLISIS] 📊 Análisis de la Frontera de Pareto:")
        logger.info(f"            • Mejor Sharpe Ratio en Pareto: {max(sharpe_values):.4f}")
        logger.info(f"            • Peor Sharpe Ratio en Pareto: {min(sharpe_values):.4f}")
        logger.info(f"            • Mejor Rendimiento en Pareto: {max(rendimiento_values):.2f}%")
        logger.info(f"            • Peor Rendimiento en Pareto: {min(rendimiento_values):.2f}%")
        logger.info(f"            • Solución seleccionada: Equilibrio óptimo (60% Sharpe, 40% Rendimiento)")
        
        logger.info("\n" + "=" * 80)
        logger.info("🚀 Hiperparámetros multi-objetivo optimizados listos para Walk-Forward Analysis")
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
        # Opción 1: Retornar None explícitamente
        return None
        
        # Opción 2 (comentada): Lanzar la excepción para detener el pipeline
        # raise e

