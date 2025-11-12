from typing import Optional, Tuple

import pandas as pd

from src.core.logger_config import get_logger


def _obtener_modulo(strategy_modules, clave: str):
    if isinstance(strategy_modules, dict):
        return strategy_modules.get(clave)
    mapping = {
        "feature_engineering": 0,
        "model_trainer": 1,
        "backtester": 2,
    }
    idx = mapping.get(clave)
    if idx is None or idx >= len(strategy_modules):
        return None
    return strategy_modules[idx]


def ejecutar_paso_4(
    datos_completos: pd.DataFrame,
    best_params,
    strategy_modules,
    asset_config
) -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame]]:
    """
    PASO 3: WALK-FORWARD ANALYSIS Y ANÁLISIS DE IMPORTANCIA DE FEATURES

    Args:
        datos_completos: Dataset con características.
        best_params: Hiperparámetros optimizados o None.
        strategy_modules: Módulos de la estrategia.
        asset_config: Configuración del activo.

    Returns:
        Tuple con:
            - DataFrame de predicciones consolidadas.
            - DataFrame de importancia de características (opcional).
    """
    logger = get_logger()
    model_trainer = _obtener_modulo(strategy_modules, "model_trainer")
    backtester = _obtener_modulo(strategy_modules, "backtester")

    logger.info("\n" + "=" * 60)
    if best_params is not None:
        logger.info("[STEP 3] WALK-FORWARD ANALYSIS CON HIPERPARÁMETROS OPTIMIZADOS (MULTI-OBJETIVO)")
    else:
        logger.info("[STEP 3] WALK-FORWARD ANALYSIS CON HIPERPARÁMETROS POR DEFECTO")
    logger.info("=" * 60)

    predicciones_consolidadas = backtester.ejecutar_walk_forward_analysis(
        datos_completos,
        best_params,
        asset_config
    )

    if predicciones_consolidadas is None or predicciones_consolidadas.empty:
        logger.error("[FAIL] Walk-Forward Analysis falló.")
        return None, None

    logger.info(f"[SUCCESS] Predicciones out-of-sample generadas: {len(predicciones_consolidadas)}")

    # ====================================================================
    # PASO 3.5: ANÁLISIS DE IMPORTANCIA DE CARACTERÍSTICAS
    # ====================================================================
    logger.info("\n" + "=" * 60)
    logger.info("[STEP 3.5] ANÁLISIS DE IMPORTANCIA DE CARACTERÍSTICAS")
    logger.info("=" * 60)

    fecha_inicio_analisis = datos_completos.index[0]
    fecha_fin_analisis = fecha_inicio_analisis + pd.DateOffset(years=3)

    logger.info("[IMPORTANCE] Entrenando modelo representativo para análisis...")
    logger.info(f"[IMPORTANCE] Período: {fecha_inicio_analisis.date()} a {fecha_fin_analisis.date()}")

    modelo_analisis = model_trainer.entrenar_modelo_ventana(
        datos_completos,
        fecha_inicio_analisis.strftime('%Y-%m-%d'),
        fecha_fin_analisis.strftime('%Y-%m-%d'),
        best_params,
        asset_config.FEATURES,
        asset_config.TARGET
    )

    df_importancia = None
    if modelo_analisis is not None:
        df_importancia = model_trainer.analizar_importancia_features(
            modelo_analisis,
            asset_config.FEATURES
        )

        if df_importancia is not None and not df_importancia.empty:
            logger.info("\n[IMPORTANCE] === IMPORTANCIA DE CARACTERÍSTICAS ===")
            logger.info("[IMPORTANCE] Ranking de características (más importante → menos):\n")

            for idx, row in df_importancia.iterrows():
                barra = "█" * int(row['Importancia'] * 100)
                logger.info(f"  {idx+1}. {row['Característica']:20s} | {row['Importancia']:.4f} | {barra}")

            logger.info("\n[IMPORTANCE] === RESUMEN ===")
            top_3 = df_importancia.head(3)['Característica'].tolist()
            bottom_3 = df_importancia.tail(3)['Característica'].tolist()
            logger.info(f"[IMPORTANCE] Top 3 más importantes: {', '.join(top_3)}")
            logger.info(f"[IMPORTANCE] Bottom 3 menos importantes: {', '.join(bottom_3)}")

            umbral_bajo = 0.05
            features_bajas = df_importancia[df_importancia['Importancia'] < umbral_bajo]
            if not features_bajas.empty:
                logger.info(f"\n[IMPORTANCE] ⚠️ Features con importancia < {umbral_bajo}:")
                for _, row in features_bajas.iterrows():
                    logger.info(f"             - {row['Característica']}: {row['Importancia']:.4f}")
                logger.info("[IMPORTANCE] Estas features podrían eliminarse para simplificar el modelo.")
        else:
            logger.warning("[WARNING] No se pudo calcular la importancia de características.")
    else:
        logger.warning("[WARNING] No se pudo entrenar modelo para análisis de importancia")

    return predicciones_consolidadas, df_importancia

