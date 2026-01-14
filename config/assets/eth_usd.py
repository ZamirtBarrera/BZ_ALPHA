"""
BZ Alpha - Configuración Global v3.5 (SALIDA ASIMÉTRICA) - Ethereum
Centraliza todas las constantes y parámetros del proyecto para Ethereum.

VERSIÓN 3.5: LÓGICA DE SALIDA ASIMÉTRICA + 13 CARACTERÍSTICAS
===============================================================
Estrategia avanzada: Salida asimétrica para dejar correr ganancias + 
Optimización multi-objetivo (Sharpe Ratio y Rendimiento Total).

Versión actual (v3.5):
- Features: 13 características COMPLETAS (incluyendo ATR, BBW, ROC)
- Optimización: Multi-objetivo con Optuna (Frontera de Pareto)
- Objetivos: Maximizar Sharpe Ratio (60%) + Maximizar Rendimiento (40%)
- Gestión de riesgo: Dinámica basada en ATR
- TSL: 20%
- NUEVO: Lógica de salida asimétrica (Señal 0 + Precio < SMA_20)

Filosofía: El modelo usa TODA la información disponible y los hiperparámetros
se optimizan para balancear riesgo-retorno. Las salidas son más estrictas que
las entradas para dejar correr las ganancias.
"""

from datetime import datetime

# ============================================================================
# CONFIGURACIÓN DE DATOS
# ============================================================================

# Activo financiero a analizar
TICKER = 'ETH-USD'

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
# Versión 3.5 (SALIDA ASIMÉTRICA): 13 características COMPLETAS
# El modelo tiene acceso a TODA la información disponible para maximizar rendimiento
FEATURES = [
    'SMA_20',           # Media móvil simple 20 períodos (USADO TAMBIÉN en salida asimétrica)
    'SMA_50',           # Media móvil simple 50 períodos
    'Return',           # Retorno diario
    'Volatility',       # Volatilidad móvil 20 períodos
    'RSI',              # Relative Strength Index
    'ADX_14',           # Average Directional Index
    'MACDh_12_26_9',    # MACD Histograma
    'BBP_20_2.0_2.0',   # Bollinger Bands %B (posición relativa)
    'STOCHk_14_3_3',    # Stochastic Oscillator %K
    'ATR_14',           # Average True Range (volatilidad + gestión de riesgo + predicción)
    'Dist_SMA200',      # Distancia % al SMA 200 (tendencia largo plazo)
    'BBW_20_2.0',       # Bollinger Band Width (medida de volatilidad)
    'ROC_10'            # Rate of Change (momentum de corto plazo)
]

# NOTA IMPORTANTE:
# - ATR_14 se USA para: (1) Predicción del modelo, (2) Gestión de riesgo dinámica
# - SMA_20 se USA para: (1) Predicción del modelo, (2) Filtro de salida asimétrica v3.5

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












