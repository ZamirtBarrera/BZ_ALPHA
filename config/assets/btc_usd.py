"""
BZ Alpha - Configuración Global v3.4 (OPTIMIZACIÓN MULTI-OBJETIVO)
Centraliza todas las constantes y parámetros del proyecto.

VERSIÓN 3.4: OPTIMIZACIÓN MULTI-OBJETIVO CON OPTUNA
=====================================================
Estrategia avanzada: Optimizar simultáneamente Sharpe Ratio y Rendimiento Total
para encontrar el equilibrio óptimo entre seguridad y rentabilidad.

Versión actual (v3.4):
- Features: 13 características completas (incluyendo ATR, BBW, ROC)
- Optimización: Multi-objetivo con Optuna (Frontera de Pareto)
- Objetivos: Maximizar Sharpe Ratio (60%) + Maximizar Rendimiento (40%)
- Gestión de riesgo: Dinámica basada en ATR
- TSL: 20%

Filosofía: El modelo usa toda la información disponible y los hiperparámetros
se optimizan para balancear riesgo-retorno según preferencias específicas.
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
# Versión 3.4 (OPTIMIZACIÓN MULTI-OBJETIVO): 13 características completas
# El modelo tiene acceso a TODA la información disponible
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

# NOTA: ATR_14 ahora se USA tanto para predicción como para gestión de riesgo dinámica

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