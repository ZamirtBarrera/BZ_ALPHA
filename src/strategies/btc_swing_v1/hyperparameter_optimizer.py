"""
BZ Alpha - Optimizador de Hiperparámetros con Optuna
Módulo para optimización sistemática de hiperparámetros usando Optuna.

Este módulo implementa la optimización bayesiana de hiperparámetros
para nuestro modelo XGBoost, maximizando el Sharpe Ratio en backtesting.
"""

import pandas as pd
import numpy as np
import optuna
from typing import Dict, List
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit

from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()


def objective(trial: optuna.Trial, datos: pd.DataFrame, features: List[str], target: str) -> float:
    """
    Función objetivo para Optuna. Evalúa un conjunto de hiperparámetros
    y devuelve el Sharpe Ratio resultante.
    
    Args:
        trial: Objeto trial de Optuna para sugerir hiperparámetros
        datos: DataFrame con características y target
        features: Lista de características a usar
        target: Nombre de la columna objetivo
    
    Returns:
        Sharpe Ratio (valor a maximizar por Optuna)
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
            
            retornos_estrategia = señales_shifted * retornos_mercado
            retornos_totales.extend(retornos_estrategia)
        
        # ====================================================================
        # CALCULAR SHARPE RATIO
        # ====================================================================
        retornos_array = np.array(retornos_totales)
        
        # Calcular Sharpe Ratio anualizado
        mean_return = np.mean(retornos_array)
        std_return = np.std(retornos_array)
        
        if std_return > 0:
            # Sharpe Ratio = (Retorno Promedio * 252) / (Volatilidad * sqrt(252))
            sharpe_ratio = (mean_return * 252) / (std_return * np.sqrt(252))
        else:
            sharpe_ratio = 0.0
        
        # Log del trial
        logger.debug(f"[OPTUNA] Trial {trial.number}: Sharpe Ratio = {sharpe_ratio:.4f}")
        
        return sharpe_ratio
        
    except Exception as e:
        logger.error(f"[ERROR] Error en función objective (trial {trial.number}): {str(e)}")
        return -999.0  # Penalizar configuraciones que fallan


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
    try:
        logger.info("\n" + "=" * 80)
        logger.info("🔬 OPTIMIZACIÓN DE HIPERPARÁMETROS CON OPTUNA")
        logger.info("=" * 80)
        
        logger.info(f"[OPTUNA] Tamaño del conjunto de optimización: {len(datos)} muestras")
        logger.info(f"[OPTUNA] Número de características: {len(features)}")
        logger.info(f"[OPTUNA] Número de pruebas (trials): {n_trials}")
        logger.info(f"[OPTUNA] Métrica objetivo: Sharpe Ratio (maximizar)")
        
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
        # CREAR ESTUDIO DE OPTUNA
        # ====================================================================
        logger.info("\n[OPTUNA] Creando estudio de optimización...")
        logger.info("[OPTUNA] Algoritmo: TPE (Tree-structured Parzen Estimator)")
        logger.info("[OPTUNA] Dirección: MAXIMIZE (Sharpe Ratio)")
        
        # Silenciar logs de Optuna
        optuna.logging.set_verbosity(optuna.logging.WARNING)
        
        # Crear estudio
        study = optuna.create_study(
            direction='maximize',
            sampler=optuna.samplers.TPESampler(seed=42),
            study_name='xgboost_hyperparameter_optimization'
        )
        
        # ====================================================================
        # EJECUTAR OPTIMIZACIÓN
        # ====================================================================
        logger.info(f"\n[OPTUNA] Iniciando optimización con {n_trials} pruebas...")
        logger.info("[OPTUNA] Esto puede tomar varios minutos dependiendo del tamaño de los datos...")
        logger.info("[OPTUNA] Progreso:")
        
        # Callback para mostrar progreso
        def callback(study, trial):
            if trial.number % 10 == 0 or trial.number == n_trials - 1:
                logger.info(f"[OPTUNA]   • Trial {trial.number + 1}/{n_trials} completado | "
                          f"Mejor Sharpe hasta ahora: {study.best_value:.4f}")
        
        # Ejecutar optimización
        study.optimize(
            lambda trial: objective(trial, datos, features, target),
            n_trials=n_trials,
            callbacks=[callback],
            show_progress_bar=False
        )
        
        # ====================================================================
        # EXTRAER MEJORES PARÁMETROS
        # ====================================================================
        best_params = study.best_params
        best_sharpe = study.best_value
        
        logger.info("\n" + "=" * 80)
        logger.info("✅ OPTIMIZACIÓN COMPLETADA CON ÉXITO")
        logger.info("=" * 80)
        
        logger.info(f"\n[RESULTADO] 🏆 Mejor Sharpe Ratio encontrado: {best_sharpe:.4f}")
        logger.info(f"[RESULTADO] 🎯 Trial ganador: #{study.best_trial.number}")
        
        logger.info("\n[RESULTADO] 📋 Mejores hiperparámetros:")
        for param_name, param_value in best_params.items():
            logger.info(f"            • {param_name:20s}: {param_value}")
        
        # ====================================================================
        # MOSTRAR TOP 5 MEJORES CONFIGURACIONES
        # ====================================================================
        logger.info("\n[RESULTADO] 🥇 Top 5 mejores configuraciones:")
        trials_df = study.trials_dataframe()
        trials_df = trials_df.sort_values('value', ascending=False).head(5)
        
        for idx, (_, row) in enumerate(trials_df.iterrows(), 1):
            logger.info(f"\n            {idx}. Trial #{int(row['number'])} | Sharpe: {row['value']:.4f}")
            for param_name in best_params.keys():
                param_col = f"params_{param_name}"
                if param_col in row:
                    logger.info(f"               - {param_name}: {row[param_col]}")
        
        # ====================================================================
        # ANÁLISIS DE IMPORTANCIA DE PARÁMETROS
        # ====================================================================
        logger.info("\n[ANÁLISIS] 📊 Importancia de hiperparámetros:")
        try:
            importances = optuna.importance.get_param_importances(study)
            for param_name, importance in importances.items():
                barra = "█" * int(importance * 50)
                logger.info(f"            • {param_name:20s}: {importance:.4f} {barra}")
        except Exception as e:
            logger.warning(f"[WARNING] No se pudo calcular importancia de parámetros: {str(e)}")
        
        logger.info("\n" + "=" * 80)
        logger.info("🚀 Hiperparámetros optimizados listos para usar en Walk-Forward Analysis")
        logger.info("=" * 80 + "\n")
        
        return best_params
        
    except Exception as e:
        logger.error(f"[ERROR] Error en optimización de hiperparámetros: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        
        # Devolver parámetros por defecto en caso de error
        logger.warning("[WARNING] Usando hiperparámetros por defecto debido al error")
        return {
            'n_estimators': 100,
            'max_depth': 5,
            'learning_rate': 0.1,
            'subsample': 0.8,
            'colsample_bytree': 0.8,
            'min_child_weight': 1,
            'gamma': 0.0,
            'reg_alpha': 0.0,
            'reg_lambda': 1.0
        }

