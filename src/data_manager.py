"""
BZ Alpha - Gestor de Datos
Módulo para descarga y gestión de datos financieros.
"""

import pandas as pd
import yfinance as yf
from typing import Optional


def descargar_datos(ticker: str, fecha_inicio: str, fecha_fin: str) -> Optional[pd.DataFrame]:
    """
    Descarga datos históricos de un activo financiero.
    
    CORRECCIÓN CRÍTICA #1: Esta función NO usa requests_cache.
    Llama directamente a yf.download para evitar problemas de caché.
    
    Args:
        ticker: Símbolo del activo (ej: 'BTC-USD')
        fecha_inicio: Fecha de inicio en formato 'YYYY-MM-DD'
        fecha_fin: Fecha de fin en formato 'YYYY-MM-DD'
    
    Returns:
        DataFrame con datos OHLCV o None si hay error
    """
    try:
        print(f"[DATA] Descargando datos de {ticker} desde {fecha_inicio} hasta {fecha_fin}")
        
        # Descarga directa sin cache
        datos = yf.download(ticker, start=fecha_inicio, end=fecha_fin, progress=False)
        
        if datos.empty:
            print(f"[ERROR] No se obtuvieron datos para {ticker}")
            return None
        
        # BARRERA DE PROTECCIÓN: Verificar y aplanar MultiIndex si existe
        if isinstance(datos.columns, pd.MultiIndex):
            print("[PROTECTION] Detectado MultiIndex en columnas, aplanando...")
            # Tomar solo el primer nivel del MultiIndex
            datos.columns = datos.columns.get_level_values(0)
        
        # Verificar que tenemos las columnas necesarias
        columnas_requeridas = ['Open', 'High', 'Low', 'Close', 'Volume']
        columnas_faltantes = [col for col in columnas_requeridas if col not in datos.columns]
        
        if columnas_faltantes:
            print(f"[ERROR] Columnas faltantes: {columnas_faltantes}")
            return None
        
        # Limpiar datos: eliminar filas con valores nulos
        datos_limpios = datos.dropna()
        
        print(f"[SUCCESS] Datos descargados: {len(datos_limpios)} registros")
        print(f"[INFO] Período: {datos_limpios.index[0].date()} a {datos_limpios.index[-1].date()}")
        print(f"[INFO] Columnas: {list(datos_limpios.columns)}")
        
        return datos_limpios
        
    except Exception as e:
        print(f"[ERROR] Error descargando datos: {str(e)}")
        return None