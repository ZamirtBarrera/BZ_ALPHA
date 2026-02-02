"""
BZ Alpha - Optimizador Profesional de Hiperparámetros
Script standalone para ejecutar optimización de hiperparámetros con Optuna.

Uso:
    python optimize_pro.py --asset btc_usd --trials 100
    python optimize_pro.py --asset googl --trials 50
    python optimize_pro.py --asset meta --trials 200
"""

import argparse
import importlib
import json
import sys
from pathlib import Path
from typing import Dict, Optional

import pandas as pd

from src.core.logger_config import setup_logging
from src.core.pipeline.step_01_data import ejecutar_paso_1
from src.core.pipeline.step_02_features import ejecutar_paso_2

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


def guardar_resultados(best_params: Dict, asset_name: str, output_dir: str = "optimization_results") -> str:
    """
    Guarda los parámetros optimizados en un archivo JSON.
    
    Args:
        best_params: Diccionario con los mejores parámetros encontrados
        asset_name: Nombre del activo
        output_dir: Directorio donde guardar los resultados
    
    Returns:
        Ruta del archivo guardado
    """
    # Crear directorio si no existe
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # Nombre del archivo
    filename = f"{output_dir}/{asset_name}_optimized_params.json"
    
    # Guardar en JSON
    with open(filename, 'w') as f:
        json.dump(best_params, f, indent=4, default=str)
    
    logger.info(f"[SAVE] ✅ Parámetros optimizados guardados en: {filename}")
    return filename


def parse_arguments() -> argparse.Namespace:
    """Parsea los argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="BZ Alpha - Optimizador Profesional de Hiperparámetros",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Ejemplos de uso:
  python optimize_pro.py --asset btc_usd --trials 100
  python optimize_pro.py --asset googl --trials 50
  python optimize_pro.py --asset meta --strategy btc_swing_v1 --trials 200
""",
    )

    parser.add_argument(
        "--asset",
        type=str,
        required=True,
        help="Nombre del activo a optimizar (ej: 'btc_usd', 'googl', 'meta'). Debe existir config/assets/<asset>.py",
    )

    parser.add_argument(
        "--strategy",
        type=str,
        default="btc_swing_v1",
        help="Nombre de la estrategia a utilizar (default: btc_swing_v1). Debe existir src/strategies/<strategy>/",
    )

    parser.add_argument(
        "--trials",
        type=int,
        default=100,
        help="Número de trials de Optuna a ejecutar (default: 100)",
    )

    parser.add_argument(
        "--output-dir",
        type=str,
        default="optimization_results",
        help="Directorio donde guardar los resultados (default: optimization_results)",
    )

    return parser.parse_args()


def main() -> None:
    """Función principal del optimizador."""
    args = parse_arguments()

    logger.info("=" * 80)
    logger.info("BZ ALPHA - OPTIMIZADOR PROFESIONAL DE HIPERPARÁMETROS")
    logger.info("=" * 80)
    logger.info(f"[ARGS] Activo: {args.asset}")
    logger.info(f"[ARGS] Estrategia: {args.strategy}")
    logger.info(f"[ARGS] Trials: {args.trials}")
    logger.info(f"[ARGS] Directorio de salida: {args.output_dir}")
    logger.info("=" * 80)

    # Cargar configuración del activo
    asset_config = cargar_configuracion_activo(args.asset)
    
    # Cargar módulos de la estrategia
    strategy_modules = cargar_modulos_estrategia(args.strategy)
    
    # Verificar que existe el optimizador
    hyperparameter_optimizer = strategy_modules.get("hyperparameter_optimizer")
    if hyperparameter_optimizer is None:
        logger.error("[ERROR] ❌ No se encontró el módulo hyperparameter_optimizer para la estrategia.")
        logger.error("[ERROR] Verifique que exista el archivo hyperparameter_optimizer.py en la estrategia.")
        sys.exit(1)

    try:
        # Paso 1: Descargar datos históricos
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 1] DESCARGA DE DATOS HISTÓRICOS")
        logger.info("=" * 60)
        datos_raw = ejecutar_paso_1(asset_config)
        if datos_raw is None or datos_raw.empty:
            logger.error("[FAIL] No se pudieron obtener los datos.")
            sys.exit(1)

        # Paso 2: Crear características técnicas
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 2] CREACIÓN DE CARACTERÍSTICAS TÉCNICAS")
        logger.info("=" * 60)
        datos_completos = ejecutar_paso_2(datos_raw, strategy_modules, asset_config)
        if datos_completos is None or datos_completos.empty:
            logger.error("[FAIL] No se pudieron crear las características.")
            sys.exit(1)

        # Preparar datos para optimización (últimos 3 años o todos los disponibles)
        fecha_inicio_optim = datos_completos.index[0]
        fecha_fin_optim = fecha_inicio_optim + pd.DateOffset(years=3)
        if fecha_fin_optim > datos_completos.index[-1]:
            fecha_fin_optim = datos_completos.index[-1]

        datos_optimizacion = datos_completos.loc[fecha_inicio_optim:fecha_fin_optim].copy()
        
        logger.info("\n" + "=" * 60)
        logger.info("[OPTIM] PREPARACIÓN DE DATOS PARA OPTIMIZACIÓN")
        logger.info("=" * 60)
        logger.info(f"[OPTIM] Período de optimización: {fecha_inicio_optim.date()} a {fecha_fin_optim.date()}")
        logger.info(f"[OPTIM] Total de registros: {len(datos_optimizacion)}")
        logger.info(f"[OPTIM] Características: {len(asset_config.FEATURES)}")

        # Paso 3: Ejecutar optimización con Optuna
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 3] OPTIMIZACIÓN CON OPTUNA")
        logger.info("=" * 60)
        logger.info(f"[OPTIM] Iniciando optimización con {args.trials} trials...")
        logger.info("[OPTIM] Esto puede tomar varios minutos. Por favor, espere...")

        best_params: Optional[Dict] = hyperparameter_optimizer.optimize_hyperparameters(
            datos=datos_optimizacion,
            features=asset_config.FEATURES,
            target=asset_config.TARGET,
            n_trials=args.trials
        )

        if best_params is None:
            logger.critical("[CRITICAL] La optimización con Optuna falló o devolvió None.")
            logger.critical("[CRITICAL] Revisar logs de Optuna en hyperparameter_optimizer.py para detalles.")
            sys.exit(1)

        # Mostrar resultados
        logger.info("\n" + "=" * 80)
        logger.info("✅ OPTIMIZACIÓN COMPLETADA CON ÉXITO")
        logger.info("=" * 80)
        logger.info("\n[RESULTADO] 🏆 MEJORES PARÁMETROS ENCONTRADOS:")
        for param_name, param_value in best_params.items():
            logger.info(f"            • {param_name:20s}: {param_value}")

        # Guardar resultados en JSON
        output_file = guardar_resultados(best_params, args.asset, args.output_dir)

        logger.info("\n" + "=" * 80)
        logger.info("📋 RESUMEN FINAL")
        logger.info("=" * 80)
        logger.info(f"[SUCCESS] ✅ Optimización completada exitosamente")
        logger.info(f"[SUCCESS] ✅ Activo: {args.asset}")
        logger.info(f"[SUCCESS] ✅ Estrategia: {args.strategy}")
        logger.info(f"[SUCCESS] ✅ Trials ejecutados: {args.trials}")
        logger.info(f"[SUCCESS] ✅ Parámetros guardados en: {output_file}")
        logger.info("=" * 80)

        # Imprimir JSON para fácil copia
        print("\n" + "=" * 80)
        print("📋 PARÁMETROS OPTIMIZADOS (JSON):")
        print("=" * 80)
        print(json.dumps(best_params, indent=4, default=str))
        print("=" * 80)

    except Exception as exc:
        logger.critical(f"\n[CRITICAL] ERROR CRÍTICO EN LA OPTIMIZACIÓN: {str(exc)}")
        logger.debug(f"[DEBUG] Tipo de error: {type(exc).__name__}")
        logger.debug("[DEBUG] Traceback completo:", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
