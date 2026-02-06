"""
BZ Alpha - Entrenador de Laboratorio (Aislado)
Script para entrenar modelos de Machine Learning para activos específicos del laboratorio.
Permite pruebas quirúrgicas sin afectar el entorno de producción de la flota completa.
"""

# FIX: Configurar backend de Matplotlib ANTES de cualquier importación que lo use
import matplotlib
matplotlib.use('Agg')  # <--- FIX: Fuerza modo sin interfaz gráfica para evitar errores de hilos

# FIX: Configurar UTF-8 para Windows
import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import os
import subprocess
import importlib
import argparse
from pathlib import Path
from typing import List, Tuple, Optional
from datetime import datetime
import logging
from tqdm import tqdm


# ============================================================================
# CONFIGURACIÓN DE LABORATORIO
# ============================================================================

# Importar configuración central
from src.config.settings import ACTIVE_TICKERS

# Convertir tickers al formato de nombres de archivo (minúsculas, guiones a guiones bajos)
def ticker_to_filename(ticker: str) -> str:
    """Convierte un ticker (ej: 'FTM-USD') al formato de nombre de archivo (ej: 'ftm_usd')."""
    return ticker.lower().replace('-', '_')

# Lista de activos del laboratorio por defecto (nuevos activos agregados)
# Por defecto: FTM-USD, RNDR-USD, INJ-USD (los nuevos activos de la estrategia Volatility Edition)
NEW_ASSETS_TICKERS = ['FTM-USD', 'RNDR-USD', 'INJ-USD']
LAB_ASSETS = [ticker_to_filename(ticker) for ticker in NEW_ASSETS_TICKERS]

# Archivo de log para errores
LOG_FILE = 'logs/train_lab.log'

# Estrategia por defecto
DEFAULT_STRATEGY = 'btc_swing_v1'


# ============================================================================
# CONFIGURACIÓN DE LOGGING
# ============================================================================

def setup_lab_logging():
    """Configura el sistema de logging para el entrenamiento de laboratorio."""
    # Crear directorio de logs si no existe
    log_dir = Path(LOG_FILE).parent
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Configurar logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - [LAB] - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(LOG_FILE, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    return logging.getLogger(__name__)


logger = setup_lab_logging()


# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================

def load_asset_config(asset_name: str) -> Optional[object]:
    """
    Carga la configuración de un activo para obtener el TICKER.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
    
    Returns:
        Módulo de configuración del activo o None si falla
    """
    rutas_busqueda = [
        f"src.config.assets.{asset_name}",  # Ruta nueva (prioridad)
        f"config.assets.{asset_name}"       # Ruta antigua (fallback)
    ]
    
    for ruta in rutas_busqueda:
        try:
            asset_config = importlib.import_module(ruta)
            return asset_config
        except (ModuleNotFoundError, ImportError):
            continue
    
    return None


def clean_previous_files(asset_name: str) -> None:
    """
    Elimina archivos residuales (modelo y reporte) antes de entrenar un activo.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
    """
    files_removed = []
    
    # Construir ruta del modelo esperado
    ruta_modelo = f'models/bz_alpha_model_{asset_name}.joblib'
    
    # Construir ruta del reporte esperado
    # Primero necesitamos obtener el TICKER de la configuración
    asset_config = load_asset_config(asset_name)
    
    if asset_config and hasattr(asset_config, 'TICKER'):
        ticker = asset_config.TICKER
        # Sanitizar ticker para nombre de archivo (reemplazar caracteres especiales)
        ticker_sanitizado = ticker.replace('/', '-').replace(' ', '_')
        ruta_reporte = f'reports/trade_log_{ticker_sanitizado}.csv'
    else:
        # Si no podemos obtener el TICKER, intentar con el asset_name convertido
        # Convertir btc_usd -> BTC-USD (aproximación)
        ticker_approx = asset_name.upper().replace('_', '-')
        ruta_reporte = f'reports/trade_log_{ticker_approx}.csv'
        logger.warning(f"[LAB] ⚠️  No se pudo cargar configuración para {asset_name}. "
                      f"Usando ruta aproximada para reporte: {ruta_reporte}")
    
    # Eliminar modelo si existe
    if os.path.exists(ruta_modelo):
        try:
            os.remove(ruta_modelo)
            files_removed.append(ruta_modelo)
            logger.debug(f"[LAB] Eliminado: {ruta_modelo}")
        except Exception as e:
            logger.warning(f"[LAB] ⚠️  No se pudo eliminar {ruta_modelo}: {str(e)}")
    
    # Eliminar reporte si existe
    if os.path.exists(ruta_reporte):
        try:
            os.remove(ruta_reporte)
            files_removed.append(ruta_reporte)
            logger.debug(f"[LAB] Eliminado: {ruta_reporte}")
        except Exception as e:
            logger.warning(f"[LAB] ⚠️  No se pudo eliminar {ruta_reporte}: {str(e)}")
    
    # Log informativo si se eliminaron archivos
    if files_removed:
        logger.info(f"[LAB] 🧹 Limpieza realizada: Archivos anteriores eliminados para {asset_name}")
        for file_path in files_removed:
            logger.info(f"[LAB]    • {file_path}")


def execute_training(asset_name: str, strategy: str = DEFAULT_STRATEGY) -> Tuple[bool, Optional[str]]:
    """
    Ejecuta el entrenamiento para un activo específico.
    
    Antes de entrenar, elimina archivos residuales (modelo y reporte) para
    asegurar que siempre se entrene desde cero.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
        strategy: Nombre de la estrategia a usar (default: 'btc_swing_v1')
    
    Returns:
        Tupla (éxito, mensaje_error)
        - éxito: True si el entrenamiento fue exitoso, False en caso contrario
        - mensaje_error: Mensaje de error si falló, None si fue exitoso
    """
    # Mensaje especial para PEPE
    if asset_name == 'pepe_usd':
        print(f"\n[LAB] 🚀 Iniciando entrenamiento forzado para: PEPE-USD")
    else:
        print(f"\n[LAB] 🚀 Entrenando {asset_name}...")
    logger.info(f"[LAB] 🚀 Iniciando entrenamiento para: {asset_name}")
    
    # Limpiar archivos residuales antes de entrenar
    clean_previous_files(asset_name)
    
    # Construir comando
    cmd = [
        sys.executable,  # python (del entorno actual)
        'main.py',
        '--asset', asset_name,
        '--strategy', strategy,
        '--mode', 'backtest'
    ]
    
    try:
        # Ejecutar comando
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=None,  # Sin timeout (los entrenamientos pueden tardar mucho)
            check=False   # No lanzar excepción si falla
        )
        
        # Verificar resultado
        if result.returncode == 0:
            print(f"[LAB] ✅ Entrenamiento completado exitosamente: {asset_name}")
            logger.info(f"[LAB] ✅ Entrenamiento completado exitosamente: {asset_name}")
            return True, None
        else:
            error_msg = f"Exit code: {result.returncode}"
            if result.stderr:
                # Extraer las últimas líneas del error para hacerlo más legible
                error_lines = result.stderr.strip().split('\n')
                if len(error_lines) > 0:
                    error_msg = error_lines[-1]  # Última línea del error
            
            logger.error(f"[LAB] ❌ Fallo en entrenamiento de {asset_name}: {error_msg}")
            
            # Guardar error completo en log
            logger.debug(f"[LAB] STDOUT para {asset_name}:\n{result.stdout}")
            logger.debug(f"[LAB] STDERR para {asset_name}:\n{result.stderr}")
            
            return False, error_msg
            
    except subprocess.TimeoutExpired:
        error_msg = "Timeout: El proceso tardó demasiado tiempo"
        logger.error(f"[LAB] ❌ Timeout en entrenamiento de {asset_name}")
        return False, error_msg
        
    except Exception as e:
        error_msg = f"Error inesperado: {str(e)}"
        logger.error(f"[LAB] ❌ Excepción en entrenamiento de {asset_name}: {error_msg}")
        return False, error_msg


def train_lab(assets: List[str] = None, strategy: str = DEFAULT_STRATEGY) -> Tuple[List[str], List[Tuple[str, str]]]:
    """
    Entrena modelos para los activos del laboratorio definidos en LAB_ASSETS.
    
    Args:
        assets: Lista de activos a entrenar (si es None, usa LAB_ASSETS)
        strategy: Nombre de la estrategia a usar
    
    Returns:
        Tupla (activos_exitosos, activos_fallidos)
        - activos_exitosos: Lista de nombres de activos entrenados exitosamente
        - activos_fallidos: Lista de tuplas (nombre_activo, mensaje_error)
    """
    if assets is None:
        assets = LAB_ASSETS
    
    logger.info(f"[LAB] 📊 Total de activos del laboratorio a entrenar: {len(assets)}")
    logger.info(f"[LAB] 🎯 Estrategia: {strategy}")
    logger.info(f"[LAB] 📋 Activos: {', '.join(assets)}")
    logger.info("=" * 80)
    
    # Listas para resultados
    successful = []
    failed = []
    
    # Iterar sobre cada activo
    for i, asset_name in enumerate(assets, 1):
        print(f"\n{'='*80}")
        print(f"[LAB] [{i}/{len(LAB_ASSETS)}] Procesando activo: {asset_name.upper()}")
        print(f"{'='*80}")
        logger.info(f"\n[LAB] [{i}/{len(LAB_ASSETS)}] Procesando: {asset_name}")
        logger.info("-" * 80)
        
        success, error_msg = execute_training(asset_name, strategy)
        
        if success:
            successful.append(asset_name)
        else:
            failed.append((asset_name, error_msg or "Error desconocido"))
        
        logger.info("-" * 80)
    
    return successful, failed


def print_summary(successful: List[str], failed: List[Tuple[str, str]]):
    """
    Imprime un resumen del entrenamiento del laboratorio.
    
    Args:
        successful: Lista de activos entrenados exitosamente
        failed: Lista de tuplas (activo, error) para los fallos
    """
    print("\n" + "=" * 80)
    print("📊 RESUMEN DE ENTRENAMIENTO DE LABORATORIO")
    print("=" * 80)
    
    total = len(successful) + len(failed)
    
    print(f"\nTotal de activos procesados: {total}")
    print(f"✅ Modelos entrenados exitosamente: {len(successful)}")
    print(f"❌ Fallos: {len(failed)}")
    
    if successful:
        print(f"\n✅ Modelos entrenados exitosamente: [{', '.join(successful)}]")
    
    if failed:
        print(f"\n❌ Fallos:")
        for asset_name, error_msg in failed:
            print(f"   - {asset_name}: {error_msg}")
    
    print("\n" + "=" * 80)
    
    # Guardar resumen en log
    logger.info("=" * 80)
    logger.info("RESUMEN DE ENTRENAMIENTO DE LABORATORIO")
    logger.info("=" * 80)
    logger.info(f"Total procesados: {total} | Exitosos: {len(successful)} | Fallos: {len(failed)}")
    
    if successful:
        logger.info(f"Exitosos: {', '.join(successful)}")
    
    if failed:
        for asset_name, error_msg in failed:
            logger.error(f"Fallido: {asset_name} - {error_msg}")


# ============================================================================
# PUNTO DE ENTRADA
# ============================================================================

def main():
    """Función principal del entrenador de laboratorio."""
    parser = argparse.ArgumentParser(description='Entrenador de Laboratorio BZ Alpha')
    parser.add_argument('--asset', type=str, help='Activo específico a entrenar (ej: ltc_usd)')
    args = parser.parse_args()
    
    # Si se proporciona --asset, usar solo ese activo
    assets_to_train = LAB_ASSETS.copy()
    if args.asset:
        assets_to_train = [args.asset]
    
    start_time = datetime.now()
    
    print("=" * 80)
    print("BZ ALPHA - ENTRENADOR DE LABORATORIO (AISLADO)")
    print("=" * 80)
    print(f"Inicio: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Activos del laboratorio: {', '.join(assets_to_train)}")
    print()
    
    logger.info("=" * 80)
    logger.info("INICIO DE ENTRENAMIENTO DE LABORATORIO")
    logger.info("=" * 80)
    
    try:
        # Entrenar activos del laboratorio
        successful, failed = train_lab(assets=assets_to_train)
        
        # Imprimir resumen
        print_summary(successful, failed)
        
        # Tiempo total
        end_time = datetime.now()
        duration = end_time - start_time
        print(f"\n⏱️  Tiempo total: {duration}")
        logger.info(f"Tiempo total de ejecución: {duration}")
        
        # Código de salida
        exit_code = 0 if len(failed) == 0 else 1
        print(f"\nCódigo de salida: {exit_code}")
        
        return exit_code
        
    except KeyboardInterrupt:
        logger.warning("[LAB] ⚠️  Proceso interrumpido por el usuario (Ctrl+C)")
        print("\n⚠️  Proceso interrumpido por el usuario")
        return 130
        
    except Exception as e:
        logger.critical(f"[LAB] ❌ Error crítico: {str(e)}", exc_info=True)
        print(f"\n❌ Error crítico: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

