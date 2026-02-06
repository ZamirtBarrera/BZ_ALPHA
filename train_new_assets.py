"""
BZ Alpha - Entrenador Quirúrgico para Nuevos Activos
Script para entrenar SOLO los nuevos activos agregados a la cartera.
"""

# FIX: Configurar backend de Matplotlib ANTES de cualquier importación que lo use
import matplotlib
matplotlib.use('Agg')  # <--- FIX: Fuerza modo sin interfaz gráfica para evitar errores de hilos

import sys
from pathlib import Path
from typing import List, Tuple, Optional
import logging

# Importar funciones del train_fleet
from train_fleet import (
    setup_fleet_logging,
    find_assets_directory,
    load_asset_config,
    clean_previous_files,
    execute_training,
    print_summary
)

# Configurar logging
logger = setup_fleet_logging()

# --- BZ ALPHA: VOLATILITY EDITION ---
# Nuevos activos a entrenar (solo estos 3)
NEW_ASSETS = ['ftm_usd', 'rndr_usd', 'inj_usd']


def train_new_assets(strategy: str = 'btc_swing_v1') -> Tuple[List[str], List[Tuple[str, str]]]:
    """
    Entrena modelos SOLO para los nuevos activos agregados.
    
    Args:
        strategy: Nombre de la estrategia a usar
    
    Returns:
        Tupla (activos_exitosos, activos_fallidos)
    """
    # Buscar directorio de activos
    assets_dir = find_assets_directory()
    if assets_dir is None:
        logger.error("[NEW_ASSETS] ERROR: No se puede continuar sin directorio de activos")
        return [], [("ERROR", "No se encontró directorio de activos")]
    
    # Verificar que los archivos de configuración existan
    missing = []
    for asset_name in NEW_ASSETS:
        config_file = assets_dir / f"{asset_name}.py"
        if not config_file.exists():
            missing.append(asset_name)
    
    if missing:
        logger.error(f"[NEW_ASSETS] ERROR: Archivos de configuracion faltantes: {missing}")
        return [], [(asset, "Archivo de configuracion no encontrado") for asset in missing]
    
    logger.info(f"[NEW_ASSETS] Total de nuevos activos a entrenar: {len(NEW_ASSETS)}")
    logger.info(f"[NEW_ASSETS] Activos: {', '.join(NEW_ASSETS)}")
    logger.info(f"[NEW_ASSETS] Estrategia: {strategy}")
    logger.info("=" * 80)
    
    # Listas para resultados
    successful = []
    failed = []
    
    # Iterar sobre cada nuevo activo
    for i, asset_name in enumerate(NEW_ASSETS, 1):
        logger.info(f"\n[NEW_ASSETS] [{i}/{len(NEW_ASSETS)}] Procesando: {asset_name}")
        logger.info("-" * 80)
        
        success, error_msg = execute_training(asset_name, strategy)
        
        if success:
            successful.append(asset_name)
        else:
            failed.append((asset_name, error_msg or "Error desconocido"))
        
        logger.info("-" * 80)
    
    return successful, failed


def main():
    """Función principal."""
    logger.info("=" * 80)
    logger.info("BZ ALPHA - ENTRENADOR QUIRURGICO PARA NUEVOS ACTIVOS")
    logger.info("=" * 80)
    logger.info("Este script entrena SOLO los nuevos activos agregados:")
    logger.info("  - FTM-USD (Fantom)")
    logger.info("  - RNDR-USD (Render)")
    logger.info("  - INJ-USD (Injective)")
    logger.info("=" * 80)
    
    try:
        successful, failed = train_new_assets()
        
        # Mostrar resumen
        print_summary(successful, failed)
        
        # Código de salida
        if failed:
            logger.warning(f"[NEW_ASSETS] ADVERTENCIA: {len(failed)} activos fallaron")
            return 1
        else:
            logger.info(f"[NEW_ASSETS] EXITO: Todos los nuevos activos entrenados correctamente")
            return 0
            
    except KeyboardInterrupt:
        logger.warning("\n[NEW_ASSETS] Proceso interrumpido por el usuario (Ctrl+C)")
        return 130
    except Exception as e:
        logger.critical(f"\n[NEW_ASSETS] Error critico: {str(e)}", exc_info=True)
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
