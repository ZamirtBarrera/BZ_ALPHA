"""
BZ Alpha - Gestor de Datos v2.0 (SISTEMA ROBUSTO)
Módulo para descarga y gestión de datos financieros.

VERSIÓN 2.0: SISTEMA DE CACHÉ LOCAL CON FALLBACK
==================================================
Prioriza datos locales (CSV) para evitar timeouts de red.
Estrategia de resiliencia:
1. Intenta cargar desde CSV local
2. Verifica si los datos están actualizados
3. Solo descarga si es necesario o datos desactualizados
4. Guarda datos nuevos en CSV para próximas ejecuciones
5. Fallback a datos locales desactualizados si descarga falla
"""

import pandas as pd
import yfinance as yf
import os
from datetime import datetime
from typing import Optional
from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()


def descargar_datos(ticker: str, fecha_inicio: str, fecha_fin: str) -> Optional[pd.DataFrame]:
    """
    Descarga datos históricos de un activo financiero con sistema de caché local robusto.
    
    SISTEMA ROBUSTO v2.0:
    - Prioriza datos locales (CSV) para evitar timeouts
    - Solo descarga si es necesario (datos no existen o desactualizados)
    - Fallback a datos locales desactualizados si descarga falla
    - Guarda automáticamente datos nuevos en CSV
    
    Args:
        ticker: Símbolo del activo (ej: 'BTC-USD')
        fecha_inicio: Fecha de inicio en formato 'YYYY-MM-DD'
        fecha_fin: Fecha de fin en formato 'YYYY-MM-DD'
    
    Returns:
        DataFrame con datos OHLCV o None si hay error crítico
    """
    # ============================================================================
    # PASO 1: DEFINIR RUTA DEL ARCHIVO LOCAL (CACHÉ)
    # ============================================================================
    # Crear directorio data/ si no existe
    data_dir = 'data'
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
        logger.info(f"[DATA] Directorio creado: {data_dir}/")
    
    ruta_csv = os.path.join(data_dir, f'{ticker}_data.csv')
    datos_locales = None
    datos_actualizados = False
    
    logger.info(f"[DATA] Solicitando datos de {ticker} desde {fecha_inicio} hasta {fecha_fin}")
    logger.info(f"[CACHE] Ruta del caché local: {ruta_csv}")
    
    # ============================================================================
    # PASO 2: INTENTAR CARGAR DESDE ARCHIVO LOCAL (CSV)
    # ============================================================================
    if os.path.exists(ruta_csv):
        try:
            logger.info(f"[CACHE] 🔍 Archivo local encontrado. Cargando desde {ruta_csv}...")
            datos_locales = pd.read_csv(ruta_csv, index_col=0, parse_dates=True)
            
            if datos_locales.empty:
                logger.warning("[CACHE] ⚠️ Archivo local está vacío")
                datos_locales = None
            else:
                logger.info(f"[CACHE] ✅ Datos locales cargados: {len(datos_locales)} registros")
                logger.info(f"[CACHE] Período local: {datos_locales.index[0].date()} a {datos_locales.index[-1].date()}")
                
                # ================================================================
                # PASO 3: VERIFICAR SI LOS DATOS LOCALES ESTÁN ACTUALIZADOS
                # ================================================================
                ultima_fecha_local = datos_locales.index[-1]
                fecha_hoy = pd.Timestamp.now().normalize()
                
                # Consideramos "actualizados" si la última fecha es de hoy o ayer
                # (para evitar descargas innecesarias en fines de semana)
                dias_diferencia = (fecha_hoy - ultima_fecha_local).days
                
                logger.info(f"[CACHE] Última fecha local: {ultima_fecha_local.date()}")
                logger.info(f"[CACHE] Fecha actual: {fecha_hoy.date()}")
                logger.info(f"[CACHE] Diferencia: {dias_diferencia} días")
                
                if dias_diferencia <= 1:
                    # Datos locales están actualizados
                    logger.info("[CACHE] ✅ Datos locales están ACTUALIZADOS")
                    logger.info("[CACHE] 🚀 Usando datos locales. No se requiere descarga.")
                    datos_actualizados = True
                    return datos_locales
                else:
                    logger.info(f"[CACHE] ⚠️ Datos locales tienen {dias_diferencia} días de antigüedad")
                    logger.info("[CACHE] 📡 Se intentará actualizar desde internet...")
                    
        except Exception as e:
            logger.warning(f"[CACHE] ⚠️ Error cargando datos locales: {str(e)}")
            datos_locales = None
    else:
        logger.info("[CACHE] ℹ️ No existe archivo local. Se descargará desde internet.")
    
    # ============================================================================
    # PASO 4: DESCARGAR DATOS DESDE INTERNET (SI ES NECESARIO)
    # ============================================================================
    try:
        logger.info(f"[DOWNLOAD] 📡 Descargando datos de {ticker} desde yfinance...")
        logger.info(f"[DOWNLOAD] Rango solicitado: {fecha_inicio} a {fecha_fin}")
        
        # Descarga directa sin cache
        datos = yf.download(ticker, start=fecha_inicio, end=fecha_fin, progress=False)
        
        if datos.empty:
            logger.error(f"[DOWNLOAD] ❌ No se obtuvieron datos para {ticker}")
            
            # FALLBACK: Si tenemos datos locales (aunque desactualizados), usarlos
            if datos_locales is not None:
                logger.warning("[FALLBACK] ⚠️ La descarga falló. Usando datos locales desactualizados.")
                logger.warning(f"[FALLBACK] Datos locales disponibles hasta: {datos_locales.index[-1].date()}")
                return datos_locales
            else:
                logger.error("[ERROR] No hay datos locales de respaldo. Retornando None.")
                return None
        
        # ========================================================================
        # PASO 5: PROCESAR Y VALIDAR DATOS DESCARGADOS
        # ========================================================================
        # BARRERA DE PROTECCIÓN: Verificar y aplanar MultiIndex si existe
        if isinstance(datos.columns, pd.MultiIndex):
            logger.info("[PROTECTION] Detectado MultiIndex en columnas, aplanando...")
            # Tomar solo el primer nivel del MultiIndex
            datos.columns = datos.columns.get_level_values(0)
        
        # Verificar que tenemos las columnas necesarias
        columnas_requeridas = ['Open', 'High', 'Low', 'Close', 'Volume']
        columnas_faltantes = [col for col in columnas_requeridas if col not in datos.columns]
        
        if columnas_faltantes:
            logger.error(f"[DOWNLOAD] ❌ Columnas faltantes: {columnas_faltantes}")
            
            # FALLBACK: Si tenemos datos locales, usarlos
            if datos_locales is not None:
                logger.warning("[FALLBACK] ⚠️ Datos descargados incompletos. Usando datos locales.")
                return datos_locales
            else:
                return None
        
        # Limpiar datos: eliminar filas con valores nulos
        datos_limpios = datos.dropna()
        
        logger.info(f"[DOWNLOAD] ✅ Datos descargados exitosamente: {len(datos_limpios)} registros")
        logger.info(f"[DOWNLOAD] Período: {datos_limpios.index[0].date()} a {datos_limpios.index[-1].date()}")
        logger.info(f"[DOWNLOAD] Columnas: {list(datos_limpios.columns)}")
        
        # ========================================================================
        # PASO 6: GUARDAR DATOS NUEVOS EN CSV (PARA PRÓXIMAS EJECUCIONES)
        # ========================================================================
        try:
            datos_limpios.to_csv(ruta_csv)
            logger.info(f"[CACHE] 💾 Datos guardados en {ruta_csv} para próximas ejecuciones")
        except Exception as e:
            logger.warning(f"[CACHE] ⚠️ No se pudo guardar caché local: {str(e)}")
            # No es crítico, continuar con los datos descargados
        
        return datos_limpios
        
    except Exception as e:
        logger.error(f"[DOWNLOAD] ❌ Error descargando datos: {str(e)}")
        logger.error(f"[DOWNLOAD] Tipo de error: {type(e).__name__}")
        
        # ========================================================================
        # PASO 7: FALLBACK A DATOS LOCALES DESACTUALIZADOS
        # ========================================================================
        if datos_locales is not None:
            logger.warning("[FALLBACK] ⚠️ La descarga falló. Usando datos locales desactualizados.")
            logger.warning(f"[FALLBACK] Datos locales disponibles hasta: {datos_locales.index[-1].date()}")
            logger.warning("[FALLBACK] ⚠️ Los resultados pueden no reflejar el mercado más reciente")
            return datos_locales
        else:
            logger.error("[ERROR] ❌ No hay datos locales de respaldo disponibles")
            logger.error("[ERROR] No se pueden obtener datos ni de internet ni de caché local")
            return None