"""
BZ Alpha - Configuración Central del Proyecto
Configuración centralizada para la estrategia "Volatility Edition"
"""

# --- BZ ALPHA: VOLATILITY EDITION ---

# Las 5 Acciones "Locas" (High Beta)
STOCKS_CRAZY_5 = ['MSTR', 'MARA', 'COIN', 'TSLA', 'NVDA']

# El Ejército Cripto (Top Volatilidad & Tendencia)
CRYPTO_ARMY_15 = [
    'BTC-USD', 'ETH-USD', 'XRP-USD', 'DOGE-USD', 'LINK-USD', 
    'FTM-USD', 'SOL-USD', 'BNB-USD', 'RNDR-USD', 'AVAX-USD', 
    'TRX-USD', 'LTC-USD', 'INJ-USD', 'MATIC-USD', 'NEAR-USD'
]

# ==============================================================================
# CONFIGURACIÓN DE GESTIÓN DE PORTAFOLIO (QUALITY-WEIGHTED)
# ==============================================================================

# Definición de Tiers (Basado en Profit Factor y Rendimiento Histórico)
TIER_1_ASSETS = [
    'SOL-USD', 'FTM-USD', 'RNDR-USD', 'MATIC-USD', 'BNB-USD'
]

TIER_2_ASSETS = [
    'TSLA', 'INJ-USD', 'DOGE-USD', 'BTC-USD', 'NVDA'
]

TIER_3_ASSETS = [
    'MARA', 'MSTR', 'LTC-USD', 'NEAR-USD', 'AVAX-USD'
]

# Consolidado de todos los activos activos (sin duplicados)
# Prioriza la lista de Tiers sobre las listas antiguas
ACTIVE_TICKERS = list(dict.fromkeys(TIER_1_ASSETS + TIER_2_ASSETS + TIER_3_ASSETS))

# Asignación de Capital por Tier (Porcentaje del Total Equity)
# Ejemplo: Tier 1 se lleva el 60% del capital total disponible.
TIER_ALLOCATION = {
    'TIER_1': 0.60,
    'TIER_2': 0.30,
    'TIER_3': 0.10
}

# ==============================================================================
# OPTIMIZACIÓN ADAPTATIVA (Optuna trials por activo)
# ==============================================================================
# Número de trials de Optuna por ticker. Activos no listados usan DEFAULT.
# Correcciones finales post-testing.
ASSET_OPTIMIZATION_CONFIG = {
    # --- TIER 1 (Elite) ---
    'FTM-USD': 50,    # Óptimo
    'RNDR-USD': 100,  # CONFIRMADO: 100 trials generó +149% ROI (vs +90% antes)
    'SOL-USD': 50,
    'BNB-USD': 50,
    'MATIC-USD': 50,

    # --- TIER 2 (Strong) ---
    'DOGE-USD': 100,  # CONFIRMADO: 100 trials mejoró el Profit Factor
    'BTC-USD': 100,   # Seguridad
    'TSLA': 100,
    'NVDA': 50,
    'INJ-USD': 50,

    # --- TIER 3 (Speculative) ---
    'MARA': 50,       # CORRECCIÓN: Revertimos de 25 a 50. (25 bajó el rendimiento, 50 es su punto dulce).
    'AVAX-USD': 50,
    'NEAR-USD': 50,
    'LTC-USD': 50,
    'MSTR': 50,

    # --- DEFAULT ---
    'DEFAULT': 50
}