from typing import Optional

import pandas as pd

from src.core.data_manager import descargar_datos
from src.core.logger_config import get_logger


def ejecutar_paso_1(asset_config) -> Optional[pd.DataFrame]:
    """
    PASO 1: DESCARGA DE DATOS HISTÓRICOS

    Args:
        asset_config: Módulo de configuración del activo.

    Returns:
        DataFrame con los datos descargados o None si el proceso falla.
    """
    logger = get_logger()

    logger.info("\n" + "=" * 60)
    logger.info("[STEP 1] DESCARGA DE DATOS HISTÓRICOS")
    logger.info("=" * 60)

    datos_raw = descargar_datos(asset_config.TICKER, asset_config.FECHA_INICIO, asset_config.FECHA_FIN)
    if datos_raw is None or datos_raw.empty:
        logger.error("[FAIL] No se pudieron obtener los datos.")
        return None

    logger.info(f"[SUCCESS] Datos descargados: {len(datos_raw)} registros")
    return datos_raw

