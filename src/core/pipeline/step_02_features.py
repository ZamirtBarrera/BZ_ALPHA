from typing import Optional, Tuple

import pandas as pd

from src.core.logger_config import get_logger


def ejecutar_paso_2(
    datos_raw: pd.DataFrame,
    strategy_modules: Tuple,
    asset_config
) -> Optional[pd.DataFrame]:
    """
    PASO 2: CREACIÓN DE CARACTERÍSTICAS TÉCNICAS

    Args:
        datos_raw: DataFrame con datos históricos descargados.
        strategy_modules: Tupla o diccionario con módulos de la estrategia.
        asset_config: Módulo de configuración del activo.

    Returns:
        DataFrame enriquecido con características o None si falla.
    """
    logger = get_logger()
    feature_engineering = (
        strategy_modules.get("feature_engineering")
        if isinstance(strategy_modules, dict)
        else strategy_modules[0]
    )

    logger.info("\n" + "=" * 60)
    logger.info("[STEP 2] CREACIÓN DE CARACTERÍSTICAS TÉCNICAS")
    logger.info("=" * 60)

    datos_completos = feature_engineering.crear_caracteristicas(
        datos_raw, target_column=asset_config.TARGET
    )
    if datos_completos is None or datos_completos.empty:
        logger.error("[FAIL] No se pudieron crear las características.")
        return None

    logger.info(f"[SUCCESS] Dataset preparado: {len(datos_completos)} registros")
    return datos_completos

