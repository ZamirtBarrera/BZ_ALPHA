"""
BZ Alpha - Configuración para GOOGL
Configuración del activo GOOGL.
"""

from datetime import datetime

# ============================================================================
# CONFIGURACIÓN DE DATOS
# ============================================================================

# Activo financiero a analizar
TICKER = 'GOOGL'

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

# PERFIL C: Ultra-Conservador (Sniper Mode)
# Diseñado para Stocks con mucho ruido lateral.
# Prioriza la precisión sobre la cantidad de operaciones.
MODEL_PARAMS = {
    'n_estimators': 1000,       # Muchos árboles para suavizar la decisión
    'max_depth': 6,             # Profundidad media (ni muy simple, ni muy compleja)
    'learning_rate': 0.005,     # Aprendizaje MUY lento para evitar falsos positivos
    'subsample': 0.5,           # Usa solo el 50% de datos por árbol (reduce varianza)
    'colsample_bytree': 0.5,    # Usa solo 50% de features por árbol
    'min_child_weight': 5,      # CRÍTICO: Exige mucha confirmación para crear una rama
    'gamma': 0.2,               # Mínima reducción de pérdida requerida
    'reg_alpha': 1.0,           # Regularización L1 (Lasso) fuerte para limpiar ruido
    'reg_lambda': 2.0,          # Regularización L2 (Ridge) fuerte
    'random_state': 42,
    'scale_pos_weight': 1       # Balance neutro
}

