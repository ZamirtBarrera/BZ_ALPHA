"""
BZ Alpha - Configuración para SMCI
Configuración del activo SMCI (Super Micro Computer).
"""

from datetime import datetime

# ============================================================================
# CONFIGURACIÓN DE DATOS
# ============================================================================

# Activo financiero a analizar
TICKER = 'SMCI'

# Rango de fechas para análisis histórico
FECHA_INICIO = '2020-01-01'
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

# PERFIL E: Momentum Sniper (High Conviction)
# Objetivo: Filtrar ruido y solo entrar en tendencias fuertes.
# Aumentamos min_child_weight y gamma para reducir falsos positivos.
MODEL_PARAMS = {
    'n_estimators': 2000,       # Suficientes árboles para aprender
    'max_depth': 8,             # Profundidad media-alta para capturar patrones de volatilidad
    'learning_rate': 0.01,      # Aprendizaje controlado
    'subsample': 0.7,           # Reducimos un poco para evitar overfitting
    'colsample_bytree': 0.7,    # No usar todas las features siempre (fuerza robustez)
    'min_child_weight': 10,     # <--- CAMBIO CLAVE: Exige mucha confirmación (antes era 3 o 5)
    'gamma': 0.3,               # <--- CAMBIO CLAVE: Penalización por complejidad (filtra ruido)
    'reg_alpha': 1.0,           # Limpieza L1
    'reg_lambda': 2.0,          # Limpieza L2
    'random_state': 42,
    'scale_pos_weight': 1
}

