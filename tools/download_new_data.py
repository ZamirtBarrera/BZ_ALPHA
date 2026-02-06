"""
BZ Alpha - Descargador de Datos para Nuevos Activos
Script para descargar datos históricos de las nuevas criptos agregadas a la estrategia.
"""

import os
import sys
import time
from pathlib import Path
from datetime import datetime
import pandas as pd
import yfinance as yf

# Agregar el directorio raíz al path para imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.logger_config import setup_logging

# Configurar logging
logger = setup_logging()

# --- BZ ALPHA: VOLATILITY EDITION ---
# Nuevos activos cripto que necesitan datos históricos
NEW_TICKERS = [
    'FTM-USD',  # Fantom
    'RNDR-USD', # Render
    'INJ-USD'   # Injective
]

# Configuración de descarga
FECHA_INICIO = '2020-01-01'
FECHA_FIN = datetime.now().strftime('%Y-%m-%d')
DATA_DIR = 'data'


def descargar_ticker(ticker: str, max_retries: int = 3) -> bool:
    """
    Descarga datos históricos para un ticker específico con retry automático.
    
    Args:
        ticker: Símbolo del activo (ej: 'SOL-USD')
        max_retries: Número máximo de intentos
    
    Returns:
        True si la descarga fue exitosa, False en caso contrario
    """
    logger.info(f"[DOWNLOAD] 📡 Descargando datos para {ticker}...")
    logger.info(f"[DOWNLOAD] Rango: {FECHA_INICIO} a {FECHA_FIN}")
    
    for intento in range(1, max_retries + 1):
        try:
            # Esperar antes de intentar (backoff exponencial)
            if intento > 1:
                wait_time = 10 * (2 ** (intento - 2))  # 10s, 20s, 40s...
                logger.info(f"[DOWNLOAD] ⏳ Intento {intento}/{max_retries}. Esperando {wait_time} segundos...")
                time.sleep(wait_time)
            
            # Descargar datos desde yfinance
            datos = yf.download(
                ticker, 
                start=FECHA_INICIO, 
                end=FECHA_FIN, 
                progress=False
            )
            
            if datos.empty:
                logger.error(f"[DOWNLOAD] ❌ No se obtuvieron datos para {ticker}")
                return False
            
            # Procesar MultiIndex si existe (yfinance a veces devuelve MultiIndex)
            if isinstance(datos.columns, pd.MultiIndex):
                logger.info(f"[DOWNLOAD] Detectado MultiIndex, aplanando columnas...")
                datos.columns = datos.columns.get_level_values(0)
            
            # Verificar columnas requeridas
            columnas_requeridas = ['Open', 'High', 'Low', 'Close', 'Volume']
            columnas_faltantes = [col for col in columnas_requeridas if col not in datos.columns]
            
            if columnas_faltantes:
                logger.error(f"[DOWNLOAD] ❌ Columnas faltantes para {ticker}: {columnas_faltantes}")
                return False
            
            # Limpiar datos: eliminar filas con valores nulos
            datos_limpios = datos.dropna()
            
            if datos_limpios.empty:
                logger.error(f"[DOWNLOAD] ❌ Datos vacíos después de limpiar nulos para {ticker}")
                return False
            
            # Guardar en CSV
            ruta_csv = os.path.join(DATA_DIR, f'{ticker}_data.csv')
            datos_limpios.to_csv(ruta_csv)
            
            logger.info(f"[DOWNLOAD] ✅ {ticker} descargado exitosamente")
            logger.info(f"[DOWNLOAD]    Registros: {len(datos_limpios)}")
            logger.info(f"[DOWNLOAD]    Período: {datos_limpios.index[0].date()} a {datos_limpios.index[-1].date()}")
            logger.info(f"[DOWNLOAD]    Guardado en: {ruta_csv}")
            
            return True
            
        except Exception as e:
            error_msg = str(e)
            logger.warning(f"[DOWNLOAD] ⚠️ Intento {intento}/{max_retries} fallido para {ticker}: {error_msg}")
            
            # Si es rate limit y no es el último intento, continuar
            if "Rate limited" in error_msg or "Too Many Requests" in error_msg:
                if intento < max_retries:
                    continue
                else:
                    logger.error(f"[DOWNLOAD] ❌ Rate limit persistente después de {max_retries} intentos para {ticker}")
                    return False
            else:
                # Otro tipo de error
                logger.error(f"[DOWNLOAD] ❌ Error descargando {ticker}: {error_msg}")
                logger.debug(f"[DOWNLOAD] Traceback:", exc_info=True)
                return False
    
    return False


def main():
    """Función principal del descargador."""
    logger.info("=" * 80)
    logger.info("BZ ALPHA - DESCARGADOR DE DATOS PARA NUEVOS ACTIVOS")
    logger.info("=" * 80)
    logger.info(f"Fecha inicio: {FECHA_INICIO}")
    logger.info(f"Fecha fin: {FECHA_FIN}")
    logger.info(f"Total de activos: {len(NEW_TICKERS)}")
    logger.info("=" * 80)
    
    # Crear directorio data/ si no existe
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        logger.info(f"[SETUP] Directorio creado: {DATA_DIR}/")
    
    # Estadísticas
    exitosos = []
    fallidos = []
    
    # Descargar cada ticker
    for i, ticker in enumerate(NEW_TICKERS, 1):
        logger.info(f"\n[{i}/{len(NEW_TICKERS)}] Procesando: {ticker}")
        logger.info("-" * 80)
        
        if descargar_ticker(ticker):
            exitosos.append(ticker)
        else:
            fallidos.append(ticker)
        
        # Delay de 15 segundos entre descargas para evitar rate limiting
        if i < len(NEW_TICKERS):
            logger.info("[DOWNLOAD] ⏳ Esperando 15 segundos antes de la siguiente descarga...")
            time.sleep(15)
        
        logger.info("-" * 80)
    
    # Resumen final
    logger.info("\n" + "=" * 80)
    logger.info("📊 RESUMEN DE DESCARGA")
    logger.info("=" * 80)
    logger.info(f"✅ Exitosos: {len(exitosos)}/{len(NEW_TICKERS)}")
    logger.info(f"❌ Fallidos: {len(fallidos)}/{len(NEW_TICKERS)}")
    
    if exitosos:
        logger.info(f"\n✅ Activos descargados exitosamente:")
        for ticker in exitosos:
            logger.info(f"   • {ticker}")
    
    if fallidos:
        logger.warning(f"\n❌ Activos con errores:")
        for ticker in fallidos:
            logger.warning(f"   • {ticker}")
    
    logger.info("=" * 80)
    
    # Código de salida: 0 si todos exitosos, 1 si hubo fallos
    return 0 if len(fallidos) == 0 else 1


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.warning("\n⚠️ Proceso interrumpido por el usuario (Ctrl+C)")
        sys.exit(130)
    except Exception as e:
        logger.critical(f"\n❌ Error crítico: {str(e)}", exc_info=True)
        sys.exit(1)
