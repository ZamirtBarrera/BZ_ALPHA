"""
BZ Alpha - Data Manager para Live Trading
Módulo responsable de conectar con Alpaca y obtener datos históricos.
"""

from typing import Optional
import pandas as pd
from datetime import datetime

from src.core.broker_connection import AlpacaConnection
from src.core.logger_config import get_logger

logger = get_logger()


def obtener_datos_alpaca(alpaca: AlpacaConnection, ticker: str, dias: int = 365) -> Optional[pd.DataFrame]:
    """
    Obtiene datos históricos de Alpaca y los convierte a DataFrame.
    
    IMPORTANTE: Se solicitan 365 días por defecto para garantizar que indicadores
    técnicos largos (como SMA_200) se calculen correctamente sin valores NaN.
    
    Args:
        alpaca: Instancia de AlpacaConnection
        ticker: Símbolo del activo (ej: 'BTC-USD')
        dias: Número de días de historia a obtener (default: 365 para indicadores largos)
    
    Returns:
        DataFrame con datos OHLCV o None si hay error
    """
    try:
        logger.info(f"[DATA] Obteniendo últimos {dias} días de datos de Alpaca para {ticker}...")
        logger.info(f"[DATA] Esto garantiza que indicadores largos (SMA_200, etc.) se calculen correctamente")
        
        # Intentar obtener datos
        barras = alpaca.obtener_barras_historicas(ticker, dias=dias)
        
        # FIX: Si falla la descarga de un par Crypto (ej. BNB/USD), intentar automáticamente con USDT (ej. BNB/USDT)
        if (barras is None or barras.empty) and ('/' in ticker or '-' in ticker):
            # Es un par crypto, intentar con USDT como fallback
            ticker_original = ticker
            ticker_fallback = None
            
            # Detectar formato y crear fallback USDT
            if '/' in ticker:
                # Formato: BNB/USD -> BNB/USDT
                base = ticker.split('/')[0]
                ticker_fallback = f"{base}/USDT"
            elif '-' in ticker:
                # Formato: BNB-USD -> BNB-USDT
                base = ticker.split('-')[0]
                ticker_fallback = f"{base}-USDT"
            
            if ticker_fallback:
                logger.warning(f"[DATA] ⚠️ No se obtuvieron datos para {ticker_original}")
                logger.info(f"[DATA] Intentando fallback con {ticker_fallback}...")
                
                barras = alpaca.obtener_barras_historicas(ticker_fallback, dias=dias)
                
                if barras is not None and not barras.empty:
                    logger.info(f"[DATA] ✅ Datos obtenidos exitosamente con fallback {ticker_fallback}")
                    ticker = ticker_fallback  # Actualizar ticker para el resto del procesamiento
                else:
                    logger.error(f"[DATA] ❌ No se obtuvieron datos de Alpaca para {ticker_original} ni para {ticker_fallback}")
                    return None
            else:
                logger.error(f"[DATA] ❌ No se obtuvieron datos de Alpaca para {ticker}")
                return None
        elif barras is None or barras.empty:
            # No es crypto o ya intentamos fallback, lanzar error
            logger.error(f"[DATA] ❌ No se obtuvieron datos de Alpaca para {ticker}")
            return None
        
        # Convertir a DataFrame si es necesario
        if isinstance(barras, list):
            df = pd.DataFrame(barras)
        else:
            df = barras.copy()
        
        # ========================================================================
        # DEBUG: Imprimir información del DataFrame antes de procesar
        # ========================================================================
        logger.debug(f"[DATA] DEBUG: Tipo de objeto recibido: {type(barras)}")
        logger.debug(f"[DATA] DEBUG: Shape del DataFrame: {df.shape}")
        logger.debug(f"[DATA] DEBUG: Columnas del DataFrame: {list(df.columns)}")
        logger.debug(f"[DATA] DEBUG: Tipo de índice: {type(df.index)}")
        logger.debug(f"[DATA] DEBUG: Nombres del índice: {df.index.names if hasattr(df.index, 'names') else 'N/A'}")
        logger.debug(f"[DATA] DEBUG: Primeras filas del DataFrame:")
        logger.debug(f"[DATA] {df.head()}")
        
        # ========================================================================
        # PASO 1: Manejar MultiIndex si existe (alpaca-py puede retornar MultiIndex con symbol, timestamp)
        # ========================================================================
        if isinstance(df.index, pd.MultiIndex):
            logger.debug("[DATA] DEBUG: Detectado MultiIndex, extrayendo timestamp...")
            logger.debug(f"[DATA] DEBUG: Niveles del MultiIndex: {df.index.names}")
            
            # Buscar el nivel que contiene el timestamp
            timestamp_level = None
            for i, name in enumerate(df.index.names):
                if name is None or name.lower() in ['timestamp', 'time', 'date', 'datetime']:
                    timestamp_level = i
                    break
            
            if timestamp_level is not None:
                df.index = df.index.get_level_values(timestamp_level)
                logger.debug(f"[DATA] DEBUG: Extraído nivel {timestamp_level} como índice")
            else:
                logger.warning("[DATA] ⚠️ No se identificó nivel de timestamp en MultiIndex, usando último nivel")
                df.index = df.index.get_level_values(-1)
        
        # ========================================================================
        # PASO 2: Asegurar que el índice sea datetime
        # ========================================================================
        if not isinstance(df.index, pd.DatetimeIndex):
            logger.debug("[DATA] DEBUG: El índice no es DatetimeIndex, intentando convertir...")
            
            try:
                df.index = pd.to_datetime(df.index)
                logger.debug("[DATA] DEBUG: Índice convertido a DatetimeIndex directamente")
            except Exception as e:
                logger.debug(f"[DATA] DEBUG: No se pudo convertir índice directamente: {str(e)}")
                
                # Buscar columna de timestamp en las columnas
                posibles_nombres_timestamp = ['timestamp', 'time', 'date', 'datetime', 't']
                columna_timestamp = None
                
                for col in df.columns:
                    if col.lower() in posibles_nombres_timestamp:
                        columna_timestamp = col
                        break
                
                if columna_timestamp:
                    logger.debug(f"[DATA] DEBUG: Encontrada columna de timestamp: {columna_timestamp}")
                    df[columna_timestamp] = pd.to_datetime(df[columna_timestamp])
                    df.set_index(columna_timestamp, inplace=True)
                    logger.debug("[DATA] DEBUG: Columna de timestamp establecida como índice")
                else:
                    logger.error("[DATA] ❌ No se pudo establecer índice de fecha")
                    logger.error(f"[DATA] Índice actual: {df.index}")
                    logger.error(f"[DATA] Columnas disponibles: {list(df.columns)}")
                    return None
        
        # ========================================================================
        # PASO 3: Verificar y mapear columnas OHLCV
        # ========================================================================
        logger.debug(f"[DATA] DEBUG: Columnas después de procesar índice: {list(df.columns)}")
        
        # Verificar columnas requeridas (case-insensitive)
        columnas_requeridas = ['open', 'high', 'low', 'close', 'volume']
        columnas_disponibles = [col.lower() for col in df.columns]
        
        # Mapear columnas a formato estándar
        mapeo_columnas = {}
        for req_col in columnas_requeridas:
            encontrada = False
            for avail_col in df.columns:
                if avail_col.lower() == req_col:
                    mapeo_columnas[avail_col] = req_col.capitalize()
                    encontrada = True
                    break
            if not encontrada:
                logger.warning(f"[DATA] ⚠️ Columna requerida '{req_col}' no encontrada")
        
        logger.debug(f"[DATA] DEBUG: Mapeo de columnas: {mapeo_columnas}")
        
        if len(mapeo_columnas) < len(columnas_requeridas):
            logger.error(f"[DATA] ❌ Columnas faltantes. Requeridas: {columnas_requeridas}")
            logger.error(f"[DATA] Disponibles: {list(df.columns)}")
            logger.error(f"[DATA] Mapeo encontrado: {mapeo_columnas}")
            return None
        
        # Renombrar columnas
        df.rename(columns=mapeo_columnas, inplace=True)
        
        # Asegurar que tenemos Open, High, Low, Close, Volume
        columnas_finales = ['Open', 'High', 'Low', 'Close', 'Volume']
        columnas_faltantes = [col for col in columnas_finales if col not in df.columns]
        
        if columnas_faltantes:
            logger.error(f"[DATA] ❌ Columnas faltantes después del mapeo: {columnas_faltantes}")
            logger.error(f"[DATA] Columnas disponibles: {list(df.columns)}")
            return None
        
        df = df[columnas_finales].copy()
        
        # ========================================================================
        # PASO 4: Validación final
        # ========================================================================
        if df.empty:
            logger.error("[DATA] ❌ DataFrame vacío después del procesamiento")
            return None
        
        if not isinstance(df.index, pd.DatetimeIndex):
            logger.error("[DATA] ❌ El índice no es DatetimeIndex después del procesamiento")
            return None
        
        # Ordenar por fecha (ascendente)
        df.sort_index(inplace=True)
        
        logger.info(f"[DATA] ✅ Datos obtenidos y procesados: {len(df)} registros")
        logger.info(f"[DATA] Período: {df.index[0].date()} a {df.index[-1].date()}")
        logger.debug(f"[DATA] DEBUG: Columnas finales: {list(df.columns)}")
        logger.debug(f"[DATA] DEBUG: Tipo de índice final: {type(df.index)}")
        
        return df
        
    except Exception as e:
        logger.error(f"[DATA] ❌ Error obteniendo datos de Alpaca: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return None



