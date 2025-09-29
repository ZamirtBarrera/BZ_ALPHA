"""
BZ Alpha - Ingeniería de Características
Módulo para crear características técnicas usando pandas-ta.
"""

import pandas as pd
import pandas_ta as ta
from typing import Optional
from src.config import TARGET


def crear_caracteristicas(datos: pd.DataFrame) -> Optional[pd.DataFrame]:
    """
    Crea características técnicas usando pandas-ta.
    
    Args:
        datos: DataFrame con datos OHLCV
    
    Returns:
        DataFrame con características técnicas añadidas
    """
    try:
        print("[FEATURES] Creando características técnicas...")
        
        # Crear una copia para no modificar los datos originales
        df = datos.copy()
        
        # ====================================================================
        # MEDIAS MÓVILES SIMPLES usando pandas-ta
        # ====================================================================
        df['SMA_20'] = ta.sma(df['Close'], length=20)
        df['SMA_50'] = ta.sma(df['Close'], length=50)
        
        # ====================================================================
        # RETORNOS
        # ====================================================================
        df['Return'] = df['Close'].pct_change()
        
        # ====================================================================
        # VOLATILIDAD (desviación estándar móvil de 20 períodos)
        # ====================================================================
        df['Volatility'] = df['Return'].rolling(window=20).std()
        
        # ====================================================================
        # RSI usando pandas-ta
        # ====================================================================
        df['RSI'] = ta.rsi(df['Close'], length=14)
        
        # ====================================================================
        # ADX usando pandas-ta
        # ====================================================================
        adx_data = ta.adx(df['High'], df['Low'], df['Close'], length=14)
        if isinstance(adx_data, pd.DataFrame):
            df['ADX_14'] = adx_data['ADX_14']
        else:
            df['ADX_14'] = adx_data
        
        # ====================================================================
        # VARIABLE TARGET
        # ====================================================================
        # Target: True si el precio de mañana es mayor que el de hoy
        df[TARGET] = (df['Close'].shift(-1) > df['Close']).astype(int)
        
        # ====================================================================
        # LIMPIEZA FINAL
        # ====================================================================
        # Eliminar filas con valores nulos (especialmente al inicio por los indicadores)
        df_limpio = df.dropna()
        
        print(f"[SUCCESS] Características creadas: {len(df_limpio)} registros")
        print(f"[INFO] Características disponibles: {list(df_limpio.columns)}")
        
        # Verificar que tenemos las características requeridas
        from src.config import FEATURES
        caracteristicas_faltantes = [feat for feat in FEATURES if feat not in df_limpio.columns]
        
        if caracteristicas_faltantes:
            print(f"[WARNING] Características faltantes: {caracteristicas_faltantes}")
        else:
            print(f"[SUCCESS] Todas las características requeridas están presentes")
        
        return df_limpio
        
    except Exception as e:
        print(f"[ERROR] Error creando características: {str(e)}")
        return None