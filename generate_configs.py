"""
BZ Alpha - Generador Masivo de Configuraciones de Activos
Script utilitario para generar archivos de configuración para múltiples activos.
"""

import os
from pathlib import Path
from typing import List

# Importar configuración central
from src.config.settings import STOCKS_CRAZY_5, CRYPTO_ARMY_15


# ============================================================================
# LISTAS DE ACTIVOS
# ============================================================================

# --- BZ ALPHA: VOLATILITY EDITION ---
# Convertir formatos: BTC-USD -> BTC/USD para compatibilidad con el generador
CRYPTOS = [crypto.replace('-', '/') for crypto in CRYPTO_ARMY_15]
STOCKS = STOCKS_CRAZY_5


# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================

def sanitize_name(asset: str) -> str:
    """
    Sanitiza el nombre del activo para usarlo como nombre de archivo.
    - Convierte a minúsculas
    - Reemplaza '/' con '_'
    
    Ejemplos:
        'BTC/USD' -> 'btc_usd'
        'NVDA' -> 'nvda'
    """
    return asset.lower().replace('/', '_')


def generate_config_content(ticker: str, filename: str) -> str:
    """
    Genera el contenido del archivo de configuración usando la plantilla base.
    
    Genera archivos con variables globales directas (no clases) para compatibilidad
    con el sistema existente que espera TICKER, FEATURES, etc. como atributos del módulo.
    
    Args:
        ticker: El símbolo del activo (ej: 'BTC/USD', 'NVDA')
        filename: El nombre del archivo (ej: 'btc_usd', 'nvda')
    
    Returns:
        El contenido completo del archivo Python como string
    """
    # Normalizar el ticker: para cryptos convertir BTC/USD -> BTC-USD, para stocks mantener igual
    if '/' in ticker:
        normalized_ticker = ticker.replace('/', '-')
        asset_name = ticker.split('/')[0]
    else:
        normalized_ticker = ticker
        asset_name = ticker
    
    template = f'''"""
BZ Alpha - Configuración para {asset_name}
Configuración del activo {ticker}.
"""

from datetime import datetime

# ============================================================================
# CONFIGURACIÓN DE DATOS
# ============================================================================

# Activo financiero a analizar
TICKER = '{normalized_ticker}'

# Rango de fechas para análisis histórico
FECHA_INICIO = '2017-01-01'
FECHA_FIN = datetime.now().strftime('%Y-%m-%d')

# ============================================================================
# CONFIGURACIÓN WALK-FORWARD ANALYSIS
# ============================================================================

# Tamaño de ventana de entrenamiento (en días)
TRAIN_WINDOW_SIZE = 365

# Tamaño de ventana de prueba (en días)
TEST_WINDOW_SIZE = 30

# ============================================================================
# CONFIGURACIÓN DE MODELO
# ============================================================================

# Modelo a utilizar: 'RandomForest' o 'XGBoost'
MODELO_A_USAR = 'XGBoost'

# ============================================================================
# CONFIGURACIÓN DE CARACTERÍSTICAS TÉCNICAS
# ============================================================================

# Lista de características para el modelo
# Versión 3.5 (SALIDA ASIMÉTRICA): 13 características COMPLETAS
FEATURES = [
    'SMA_20',           # Media móvil simple 20 períodos
    'SMA_50',           # Media móvil simple 50 períodos
    'Return',           # Retorno diario
    'Volatility',       # Volatilidad móvil 20 períodos
    'RSI',              # Relative Strength Index
    'ADX_14',           # Average Directional Index
    'MACDh_12_26_9',    # MACD Histograma
    'BBP_20_2.0_2.0',   # Bollinger Bands %B (posición relativa)
    'STOCHk_14_3_3',    # Stochastic Oscillator %K
    'ATR_14',           # Average True Range (volatilidad + gestión de riesgo)
    'Dist_SMA200',      # Distancia % al SMA 200 (tendencia largo plazo)
    'BBW_20_2.0',       # Bollinger Band Width (medida de volatilidad)
    'ROC_10'            # Rate of Change (momentum de corto plazo)
]

# Variable objetivo
TARGET = 'Target'

# ============================================================================
# CONFIGURACIÓN DE BACKTESTING
# ============================================================================

# Costos de transacción (como porcentaje)
COSTOS_TRANSACCION = 0.001  # 0.1%

# ============================================================================
# CONFIGURACIÓN DE TRAILING STOP LOSS
# ============================================================================

# Porcentaje de Trailing Stop Loss (como decimal)
TRAILING_STOP_PCT = 0.20  # 20% de distancia desde el precio máximo alcanzado
'''
    return template


def generate_config_files(output_dir: str = 'src/config/assets') -> List[str]:
    """
    Genera archivos de configuración para todos los activos definidos.
    
    Args:
        output_dir: Directorio donde se crearán los archivos
    
    Returns:
        Lista de nombres de archivos creados
    """
    # Crear directorio si no existe
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    created_files = []
    all_assets = CRYPTOS + STOCKS
    
    print(f"[GENERADOR] Iniciando generación de configuraciones...")
    print(f"[GENERADOR] Total de activos: {len(all_assets)} ({len(CRYPTOS)} cryptos, {len(STOCKS)} stocks)")
    print(f"[GENERADOR] Directorio destino: {output_dir}\n")
    
    for asset in all_assets:
        filename = sanitize_name(asset)
        filepath = output_path / f"{filename}.py"
        
        # Generar contenido
        content = generate_config_content(asset, filename)
        
        # Escribir archivo
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        created_files.append(filename)
        print(f"  [OK] Creado: {filepath}")
    
    return created_files


# ============================================================================
# PUNTO DE ENTRADA
# ============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("BZ ALPHA - GENERADOR MASIVO DE CONFIGURACIONES")
    print("=" * 70)
    print()
    
    try:
        created_files = generate_config_files()
        
        print()
        print("=" * 70)
        print("[OK] GENERACION COMPLETADA")
        print("=" * 70)
        print(f"\nTotal de archivos creados: {len(created_files)}")
        print("\nArchivos generados:")
        for i, filename in enumerate(created_files, 1):
            print(f"  {i:2d}. {filename}.py")
        
        print("\n" + "=" * 70)
        
    except Exception as e:
        print(f"\n[ERROR] ERROR durante la generacion: {str(e)}")
        import traceback
        traceback.print_exc()
        exit(1)

