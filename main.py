"""
BZ Alpha - Lanzador Principal
"""

import argparse
import importlib
import sys
from typing import Dict

from src.core.logger_config import setup_logging
from src.core.pipeline.orchestrator import ejecutar_pipeline_completo


logger = setup_logging()


def cargar_configuracion_activo(asset_name: str):
    """
    Carga dinámicamente la configuración de un activo.
    
    Busca primero en src.config.assets (ruta nueva modular) y luego
    en config.assets (ruta antigua) como fallback.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
    
    Returns:
        Módulo de configuración del activo
    """
    # Rutas de búsqueda en orden de prioridad
    rutas_busqueda = [
        f"src.config.assets.{asset_name}",  # Ruta nueva (prioridad)
        f"config.assets.{asset_name}"       # Ruta antigua (fallback)
    ]
    
    ultimo_error = None
    
    for ruta in rutas_busqueda:
        try:
            logger.info(f"[CONFIG] Intentando cargar configuración desde: {ruta}")
            asset_config = importlib.import_module(ruta)
            logger.info(f"[CONFIG] ✅ Configuración cargada exitosamente desde: {ruta}")
            return asset_config
        except ModuleNotFoundError as e:
            ultimo_error = e
            logger.debug(f"[CONFIG] No se encontró en {ruta}, intentando siguiente ruta...")
            continue
        except Exception as exc:
            logger.error(f"[CONFIG] ❌ Error cargando configuración desde {ruta}: {str(exc)}")
            ultimo_error = exc
            continue
    
    # Si llegamos aquí, ninguna ruta funcionó
    logger.error(f"[CONFIG] ❌ No se encontró configuración para el activo: {asset_name}")
    logger.error(f"[CONFIG] Rutas intentadas:")
    logger.error(f"[CONFIG]   1. src/config/assets/{asset_name}.py (prioridad)")
    logger.error(f"[CONFIG]   2. config/assets/{asset_name}.py (fallback)")
    logger.error(f"[CONFIG] Último error: {ultimo_error}")
    sys.exit(1)


def cargar_modulos_estrategia(strategy_name: str) -> Dict[str, object]:
    """
    Carga dinámicamente los módulos core de una estrategia específica.
    """
    try:
        logger.info(f"[STRATEGY] Cargando estrategia: {strategy_name}")
        base_path = f"src.strategies.{strategy_name}"
        feature_engineering = importlib.import_module(f"{base_path}.feature_engineering")
        model_trainer = importlib.import_module(f"{base_path}.model_trainer")
        backtester = importlib.import_module(f"{base_path}.backtester")

        try:
            hyperparameter_optimizer = importlib.import_module(f"{base_path}.hyperparameter_optimizer")
        except ModuleNotFoundError:
            hyperparameter_optimizer = None
            logger.warning("[STRATEGY] ⚠️ No se encontró hyperparameter_optimizer.py; Optuna se omitirá.")

        logger.info("[STRATEGY] ✅ Estrategia cargada exitosamente")
        return {
            "feature_engineering": feature_engineering,
            "model_trainer": model_trainer,
            "backtester": backtester,
            "hyperparameter_optimizer": hyperparameter_optimizer,
        }
    except ModuleNotFoundError as exc:
        logger.error(f"[STRATEGY] ❌ No se encontró la estrategia: {strategy_name}")
        logger.error(f"[STRATEGY] Error: {str(exc)}")
        sys.exit(1)
    except Exception as exc:
        logger.error(f"[STRATEGY] ❌ Error cargando estrategia: {str(exc)}")
        sys.exit(1)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="BZ Alpha - Sistema de Trading Algorítmico Multi-Activo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Ejemplos de uso:
  python main.py --asset btc_usd --mode backtest
  python main.py --asset btc_usd --mode live
  python main.py --asset eth_usd --strategy eth_swing_v1 --mode backtest
""",
    )

    parser.add_argument(
        "--asset",
        type=str,
        default="btc_usd",
        help="Nombre del activo a operar (default: btc_usd). Debe existir config/assets/<asset>.py",
    )

    parser.add_argument(
        "--strategy",
        type=str,
        default="btc_swing_v1",
        help="Nombre de la estrategia a utilizar (default: btc_swing_v1). Debe existir src/strategies/<strategy>/",
    )

    parser.add_argument(
        "--mode",
        type=str,
        choices=["backtest", "live"],
        default="backtest",
        help="Modo de ejecución: backtest (entrenar y optimizar) o live (trading en vivo)",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_arguments()

    logger.info("=" * 80)
    logger.info("BZ ALPHA - SISTEMA DE TRADING ALGORÍTMICO")
    logger.info("=" * 80)
    logger.info(f"[ARGS] Activo: {args.asset}")
    logger.info(f"[ARGS] Estrategia: {args.strategy}")
    logger.info(f"[ARGS] Modo: {args.mode}")
    logger.info("=" * 80)

    if args.mode != "backtest":
        logger.error("[MODE] ❌ Solo el modo 'backtest' está implementado en el orquestador modular.")
        sys.exit(1)

    asset_config = cargar_configuracion_activo(args.asset)
    strategy_modules = cargar_modulos_estrategia(args.strategy)

    try:
        ejecutar_pipeline_completo(
            asset_config=asset_config,
            strategy_modules=strategy_modules,
            asset_name=args.asset,
            strategy_name=args.strategy,
        )
    except Exception as exc:
        logger.critical(f"[CRITICAL] Ejecución abortada por error: {str(exc)}")
        sys.exit(1)


if __name__ == "__main__":
    main()

