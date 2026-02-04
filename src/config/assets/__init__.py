"""
BZ Alpha - Configuraciones de Activos
Configuraciones específicas para cada activo soportado.
"""

# Importar configuración central
from src.config.settings import STOCKS_CRAZY_5, CRYPTO_ARMY_15

# --- BZ ALPHA: VOLATILITY EDITION ---
# Convertir tickers al formato de nombres de archivo (minúsculas, guiones a guiones bajos)
def ticker_to_filename(ticker: str) -> str:
    """Convierte un ticker (ej: 'BTC-USD', 'MSTR') al formato de nombre de archivo (ej: 'btc_usd', 'mstr')."""
    return ticker.lower().replace('-', '_')

# Lista de todos los activos disponibles en la flota (Volatility Edition)
AVAILABLE_ASSETS = [
    ticker_to_filename(ticker) for ticker in CRYPTO_ARMY_15 + STOCKS_CRAZY_5
]

__all__ = AVAILABLE_ASSETS
