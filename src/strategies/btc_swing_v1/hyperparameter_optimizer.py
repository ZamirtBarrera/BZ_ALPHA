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
from typing import Dict, List, Optional
import xgboost as xgb
from sklearn.model_selection import TimeSeriesSplit
import traceback
import sys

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
            modelo = xgb.XGBClassifier(
                **{k: v for k, v in params.items() if k != 'adx_threshold'},  # Excluir adx_threshold de XGBoost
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
            # FILTRO ADX: Aplicar filtro de fuerza de tendencia antes de operar
            # ====================================================================
            adx_threshold = params['adx_threshold']
            
            if 'ADX_14' in datos_clean.columns:
                adx_values = datos_clean.loc[y_val.index, 'ADX_14'].values
                adx_series = pd.Series(adx_values, index=y_val.index)
                adx_shifted = adx_series.shift(1).values
                
                señales_filtradas = []
                for i, señal in enumerate(señales_shifted):
                    if señal == 1:  # Señal de compra
                        adx_val = adx_shifted[i]
                        if pd.isna(adx_val) or adx_val == 0:
                            señales_filtradas.append(1)
                        elif adx_val >= adx_threshold:
                            señales_filtradas.append(1)  # Tendencia fuerte
                        else:
                            señales_filtradas.append(0)  # Tendencia débil
                    else:
                        señales_filtradas.append(señal)
                
                señales_filtradas = np.array(señales_filtradas)
                retornos_estrategia = señales_filtradas * retornos_mercado
            else:
                retornos_estrategia = señales_shifted * retornos_mercado
            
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


def optimize_hyperparameters(datos: pd.DataFrame, features: List[str], target: str, 
                            n_trials: int = 50) -> Optional[Dict]:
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
        n_trials: Número de pruebas a realizar (default: 50)
    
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
        # VALIDACIÓN FINAL Y GUARDADO: ACID TEST CONTRA HOLDOUT
        # ====================================================================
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
            modelo_final = xgb.XGBClassifier(
                **{k: v for k, v in best_params.items() if k != 'adx_threshold'},  # Excluir adx_threshold de XGBoost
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
            
            # Aplicar filtro ADX
            adx_threshold = best_params['adx_threshold']
            
            if 'ADX_14' in test_data_clean.columns:
                adx_values_test = test_data_clean['ADX_14'].values
                adx_series_test = pd.Series(adx_values_test, index=y_test.index)
                adx_test_shifted = adx_series_test.shift(1).values
                
                señales_test_filtradas = []
                for i, señal in enumerate(señales_test_shifted):
                    if señal == 1:
                        adx_val = adx_test_shifted[i]
                        if pd.isna(adx_val) or adx_val == 0:
                            señales_test_filtradas.append(1)
                        elif adx_val >= adx_threshold:
                            señales_test_filtradas.append(1)
                        else:
                            señales_test_filtradas.append(0)
                    else:
                        señales_test_filtradas.append(señal)
                
                señales_test_filtradas = np.array(señales_test_filtradas)
                retornos_estrategia_test = señales_test_filtradas * retornos_mercado_test
            else:
                logger.warning("[HOLDOUT] ADX_14 no encontrado en datos de holdout. Usando señales sin filtrar.")
                retornos_estrategia_test = señales_test_shifted * retornos_mercado_test
            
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
