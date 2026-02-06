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

# Lista Maestra para iteraciones
ACTIVE_TICKERS = CRYPTO_ARMY_15 + STOCKS_CRAZY_5
