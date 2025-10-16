"""
BZ Alpha - Configuración Global v3.3 (HÍBRIDA)
Centraliza todas las constantes y parámetros del proyecto.

VERSIÓN 3.3: MODELO HÍBRIDO v2.1 + GESTIÓN DE RIESGO v3.0
===========================================================
Estrategia: Combinar el motor de señales exitoso de v2.1 con la gestión
de riesgo avanzada de v3.0.

Versión actual (v3.3):
- Features para el MODELO: 10 características originales v2.1 (sin ATR, BBW, ROC)
- Gestión de riesgo: Dinámica basada en ATR (se calcula pero no se usa para predicción)
- TSL: 20%
- Hiperparámetros: Fijos v2.1 (sin Optuna)

Filosofía: El modelo predice con las señales probadas, pero el riesgo se ajusta
dinámicamente según la volatilidad del mercado (ATR).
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
# Versión 3.3 (HÍBRIDA): 10 características técnicas originales v2.1
# NOTA: ATR_14 se CALCULA pero NO se usa para predicción (solo para gestión de riesgo)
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
    'Dist_SMA200'       # Distancia % al SMA 200 (tendencia largo plazo)
]

# CARACTERÍSTICAS CALCULADAS PERO NO USADAS EN EL MODELO:
# - ATR_14: Se calcula en feature_engineering.py para gestión de riesgo dinámica
# - BBW_20_2.0: Eliminada del modelo (v3.3)
# - ROC_10: Eliminada del modelo (v3.3)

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