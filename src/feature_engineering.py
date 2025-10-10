"""
BZ Alpha - Ingeniería de Características v1.1
Módulo para crear características técnicas usando pandas-ta.

CONFIGURACIÓN OPTIMIZADA
========================
Este módulo genera exactamente 9 características técnicas validadas:
1. SMA_20: Media móvil simple 20 períodos
2. SMA_50: Media móvil simple 50 períodos  
3. Return: Retorno diario
4. Volatility: Volatilidad móvil 20 períodos
5. RSI: Relative Strength Index
6. ADX_14: Average Directional Index
7. MACDh_12_26_9: MACD Histograma
8. BBP_20_2.0_2.0: Bollinger Bands %B
9. STOCHk_14_3_3: Stochastic Oscillator %K

Estas 9 features han sido validadas para maximizar el rendimiento
sin sobreajustar el modelo (+133.86% validado).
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
        # MACD (Moving Average Convergence Divergence) usando pandas-ta
        # ====================================================================
        macd_data = ta.macd(df['Close'], fast=12, slow=26, signal=9)
        if isinstance(macd_data, pd.DataFrame):
            # Nos interesa el histograma MACD (MACDh)
            df['MACDh_12_26_9'] = macd_data['MACDh_12_26_9']
        
        # ====================================================================
        # BANDAS DE BOLLINGER usando pandas-ta
        # ====================================================================
        bbands_data = ta.bbands(df['Close'], length=20, std=2)
        if isinstance(bbands_data, pd.DataFrame):
            # Nos interesa %B (BBP), que muestra la posición relativa del precio
            df['BBP_20_2.0_2.0'] = bbands_data['BBP_20_2.0_2.0']
        
        # ====================================================================
        # OSCILADOR ESTOCÁSTICO usando pandas-ta
        # ====================================================================
        stoch_data = ta.stoch(df['High'], df['Low'], df['Close'], k=14, d=3)
        if isinstance(stoch_data, pd.DataFrame):
            # Nos interesa la línea %K (STOCHk)
            df['STOCHk_14_3_3'] = stoch_data['STOCHk_14_3_3']
        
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