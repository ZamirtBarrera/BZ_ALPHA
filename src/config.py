"""
BZ Alpha - Configuración Global v1.2 (EXPERIMENTAL)
Centraliza todas las constantes y parámetros del proyecto.

VERSIÓN EXPERIMENTAL: CONTEXTO DE LARGO PLAZO
==============================================
Prueba de hipótesis: ¿Mejora el modelo con visión macro (SMA200)?

Baseline a superar (v1.1):
- Features: 9 características técnicas
- TSL: 20%
- Rendimiento: +133.86%
- Sharpe: 0.393
- Max DD: -70.54%

Versión experimental (v1.2):
- Features: 10 características (9 + Dist_SMA200)
- TSL: 20%
- Hipótesis: Capturar mejor las tendencias alcistas macro
"""

from datetime import datetime

# ============================================================================
# CONFIGURACIÓN DE DATOS
# ============================================================================

# Activo financiero a analizar
TICKER = 'BTC-USD'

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
MODELO_A_USAR = 'XGBoost'  # Cambiar a 'RandomForest' para usar Random Forest

# ============================================================================
# CONFIGURACIÓN DE CARACTERÍSTICAS TÉCNICAS
# ============================================================================

# Lista de características para el modelo
# Versión 2.1 (EXPERIMENTAL): 10 características + Contexto Largo Plazo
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
    'Dist_SMA200'       # Distancia % al SMA 200 (NUEVO - Tendencia largo plazo)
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
# OPTIMIZADO: Valor encontrado mediante experimentación sistemática
# Rendimiento validado: +133.86% | Sharpe: 0.393 | Max DD: -70.54%
TRAILING_STOP_PCT = 0.20  # 20% de distancia desde el precio máximo alcanzado