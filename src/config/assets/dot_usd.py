"""
BZ Alpha - Configuración para DOT
Configuración del activo DOT/USD (Polkadot - Volatilidad Media/Alta).
"""

from datetime import datetime

# ============================================================================
# CONFIGURACIÓN DE DATOS
# ============================================================================

# Activo financiero a analizar
TICKER = 'DOT-USD'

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

# ============================================================================
# CONFIGURACIÓN DE HIPERPARÁMETROS DEL MODELO (INYECCIÓN DE DEPENDENCIAS)
# ============================================================================

# Configuración Volatilidad Media/Alta
# Optimizado para cobertura (Hedge) en mercados bajistas
MODEL_PARAMS = {
    'n_estimators': 1000,
    'learning_rate': 0.02,
    'max_depth': 7,
    'subsample': 0.8,
    'colsample_bytree': 0.8,
    'min_child_weight': 5,
    'gamma': 0.1,
    'random_state': 42
}





