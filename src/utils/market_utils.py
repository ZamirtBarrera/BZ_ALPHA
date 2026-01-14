"""
BZ Alpha - Utilidades de Mercado
Módulo para verificar si el mercado está abierto para trading.

Maneja correctamente:
- Criptomonedas: Siempre abierto (24/7)
- Acciones: Horario NYSE (9:30 AM - 4:00 PM ET, lunes a viernes, excluyendo feriados)
"""

from datetime import datetime, time as dt_time
from typing import Optional
import pytz

from src.core.logger_config import get_logger

logger = get_logger()

# Zona horaria de Nueva York (NYSE)
TZ_NEW_YORK = pytz.timezone('America/New_York')

# Horario de apertura y cierre del mercado (NYSE)
MARKET_OPEN_TIME = dt_time(9, 30)  # 9:30 AM ET
MARKET_CLOSE_TIME = dt_time(16, 0)  # 4:00 PM ET


def _es_crypto(ticker: str) -> bool:
    """
    Detecta si un símbolo es de criptomoneda.
    
    Criterios:
    - Si el símbolo termina en "-USD" (ej: BTC-USD, XRP-USD)
    - Si el símbolo contiene "USD" (ej: BTC/USD, ETH/USD)
    
    Args:
        ticker: Símbolo del activo (ej: 'BTC-USD', 'ETH/USD', 'AAPL')
    
    Returns:
        True si es crypto, False si es stock
    """
    ticker_upper = ticker.upper()
    # Detectar si termina en "-USD" o contiene "USD"
    return ticker_upper.endswith('-USD') or 'USD' in ticker_upper


def _es_fin_de_semana(fecha_ny: datetime) -> bool:
    """
    Verifica si una fecha es fin de semana (sábado o domingo).
    
    Args:
        fecha_ny: Fecha en zona horaria de Nueva York
    
    Returns:
        True si es fin de semana, False en caso contrario
    """
    dia_semana = fecha_ny.weekday()  # 0=Lunes, 6=Domingo
    return dia_semana >= 5  # Sábado (5) o Domingo (6)


def _es_dia_feriado(fecha_ny: datetime) -> bool:
    """
    Verifica si una fecha es un día feriado del mercado de valores de EE.UU.
    
    Lista básica de feriados del NYSE:
    - Año Nuevo (1 de enero)
    - Día de Martin Luther King Jr. (tercer lunes de enero)
    - Día del Presidente (tercer lunes de febrero)
    - Viernes Santo (variable, pero generalmente en marzo/abril)
    - Día Conmemorativo (último lunes de mayo)
    - Día de la Independencia (4 de julio)
    - Día del Trabajo (primer lunes de septiembre)
    - Día de Acción de Gracias (cuarto jueves de noviembre)
    - Navidad (25 de diciembre)
    
    Args:
        fecha_ny: Fecha en zona horaria de Nueva York
    
    Returns:
        True si es feriado, False en caso contrario
    """
    año = fecha_ny.year
    mes = fecha_ny.month
    dia = fecha_ny.day
    dia_semana = fecha_ny.weekday()
    
    # Año Nuevo (1 de enero)
    if mes == 1 and dia == 1:
        return True
    
    # Día de Martin Luther King Jr. (tercer lunes de enero)
    if mes == 1 and dia_semana == 0:  # Lunes
        # Contar cuántos lunes han pasado en enero
        lunes_count = (dia - 1) // 7 + 1
        if lunes_count == 3:
            return True
    
    # Día del Presidente (tercer lunes de febrero)
    if mes == 2 and dia_semana == 0:  # Lunes
        lunes_count = (dia - 1) // 7 + 1
        if lunes_count == 3:
            return True
    
    # Día Conmemorativo (último lunes de mayo)
    if mes == 5 and dia_semana == 0:  # Lunes
        # Verificar si es el último lunes de mayo
        dias_restantes_mayo = 31 - dia
        if dias_restantes_mayo < 7:  # Si quedan menos de 7 días, es el último lunes
            return True
    
    # Día de la Independencia (4 de julio)
    if mes == 7 and dia == 4:
        return True
    
    # Día del Trabajo (primer lunes de septiembre)
    if mes == 9 and dia_semana == 0 and dia <= 7:
        return True
    
    # Día de Acción de Gracias (cuarto jueves de noviembre)
    if mes == 11 and dia_semana == 3:  # Jueves
        jueves_count = (dia - 1) // 7 + 1
        if jueves_count == 4:
            return True
    
    # Navidad (25 de diciembre)
    if mes == 12 and dia == 25:
        return True
    
    # Viernes Santo: Este es más complejo, pero generalmente cae en marzo o abril
    # Por simplicidad, no lo incluimos en esta versión básica
    # Se puede mejorar usando una librería como pandas_market_calendars
    
    return False


def is_market_open(ticker: str, fecha_utc: Optional[datetime] = None) -> bool:
    """
    Verifica si el mercado está abierto para un ticker específico.
    
    REGLAS:
    - Criptomonedas (activos que terminan en "-USD" o contienen "USD"): 
      SIEMPRE devuelve True INMEDIATAMENTE (24/7)
    - Acciones: Verifica horario NYSE usando estrictamente zona horaria "America/New_York"
      (9:30 AM - 4:00 PM ET, lunes a viernes, excluyendo feriados)
    
    Args:
        ticker: Símbolo del activo (ej: 'BTC-USD', 'AAPL', 'ETH/USD')
        fecha_utc: Fecha/hora en UTC (opcional). Si no se proporciona, usa datetime.now() en zona NY
    
    Returns:
        True si el mercado está abierto, False en caso contrario
    """
    try:
        # DETECCIÓN DE CRYPTO: Si termina en "-USD" o contiene "USD", retornar True INMEDIATAMENTE
        if _es_crypto(ticker):
            logger.debug(f"[MARKET] {ticker} es crypto → Mercado SIEMPRE abierto (24/7)")
            return True
        
        # DETECCIÓN DE STOCKS: Usar estrictamente zona horaria "America/New_York"
        if fecha_utc is None:
            # Obtener fecha/hora actual en zona horaria de Nueva York
            fecha_ny = datetime.now(TZ_NEW_YORK)
        else:
            # Si se proporciona fecha_utc, convertirla a zona horaria NY
            if fecha_utc.tzinfo is None:
                # Si no tiene zona horaria, asumir que es UTC y convertir
                fecha_utc = pytz.UTC.localize(fecha_utc)
                fecha_ny = fecha_utc.astimezone(TZ_NEW_YORK)
            else:
                # Convertir directamente a zona horaria NY
                fecha_ny = fecha_utc.astimezone(TZ_NEW_YORK)
        
        logger.debug(f"[MARKET] Verificando mercado para {ticker}")
        logger.debug(f"[MARKET] Fecha NY: {fecha_ny.strftime('%Y-%m-%d %H:%M:%S %Z')}")
        
        # Verificar fin de semana
        if _es_fin_de_semana(fecha_ny):
            logger.debug(f"[MARKET] {ticker} → Mercado CERRADO (fin de semana)")
            return False
        
        # Verificar día feriado
        if _es_dia_feriado(fecha_ny):
            logger.debug(f"[MARKET] {ticker} → Mercado CERRADO (día feriado)")
            return False
        
        # Verificar horario de mercado (9:30 AM - 4:00 PM ET)
        hora_actual = fecha_ny.time()
        
        if hora_actual < MARKET_OPEN_TIME:
            logger.debug(f"[MARKET] {ticker} → Mercado CERRADO (antes de apertura: {hora_actual} < {MARKET_OPEN_TIME})")
            return False
        
        if hora_actual >= MARKET_CLOSE_TIME:
            logger.debug(f"[MARKET] {ticker} → Mercado CERRADO (después de cierre: {hora_actual} >= {MARKET_CLOSE_TIME})")
            return False
        
        # Si llegamos aquí, el mercado está abierto
        logger.debug(f"[MARKET] {ticker} → Mercado ABIERTO ({hora_actual} está entre {MARKET_OPEN_TIME} y {MARKET_CLOSE_TIME})")
        return True
        
    except Exception as e:
        logger.error(f"[MARKET] ❌ Error verificando estado del mercado para {ticker}: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        # En caso de error, asumir que el mercado está cerrado por seguridad
        return False


def obtener_info_mercado(ticker: str, fecha_utc: Optional[datetime] = None) -> dict:
    """
    Obtiene información detallada sobre el estado del mercado.
    
    Args:
        ticker: Símbolo del activo
        fecha_utc: Fecha/hora en UTC (opcional)
    
    Returns:
        Diccionario con información del mercado:
        {
            'is_open': bool,
            'ticker': str,
            'tipo': 'crypto' | 'stock',
            'fecha_utc': datetime,
            'fecha_ny': datetime,
            'razon': str  # Razón por la que está abierto/cerrado
        }
    """
    try:
        es_crypto_asset = _es_crypto(ticker)
        
        if fecha_utc is None:
            fecha_utc = datetime.now(pytz.UTC)
        else:
            if fecha_utc.tzinfo is None:
                fecha_utc = pytz.UTC.localize(fecha_utc)
            elif fecha_utc.tzinfo != pytz.UTC:
                fecha_utc = fecha_utc.astimezone(pytz.UTC)
        
        fecha_ny = fecha_utc.astimezone(TZ_NEW_YORK)
        
        info = {
            'ticker': ticker,
            'tipo': 'crypto' if es_crypto_asset else 'stock',
            'fecha_utc': fecha_utc,
            'fecha_ny': fecha_ny,
            'is_open': is_market_open(ticker, fecha_utc),
            'razon': ''
        }
        
        if es_crypto_asset:
            info['razon'] = 'Crypto - Mercado abierto 24/7'
        else:
            if _es_fin_de_semana(fecha_ny):
                info['razon'] = f'Fin de semana ({fecha_ny.strftime("%A")})'
            elif _es_dia_feriado(fecha_ny):
                info['razon'] = 'Día feriado del mercado'
            else:
                hora_actual = fecha_ny.time()
                if hora_actual < MARKET_OPEN_TIME:
                    info['razon'] = f'Antes de apertura (actual: {hora_actual}, apertura: {MARKET_OPEN_TIME})'
                elif hora_actual >= MARKET_CLOSE_TIME:
                    info['razon'] = f'Después de cierre (actual: {hora_actual}, cierre: {MARKET_CLOSE_TIME})'
                else:
                    info['razon'] = f'Horario de mercado (9:30 AM - 4:00 PM ET)'
        
        return info
        
    except Exception as e:
        logger.error(f"[MARKET] ❌ Error obteniendo info de mercado: {str(e)}")
        return {
            'ticker': ticker,
            'tipo': 'unknown',
            'is_open': False,
            'razon': f'Error: {str(e)}'
        }
