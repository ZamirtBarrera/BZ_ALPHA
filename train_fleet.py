"""
BZ Alpha - Entrenador de Flota de Modelos (MLOps)
Script maestro para entrenar modelos de Machine Learning para múltiples activos de forma desatendida.
"""

# FIX: Configurar backend de Matplotlib ANTES de cualquier importación que lo use
import matplotlib
matplotlib.use('Agg')  # <--- FIX: Fuerza modo sin interfaz gráfica para evitar errores de hilos

import os
import subprocess
import sys
import importlib
from pathlib import Path
from typing import List, Tuple, Optional
from datetime import datetime
import logging
import joblib
import pandas as pd

# Importar configuración central
from src.config.settings import ACTIVE_TICKERS


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

# Directorios donde buscar configuraciones (orden de prioridad)
ASSETS_DIRS = [
    'src/config/assets',  # Nuevo directorio (preferido) - PRIORIDAD MÁXIMA
    'config/assets',      # Directorio existente (fallback) - Solo si no existe src/config/assets
]

# Archivo de log para errores
LOG_FILE = 'logs/train_fleet.log'

# Estrategia por defecto
DEFAULT_STRATEGY = 'btc_swing_v1'


# ============================================================================
# CONFIGURACIÓN DE LOGGING
# ============================================================================

def setup_fleet_logging():
    """Configura el sistema de logging para el entrenamiento de flota."""
    # Crear directorio de logs si no existe
    log_dir = Path(LOG_FILE).parent
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Configurar logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - [FLEET] - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(LOG_FILE, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    return logging.getLogger(__name__)


logger = setup_fleet_logging()


# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================

def find_assets_directory() -> Optional[Path]:
    """
    Busca el directorio de activos, priorizando src/config/assets.
    
    Returns:
        Path al directorio de activos si existe, None en caso contrario
    """
    for dir_path in ASSETS_DIRS:
        path = Path(dir_path)
        if path.exists() and path.is_dir():
            logger.info(f"[FLEET] ✅ Directorio encontrado: {dir_path}")
            return path
    
    logger.error(f"[FLEET] ❌ No se encontró ningún directorio de activos en: {ASSETS_DIRS}")
    return None


def scan_asset_files(assets_dir: Path) -> List[str]:
    """
    Escanea el directorio de activos y extrae los nombres de los archivos de configuración.
    
    Args:
        assets_dir: Directorio donde están los archivos de configuración
    
    Returns:
        Lista de nombres de activos (sin extensión .py y sin __init__)
    """
    asset_files = []
    
    # --- BZ ALPHA: VOLATILITY EDITION ---
    # Lista esperada de activos para validación (dinámica desde settings.py)
    # Convertir tickers al formato de nombres de archivo (minúsculas, guiones a guiones bajos)
    def ticker_to_filename(ticker: str) -> str:
        """Convierte un ticker (ej: 'BTC-USD', 'MSTR') al formato de nombre de archivo (ej: 'btc_usd', 'mstr')."""
        return ticker.lower().replace('-', '_')
    
    # Usar ACTIVE_TICKERS (lista maestra dinámica) en lugar de listas hardcodeadas
    ACTIVOS_ESPERADOS = [
        ticker_to_filename(ticker) for ticker in ACTIVE_TICKERS
    ]
    
    # Buscar todos los archivos .py
    for file_path in assets_dir.glob('*.py'):
        filename = file_path.stem  # Nombre sin extensión
        
        # Excluir __init__.py
        if filename == '__init__':
            continue
        
        asset_files.append(filename)
    
    # Ordenar alfabéticamente
    asset_files.sort()
    
    # Validación: verificar que los activos esperados estén presentes
    faltantes = set(ACTIVOS_ESPERADOS) - set(asset_files)
    if faltantes:
        logger.warning(f"[FLEET] ⚠️ Activos esperados no encontrados: {sorted(faltantes)}")
    
    extras = set(asset_files) - set(ACTIVOS_ESPERADOS)
    if extras:
        logger.info(f"[FLEET] ℹ️ Activos adicionales encontrados: {sorted(extras)}")
    
    logger.info(f"[FLEET] 📁 Archivos de configuración encontrados: {len(asset_files)}")
    logger.info(f"[FLEET] 📋 Activos detectados: {', '.join(sorted(asset_files))}")
    
    return asset_files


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
        logger.warning(f"[FLEET] ⚠️  No se pudo cargar configuración para {asset_name}. "
                      f"Usando ruta aproximada para reporte: {ruta_reporte}")
    
    # Eliminar modelo si existe
    if os.path.exists(ruta_modelo):
        try:
            os.remove(ruta_modelo)
            files_removed.append(ruta_modelo)
            logger.debug(f"[FLEET] Eliminado: {ruta_modelo}")
        except Exception as e:
            logger.warning(f"[FLEET] ⚠️  No se pudo eliminar {ruta_modelo}: {str(e)}")
    
    # Eliminar reporte si existe
    if os.path.exists(ruta_reporte):
        try:
            os.remove(ruta_reporte)
            files_removed.append(ruta_reporte)
            logger.debug(f"[FLEET] Eliminado: {ruta_reporte}")
        except Exception as e:
            logger.warning(f"[FLEET] ⚠️  No se pudo eliminar {ruta_reporte}: {str(e)}")
    
    # Log informativo si se eliminaron archivos
    if files_removed:
        logger.info(f"[FLEET] 🧹 Limpieza realizada: Archivos anteriores eliminados para {asset_name}")
        for file_path in files_removed:
            logger.info(f"[FLEET]    • {file_path}")


def extraer_metricas_post_entrenamiento(asset_name: str) -> Tuple[Optional[float], Optional[float]]:
    """
    Extrae el umbral optimizado y el profit factor después del entrenamiento.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
    
    Returns:
        Tupla (umbral_optimizado, profit_factor):
        - umbral_optimizado: Umbral optimizado del modelo o None si no se encuentra
        - profit_factor: Profit Factor calculado del CSV o None si no se encuentra
    """
    umbral_optimizado = None
    profit_factor = None
    
    # 1. Intentar cargar el modelo y extraer el umbral optimizado
    ruta_modelo = f'models/bz_alpha_model_{asset_name}.joblib'
    if os.path.exists(ruta_modelo):
        try:
            modelo_cargado = joblib.load(ruta_modelo)
            if isinstance(modelo_cargado, dict) and 'metadata' in modelo_cargado:
                metadata = modelo_cargado['metadata']
                # Buscar umbral en diferentes claves posibles
                umbral_optimizado = metadata.get('best_threshold') or metadata.get('umbral_long_optimizado')
                if umbral_optimizado is not None:
                    umbral_optimizado = float(umbral_optimizado)
        except Exception as e:
            logger.debug(f"[FLEET] Error cargando modelo para extraer umbral: {str(e)}")
    
    # 2. Intentar leer el CSV del reporte y calcular profit factor
    asset_config = load_asset_config(asset_name)
    if asset_config and hasattr(asset_config, 'TICKER'):
        ticker = asset_config.TICKER
        ticker_sanitizado = ticker.replace('/', '-').replace(' ', '_')
        csv_path = f'reports/trade_log_{ticker_sanitizado}.csv'
    else:
        # Fallback: usar asset_name convertido
        ticker_approx = asset_name.upper().replace('_', '-')
        csv_path = f'reports/trade_log_{ticker_approx}.csv'
    
    if os.path.exists(csv_path):
        try:
            trades_df = pd.read_csv(csv_path)
            if len(trades_df) > 0 and 'return_pct' in trades_df.columns:
                winning_trades = trades_df[trades_df['return_pct'] > 0]
                losing_trades = trades_df[trades_df['return_pct'] <= 0]
                
                total_gains = winning_trades['return_pct'].sum() if len(winning_trades) > 0 else 0
                total_losses = abs(losing_trades['return_pct'].sum()) if len(losing_trades) > 0 else 0
                
                if total_losses > 0:
                    profit_factor = total_gains / total_losses
                elif total_gains > 0:
                    profit_factor = float('inf')
        except Exception as e:
            logger.debug(f"[FLEET] Error leyendo CSV para calcular profit factor: {str(e)}")
    
    return umbral_optimizado, profit_factor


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
    logger.info(f"[FLEET] 🚀 Iniciando entrenamiento para: {asset_name}")
    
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
            logger.info(f"[FLEET] ✅ Entrenamiento completado exitosamente: {asset_name}")
            
            # Extraer métricas post-entrenamiento (umbral optimizado y profit factor)
            umbral_optimizado, profit_factor = extraer_metricas_post_entrenamiento(asset_name)
            
            # Mostrar información en consola
            if umbral_optimizado is not None:
                pf_str = f"{profit_factor:.2f}" if profit_factor is not None and profit_factor != float('inf') else "N/A"
                print(f"[FLEET] Activo: {asset_name} | Nuevo Umbral Optimizado: {umbral_optimizado:.3f} | Profit Factor Val: {pf_str}")
                logger.info(f"[FLEET] Activo: {asset_name} | Nuevo Umbral Optimizado: {umbral_optimizado:.3f} | Profit Factor Val: {pf_str}")
            else:
                logger.warning(f"[FLEET] ⚠️ No se pudo extraer umbral optimizado para {asset_name}")
            
            return True, None
        else:
            error_msg = f"Exit code: {result.returncode}"
            if result.stderr:
                # Extraer las últimas líneas del error para hacerlo más legible
                error_lines = result.stderr.strip().split('\n')
                if len(error_lines) > 0:
                    error_msg = error_lines[-1]  # Última línea del error
            
            logger.error(f"[FLEET] ❌ Fallo en entrenamiento de {asset_name}: {error_msg}")
            
            # Guardar error completo en log
            logger.debug(f"[FLEET] STDOUT para {asset_name}:\n{result.stdout}")
            logger.debug(f"[FLEET] STDERR para {asset_name}:\n{result.stderr}")
            
            return False, error_msg
            
    except subprocess.TimeoutExpired:
        error_msg = "Timeout: El proceso tardó demasiado tiempo"
        logger.error(f"[FLEET] ❌ Timeout en entrenamiento de {asset_name}")
        return False, error_msg
        
    except Exception as e:
        error_msg = f"Error inesperado: {str(e)}"
        logger.error(f"[FLEET] ❌ Excepción en entrenamiento de {asset_name}: {error_msg}")
        return False, error_msg


def train_fleet(strategy: str = DEFAULT_STRATEGY) -> Tuple[List[str], List[Tuple[str, str]]]:
    """
    Entrena modelos para todos los activos encontrados.
    
    Args:
        strategy: Nombre de la estrategia a usar
    
    Returns:
        Tupla (activos_exitosos, activos_fallidos)
        - activos_exitosos: Lista de nombres de activos entrenados exitosamente
        - activos_fallidos: Lista de tuplas (nombre_activo, mensaje_error)
    """
    # Buscar directorio de activos
    assets_dir = find_assets_directory()
    if assets_dir is None:
        logger.error("[FLEET] ❌ No se puede continuar sin directorio de activos")
        return [], [("ERROR", "No se encontró directorio de activos")]
    
    # Escanear archivos
    asset_files = scan_asset_files(assets_dir)
    
    if not asset_files:
        logger.warning("[FLEET] ⚠️ No se encontraron archivos de configuración")
        return [], []
    
    logger.info(f"[FLEET] 📊 Total de activos a entrenar: {len(asset_files)}")
    logger.info(f"[FLEET] 🎯 Estrategia: {strategy}")
    logger.info("=" * 80)
    
    # Listas para resultados
    successful = []
    failed = []
    
    # Iterar sobre cada activo
    for i, asset_name in enumerate(asset_files, 1):
        logger.info(f"\n[FLEET] [{i}/{len(asset_files)}] Procesando: {asset_name}")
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
    Imprime un resumen del entrenamiento de la flota.
    
    Args:
        successful: Lista de activos entrenados exitosamente
        failed: Lista de tuplas (activo, error) para los fallos
    """
    print("\n" + "=" * 80)
    print("📊 RESUMEN DE ENTRENAMIENTO DE FLOTA")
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
    logger.info("RESUMEN DE ENTRENAMIENTO DE FLOTA")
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
    """Función principal del entrenador de flota."""
    start_time = datetime.now()
    
    print("=" * 80)
    print("BZ ALPHA - ENTRENADOR DE FLOTA DE MODELOS (MLOps)")
    print("=" * 80)
    print(f"Inicio: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    logger.info("=" * 80)
    logger.info("INICIO DE ENTRENAMIENTO DE FLOTA")
    logger.info("=" * 80)
    
    try:
        # Entrenar flota
        successful, failed = train_fleet()
        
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
        logger.warning("[FLEET] ⚠️  Proceso interrumpido por el usuario (Ctrl+C)")
        print("\n⚠️  Proceso interrumpido por el usuario")
        return 130
        
    except Exception as e:
        logger.critical(f"[FLEET] ❌ Error crítico: {str(e)}", exc_info=True)
        print(f"\n❌ Error crítico: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

