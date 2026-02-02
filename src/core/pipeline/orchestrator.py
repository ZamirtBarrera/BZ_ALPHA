from typing import Any, Dict, Tuple

import pandas as pd

from src.core.logger_config import get_logger
from src.core.notifications import (
    enviar_notificacion_error,
    enviar_notificacion_exito,
    enviar_notificacion_inicio,
)
from src.core.pipeline.step_01_data import ejecutar_paso_1
from src.core.pipeline.step_02_features import ejecutar_paso_2
from src.core.pipeline.step_03_optimize import ejecutar_paso_3
from src.core.pipeline.step_04_wfa import ejecutar_paso_4
from src.core.pipeline.step_05_tsl import ejecutar_paso_5
from src.core.pipeline.step_06_train import ejecutar_paso_6


def ejecutar_pipeline_completo(
    asset_config,
    strategy_modules,
    asset_name: str = None,
    strategy_name: str = None
) -> bool:
    """
    Ejecuta el pipeline completo de backtesting y entrenamiento de BZ Alpha.

    Args:
        asset_config: Módulo de configuración del activo.
        strategy_modules: Colección de módulos de la estrategia.
        asset_name: Nombre del activo (opcional).
        strategy_name: Nombre de la estrategia (opcional).

    Returns:
        True si el pipeline finaliza correctamente, False en caso contrario.
    """
    logger = get_logger()
    asset_name = asset_name or getattr(asset_config, "ASSET_NAME", asset_config.TICKER.lower())
    strategy_name = strategy_name or getattr(asset_config, "STRATEGY_NAME", "unknown_strategy")

    logger.info("*** BZ ALPHA - SISTEMA DE TRADING ALGORÍTMICO ***")
    logger.info("=" * 60)
    logger.info("[CONFIG] Configuración BZ Alpha:")
    logger.info(f"   * Activo: {asset_config.TICKER}")
    logger.info(f"   * Estrategia: {strategy_name}")
    logger.info(f"   * Período: {asset_config.FECHA_INICIO} a {asset_config.FECHA_FIN}")
    logger.info("   * Sistema: Walk-Forward Analysis con correcciones críticas")

    enviar_notificacion_inicio(asset_config.TICKER, asset_config.FECHA_INICIO, asset_config.FECHA_FIN)

    try:
        # Paso 1: Descarga de datos
        datos_raw = ejecutar_paso_1(asset_config)
        if datos_raw is None:
            return False

        # Paso 2: Feature engineering
        datos_completos = ejecutar_paso_2(datos_raw, strategy_modules, asset_config)
        if datos_completos is None:
            return False

        # Paso 3: Optimización con Optuna
        fecha_inicio_optim = datos_completos.index[0]
        fecha_fin_optim = fecha_inicio_optim + pd.DateOffset(years=3)
        if fecha_fin_optim > datos_completos.index[-1]:
            fecha_fin_optim = datos_completos.index[-1]

        datos_optimizacion = datos_completos.loc[fecha_inicio_optim:fecha_fin_optim].copy()
        best_params = ejecutar_paso_3(datos_optimizacion, strategy_modules, asset_config)

        if best_params is not None:
            logger.info("\n[INFO] ℹ️ Se usarán hiperparámetros OPTIMIZADOS por Optuna para el entrenamiento final.")
        else:
            logger.warning("\n[WARNING] ⚠️ Se usarán hiperparámetros POR DEFECTO para el entrenamiento final (optimización omitida o falló).")

        # Paso 4: Walk-forward analysis y análisis de importancia
        predicciones_consolidadas, _ = ejecutar_paso_4(
            datos_completos,
            best_params,
            strategy_modules,
            asset_config
        )
        if predicciones_consolidadas is None or predicciones_consolidadas.empty:
            return False

        # Paso 5: Optimización de TSL
        (
            df_resultados,
            resultados_tsl,
            mejor_rendimiento,
            mejor_sharpe,
            menor_drawdown,
            mejor_compuesto
        ) = ejecutar_paso_5(
            datos_completos,
            predicciones_consolidadas,
            asset_config,
            strategy_modules,
            params_optimizados=best_params
        )

        # Paso 6: Entrenamiento final
        logger.info("[PIPELINE] Pasando los siguientes hiperparámetros al entrenamiento final (Paso 6):")
        if best_params:
            for param, value in best_params.items():
                logger.info(f"[PIPELINE]    - {param}: {value}")
        else:
            logger.info("[PIPELINE]    - None (se usarán los parámetros por defecto del trainer)")

        modelo_final, ruta_modelo, metadata = ejecutar_paso_6(
            datos_completos=datos_completos,
            best_params=best_params,
            strategy_modules=strategy_modules,
            asset_config=asset_config,
            asset_name=asset_name,
            strategy_name=strategy_name,
            mejor_rendimiento=mejor_rendimiento,
            mejor_sharpe=mejor_sharpe,
            mejor_compuesto=mejor_compuesto
        )

        if modelo_final is None:
            return False

        # Resumen final
        logger.info("\n" + "=" * 80)
        logger.info("*** PIPELINE DE OPTIMIZACIÓN TSL COMPLETADO ***")
        logger.info("=" * 80)

        logger.info("\n[SUCCESS] Optimización completada exitosamente:")
        logger.info(f"   * [OK] Activo: {asset_config.TICKER}")
        logger.info(f"   * [OK] Estrategia: {strategy_name}")
        logger.info(f"   * [OK] {len(resultados_tsl)} valores de TSL probados")
        logger.info(f"   * [OK] Mejor rendimiento encontrado: {mejor_rendimiento['Rendimiento_Total']:.2f}% (TSL {mejor_rendimiento['TSL']})")
        logger.info(f"   * [OK] Mejor Sharpe Ratio: {mejor_sharpe['Sharpe_Ratio']:.3f} (TSL {mejor_sharpe['TSL']})")
        logger.info(f"   * [OK] TSL óptimo recomendado: {mejor_compuesto['TSL']}")

        if ruta_modelo:
            logger.info("\n[FILES] Archivos generados:")
            logger.info("   * Gráficos guardados en: charts/")
            logger.info(f"   * Modelo de producción: {ruta_modelo}")
        logger.info("\n[READY] ✅ Sistema BZ Alpha optimizado y listo para producción")

        enviar_notificacion_exito(
            ticker=asset_config.TICKER,
            rendimiento=mejor_rendimiento['Rendimiento_Total'],
            sharpe=mejor_sharpe['Sharpe_Ratio'],
            tsl_optimo=mejor_compuesto['TSL']
        )

        return True

    except Exception as exc:
        logger.critical(f"\n[CRITICAL] ERROR CRÍTICO EN EL PIPELINE: {str(exc)}")
        logger.debug(f"[DEBUG] Tipo de error: {type(exc).__name__}")
        logger.debug("[DEBUG] Traceback completo:", exc_info=True)

        error_mensaje = f"{type(exc).__name__}: {str(exc)}"
        enviar_notificacion_error(asset_config.TICKER, error_mensaje)

        raise

