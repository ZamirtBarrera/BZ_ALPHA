from typing import Any, Dict, Optional, Tuple

import pandas as pd

from src.config.settings import ASSET_OPTIMIZATION_CONFIG
from src.core.logger_config import get_logger


def _obtener_modulo(strategy_modules: Tuple, clave: str):
    if isinstance(strategy_modules, dict):
        return strategy_modules.get(clave)
    mapping = {
        "feature_engineering": 0,
        "model_trainer": 1,
        "backtester": 2,
        "hyperparameter_optimizer": 3,
    }
    idx = mapping.get(clave)
    if idx is None or idx >= len(strategy_modules):
        return None
    return strategy_modules[idx]


def ejecutar_paso_3(
    datos_optimizacion: pd.DataFrame,
    strategy_modules,
    asset_config,
    n_trials: Optional[int] = None
) -> Optional[Dict[str, Any]]:
    """
    PASO 2.5: OPTIMIZACIÓN MULTI-OBJETIVO CON OPTUNA

    Args:
        datos_optimizacion: Subconjunto de datos para optimización.
        strategy_modules: Colección de módulos de la estrategia.
        asset_config: Módulo de configuración del activo.
        n_trials: Override opcional de trials; si es None, se usa ASSET_OPTIMIZATION_CONFIG.

    Returns:
        Diccionario de hiperparámetros optimizados o None.
    """
    logger = get_logger()

    # Verificar si existe MODEL_PARAMS en la configuración del activo (inyección de dependencias)
    model_params = getattr(asset_config, 'MODEL_PARAMS', None)
    if model_params is not None:
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 2.5] OPTIMIZACIÓN CON OPTUNA - OMITIDA (Fast Track)")
        logger.info("=" * 60)
        logger.info("[OPTIM] ⚡ Se detectó MODEL_PARAMS en la configuración del activo.")
        logger.info("[OPTIM] ⚡ Optuna será OMITIDO - Se usarán hiperparámetros manuales en el entrenamiento.")
        return None

    if datos_optimizacion is None or datos_optimizacion.empty:
        logger.error("[OPTIM] ❌ Datos insuficientes para optimización con Optuna.")
        return None

    hyperparameter_optimizer = _obtener_modulo(strategy_modules, "hyperparameter_optimizer")
    if hyperparameter_optimizer is None:
        logger.error("[OPTIM] ❌ No se encontró el módulo hyperparameter_optimizer para la estrategia.")
        logger.error("[OPTIM] Verifique que exista el archivo hyperparameter_optimizer.py en la estrategia.")
        return None

    # Optimización adaptativa: trials por ticker desde settings (override opcional con n_trials)
    ticker = getattr(asset_config, 'TICKER', 'UNKNOWN')
    trials = (
        n_trials
        if n_trials is not None
        else ASSET_OPTIMIZATION_CONFIG.get(ticker, ASSET_OPTIMIZATION_CONFIG['DEFAULT'])
    )

    logger.info("\n" + "=" * 60)
    logger.info("[STEP 2.5] OPTIMIZACIÓN MULTI-OBJETIVO CON OPTUNA (v3.5)")
    logger.info("=" * 60)
    logger.info("[OPTIMIZE] Iniciando optimización para %s con %s trials (Configuración adaptativa).", ticker, trials)

    logger.info("[OPTIM] Conjunto de datos para optimización multi-objetivo:")
    logger.info(f"        - Fecha inicio: {datos_optimizacion.index[0].date()}")
    logger.info(f"        - Fecha fin: {datos_optimizacion.index[-1].date()}")
    logger.info(f"        - Total registros: {len(datos_optimizacion)}")
    logger.info(f"        - Características (features): {len(asset_config.FEATURES)}")
    logger.info("[OPTIM] Objetivos: Maximizar Sharpe Ratio (60%) + Rendimiento Total (40%)")
    logger.info("\n[OPTIM] 🚀 Iniciando proceso de optimización...")
    logger.info(f"[OPTIM] Búsqueda EXHAUSTIVA con {trials} trials configurada")
    logger.info("[OPTIM] Esto puede tomar varios minutos. Por favor, espere...")

    try:
        best_params: Optional[Dict[str, Any]] = hyperparameter_optimizer.optimize_hyperparameters(
            datos=datos_optimizacion,
            features=asset_config.FEATURES,
            target=asset_config.TARGET,
            n_trials=trials
        )

        if best_params is None:
            logger.critical("[CRITICAL] La optimización con Optuna falló o devolvió None.")
            logger.critical("[CRITICAL] Revisar logs de Optuna en hyperparameter_optimizer.py para detalles.")
            logger.warning("[WARNING] Continuando el pipeline con hiperparámetros por defecto.")
            return None

        logger.info("[OPTIM] ✅ Parámetros optimizados encontrados por Optuna:")
        for param, value in best_params.items():
            logger.info(f"[OPTIM]    - {param}: {value}")

        return best_params

    except Exception as e:
        logger.error(f"[ERROR] Ocurrió un error inesperado durante la optimización con Optuna: {e}")
        logger.error("[ERROR] Traceback completo de la optimización:", exc_info=True)
        logger.warning("[WARNING] La optimización falló. Se continuará con los hiperparámetros por defecto.")

    return None

