"""
BZ Alpha - Ingeniería de Características v4.1 (FEATURE EXPLOSION)
Módulo para crear características técnicas usando pandas-ta.

VERSIÓN 4.1: EXPANSIÓN DE INDICADORES TÉCNICOS
===============================================
Este módulo genera aproximadamente 35 características técnicas para "Feature Explosion".
Luego se utilizará RFE (Recursive Feature Elimination) para seleccionar las mejores.

INDICADORES DE TENDENCIA (11):
-------------------------------
1. SMA_20: Media móvil simple 20 períodos
2. SMA_50: Media móvil simple 50 períodos
3. SMA_100: Media móvil simple 100 períodos
4. EMA_9: Media móvil exponencial 9 períodos
5. EMA_21: Media móvil exponencial 21 períodos
6. EMA_50: Media móvil exponencial 50 períodos
7. Dist_SMA200: Distancia % al SMA 200 (Contexto largo plazo)
8. ICH_Tenkan: Ichimoku Tenkan-sen
9. ICH_Kijun: Ichimoku Kijun-sen
10. ICH_SenkouA: Ichimoku Senkou Span A
11. ICH_SenkouB: Ichimoku Senkou Span B

INDICADORES DE MOMENTUM (8):
-----------------------------
12. RSI: Relative Strength Index (14 períodos)
13. ADX_14: Average Directional Index (14 períodos)
14. MACDh_12_26_9: MACD Histograma
15. STOCHk_14_3_3: Stochastic Oscillator %K
16. STOCHd_14_3_3: Stochastic Oscillator %D
17. ROC_10: Rate of Change (10 períodos)
18. WILLR_14: Williams %R (14 períodos)
19. CCI_14: Commodity Channel Index (14 períodos)

INDICADORES DE VOLATILIDAD (13):
---------------------------------
20. Return: Retorno diario (cambio porcentual)
21. Volatility: Volatilidad móvil 20 períodos (desviación estándar)
22. BBP_20_2.0_2.0: Bollinger Bands %B (posición relativa)
23. BBU_20_2.0: Bollinger Bands Upper (banda superior)
24. BBL_20_2.0: Bollinger Bands Lower (banda inferior)
25. BBW_20_2.0: Bollinger Band Width
26. ATR_14: Average True Range (14 períodos)
27. KC_U: Keltner Channels Upper
28. KC_M: Keltner Channels Middle
29. KC_L: Keltner Channels Lower
30. DC_U: Donchian Channels Upper
31. DC_M: Donchian Channels Middle
32. DC_L: Donchian Channels Lower

INDICADORES DE VOLUMEN (8):
----------------------------
33. OBV: On-Balance Volume
34. OBV_SMA_20: Media móvil simple de 20 períodos del OBV
35. MFI_14: Money Flow Index (14 períodos)
36. Vol_Trend: Indicador booleano de tendencia de volumen
37. CMF_20: Chaikin Money Flow (20 períodos)
38. EOM_14: Ease of Movement (14 períodos)
39. VI_P: Vortex Indicator Positive (+VI)
40. VI_N: Vortex Indicator Negative (-VI)

TOTAL: ~35 características técnicas

ARQUITECTURA v4.1: ORIENTADA A OBJETOS + FEATURE EXPLOSION
===========================================================
Refactorizado a arquitectura modular para soportar 30+ indicadores y RFE.
La estrategia es generar muchas características y luego usar RFE para seleccionar las mejores.
"""

import pandas as pd
import pandas_ta as ta
from typing import Optional
from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()


class FeatureEngineer:
    """
    Clase para generar características técnicas de forma modular.
    
    Organiza los indicadores por categorías para facilitar la expansión
    futura y la selección automática de features (RFE).
    """
    
    def __init__(self):
        """Inicializa el FeatureEngineer."""
        self.logger = get_logger()
    
    def _add_trend_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Añade indicadores de tendencia al DataFrame.
        
        Indicadores:
        - SMA_20: Media móvil simple 20 períodos
        - SMA_50: Media móvil simple 50 períodos
        - SMA_100: Media móvil simple 100 períodos
        - Dist_SMA200: Distancia porcentual al SMA 200 (contexto largo plazo)
        - EMA_9: Media móvil exponencial 9 períodos
        - EMA_21: Media móvil exponencial 21 períodos
        - EMA_50: Media móvil exponencial 50 períodos
        - ICH_Tenkan: Ichimoku Tenkan-sen
        - ICH_Kijun: Ichimoku Kijun-sen
        - ICH_SenkouA: Ichimoku Senkou Span A
        - ICH_SenkouB: Ichimoku Senkou Span B
        
        Args:
            df: DataFrame con datos OHLCV
            
        Returns:
            DataFrame con indicadores de tendencia añadidos
        """
        # Medias móviles simples
        df['SMA_20'] = ta.sma(df['Close'], length=20)
        df['SMA_50'] = ta.sma(df['Close'], length=50)
        df['SMA_100'] = ta.sma(df['Close'], length=100)
        
        # Medias móviles exponenciales
        df['EMA_9'] = ta.ema(df['Close'], length=9)
        df['EMA_21'] = ta.ema(df['Close'], length=21)
        df['EMA_50'] = ta.ema(df['Close'], length=50)
        
        # Contexto de largo plazo - SMA 200
        # SMA 200: Indicador de tendencia a largo plazo (principal referencia de Wall Street)
        df['SMA_200'] = ta.sma(df['Close'], length=200)
        
        # Distancia porcentual del precio actual vs SMA 200
        # Valores positivos: precio sobre la tendencia (mercado alcista)
        # Valores negativos: precio bajo la tendencia (mercado bajista)
        df['Dist_SMA200'] = (
            (df['Close'] - df['SMA_200']) / df['SMA_200']
        ) * 100
        
        # Eliminar SMA_200 raw (solo necesitamos la distancia porcentual)
        df.drop(columns=['SMA_200'], inplace=True)
        
        # Ichimoku Cloud
        ichimoku_data = ta.ichimoku(df['High'], df['Low'], df['Close'])
        if isinstance(ichimoku_data, tuple) and len(ichimoku_data) == 2:
            # pandas-ta devuelve (DataFrame con componentes, DataFrame con señales)
            ichimoku_df = ichimoku_data[0]
            if isinstance(ichimoku_df, pd.DataFrame):
                # Extraer componentes principales - buscar por diferentes nombres posibles
                cols = ichimoku_df.columns.tolist()
                # Buscar Tenkan (puede ser ITS_9, ITk_9, o similar)
                tenkan_col = next((c for c in cols if 'IT' in c and ('9' in c or 'Tenkan' in c)), None)
                kijun_col = next((c for c in cols if 'IK' in c and ('26' in c or 'Kijun' in c)), None)
                senkoua_col = next((c for c in cols if 'ISA' in c or 'SenkouA' in c), None)
                senkoub_col = next((c for c in cols if 'ISB' in c or 'SenkouB' in c), None)
                
                df['ICH_Tenkan'] = ichimoku_df[tenkan_col] if tenkan_col else None
                df['ICH_Kijun'] = ichimoku_df[kijun_col] if kijun_col else None
                df['ICH_SenkouA'] = ichimoku_df[senkoua_col] if senkoua_col else None
                df['ICH_SenkouB'] = ichimoku_df[senkoub_col] if senkoub_col else None
        elif isinstance(ichimoku_data, pd.DataFrame):
            # Si devuelve directamente un DataFrame
            cols = ichimoku_data.columns.tolist()
            tenkan_col = next((c for c in cols if 'IT' in c and ('9' in c or 'Tenkan' in c)), None)
            kijun_col = next((c for c in cols if 'IK' in c and ('26' in c or 'Kijun' in c)), None)
            senkoua_col = next((c for c in cols if 'ISA' in c or 'SenkouA' in c), None)
            senkoub_col = next((c for c in cols if 'ISB' in c or 'SenkouB' in c), None)
            
            df['ICH_Tenkan'] = ichimoku_data[tenkan_col] if tenkan_col else None
            df['ICH_Kijun'] = ichimoku_data[kijun_col] if kijun_col else None
            df['ICH_SenkouA'] = ichimoku_data[senkoua_col] if senkoua_col else None
            df['ICH_SenkouB'] = ichimoku_data[senkoub_col] if senkoub_col else None
        
        # Manejar NaN en indicadores de tendencia
        df['SMA_100'] = df['SMA_100'].bfill().fillna(df['Close'])
        df['EMA_9'] = df['EMA_9'].bfill().fillna(df['Close'])
        df['EMA_21'] = df['EMA_21'].bfill().fillna(df['Close'])
        df['EMA_50'] = df['EMA_50'].bfill().fillna(df['Close'])
        # Ichimoku: si no se pudo extraer, usar Close como fallback
        if 'ICH_Tenkan' not in df.columns:
            df['ICH_Tenkan'] = df['Close']
        if 'ICH_Kijun' not in df.columns:
            df['ICH_Kijun'] = df['Close']
        if 'ICH_SenkouA' not in df.columns:
            df['ICH_SenkouA'] = df['Close']
        if 'ICH_SenkouB' not in df.columns:
            df['ICH_SenkouB'] = df['Close']
        df['ICH_Tenkan'] = df['ICH_Tenkan'].bfill().fillna(df['Close'])
        df['ICH_Kijun'] = df['ICH_Kijun'].bfill().fillna(df['Close'])
        df['ICH_SenkouA'] = df['ICH_SenkouA'].bfill().fillna(df['Close'])
        df['ICH_SenkouB'] = df['ICH_SenkouB'].bfill().fillna(df['Close'])
        
        return df
    
    def _add_momentum_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Añade indicadores de momentum al DataFrame.
        
        Indicadores:
        - RSI: Relative Strength Index (14 períodos)
        - ADX_14: Average Directional Index (14 períodos)
        - MACDh_12_26_9: MACD Histograma
        - STOCHk_14_3_3: Stochastic Oscillator %K
        - STOCHd_14_3_3: Stochastic Oscillator %D
        - ROC_10: Rate of Change (10 períodos)
        - WILLR_14: Williams %R (14 períodos)
        - CCI_14: Commodity Channel Index (14 períodos)
        
        Args:
            df: DataFrame con datos OHLCV
            
        Returns:
            DataFrame con indicadores de momentum añadidos
        """
        # RSI usando pandas-ta
        df['RSI'] = ta.rsi(df['Close'], length=14)
        
        # ADX usando pandas-ta
        adx_data = ta.adx(df['High'], df['Low'], df['Close'], length=14)
        if isinstance(adx_data, pd.DataFrame):
            df['ADX_14'] = adx_data['ADX_14']
        else:
            df['ADX_14'] = adx_data
        
        # MACD (Moving Average Convergence Divergence) usando pandas-ta
        macd_data = ta.macd(df['Close'], fast=12, slow=26, signal=9)
        if isinstance(macd_data, pd.DataFrame):
            # Nos interesa el histograma MACD (MACDh)
            df['MACDh_12_26_9'] = macd_data['MACDh_12_26_9']
        
        # Oscilador estocástico usando pandas-ta
        stoch_data = ta.stoch(df['High'], df['Low'], df['Close'], k=14, d=3)
        if isinstance(stoch_data, pd.DataFrame):
            # Extraer %K y %D
            df['STOCHk_14_3_3'] = stoch_data['STOCHk_14_3_3']
            df['STOCHd_14_3_3'] = stoch_data['STOCHd_14_3_3']
        
        # RATE OF CHANGE (ROC) - INDICADOR DE MOMENTUM
        # ROC 10: Mide el cambio porcentual del precio en los últimos 10 días
        # Valores positivos = Momentum alcista (precio subiendo)
        # Valores negativos = Momentum bajista (precio cayendo)
        # ROC = ((Precio_actual - Precio_hace_10_días) / Precio_hace_10_días) * 100
        df['ROC_10'] = ta.roc(df['Close'], length=10)
        
        # Williams %R (14 períodos)
        # Oscilador de momentum que mide niveles de sobrecompra/sobreventa
        # Rango: -100 a 0
        # > -20: Sobrecompra
        # < -80: Sobreventa
        willr_data = ta.willr(df['High'], df['Low'], df['Close'], length=14)
        if isinstance(willr_data, pd.Series):
            df['WILLR_14'] = willr_data
        elif isinstance(willr_data, pd.DataFrame):
            df['WILLR_14'] = willr_data.iloc[:, 0]
        else:
            df['WILLR_14'] = willr_data
        
        # CCI (Commodity Channel Index) - 14 períodos
        # Mide la desviación del precio de su media estadística
        # > +100: Sobrecompra (posible reversión bajista)
        # < -100: Sobreventa (posible reversión alcista)
        cci_data = ta.cci(df['High'], df['Low'], df['Close'], length=14)
        if isinstance(cci_data, pd.Series):
            df['CCI_14'] = cci_data
        elif isinstance(cci_data, pd.DataFrame):
            df['CCI_14'] = cci_data.iloc[:, 0]
        else:
            df['CCI_14'] = cci_data
        
        # Manejar NaN en indicadores de momentum
        df['WILLR_14'] = df['WILLR_14'].fillna(0)
        df['CCI_14'] = df['CCI_14'].fillna(0)
        df['STOCHd_14_3_3'] = df['STOCHd_14_3_3'].fillna(50)  # Valor neutral para Stochastic
        
        return df
    
    def _add_volatility_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Añade indicadores de volatilidad al DataFrame.
        
        Indicadores:
        - Return: Retorno diario (cambio porcentual)
        - Volatility: Volatilidad móvil 20 períodos (desviación estándar)
        - BBP_20_2.0_2.0: Bollinger Bands %B (posición relativa)
        - BBU_20_2.0: Bollinger Bands Upper (banda superior)
        - BBL_20_2.0: Bollinger Bands Lower (banda inferior)
        - BBW_20_2.0: Bollinger Band Width
        - ATR_14: Average True Range (14 períodos)
        - KC_U: Keltner Channels Upper
        - KC_M: Keltner Channels Middle
        - KC_L: Keltner Channels Lower
        - DC_U: Donchian Channels Upper
        - DC_M: Donchian Channels Middle
        - DC_L: Donchian Channels Lower
        
        Args:
            df: DataFrame con datos OHLCV
            
        Returns:
            DataFrame con indicadores de volatilidad añadidos
        """
        # Retornos
        df['Return'] = df['Close'].pct_change()
        
        # Volatilidad (desviación estándar móvil de 20 períodos)
        df['Volatility'] = df['Return'].rolling(window=20).std()
        
        # Bandas de Bollinger usando pandas-ta
        bbands_data = ta.bbands(df['Close'], length=20, std=2)
        if isinstance(bbands_data, pd.DataFrame):
            # Extraer todas las componentes de Bollinger Bands
            df['BBP_20_2.0_2.0'] = bbands_data['BBP_20_2.0_2.0']
            df['BBU_20_2.0'] = bbands_data['BBU_20_2.0_2.0']  # Upper Band
            df['BBL_20_2.0'] = bbands_data['BBL_20_2.0_2.0']  # Lower Band
            # BBW (Bollinger Band Width)
            df['BBW_20_2.0'] = bbands_data['BBB_20_2.0_2.0']
        
        # AVERAGE TRUE RANGE (ATR) - INDICADOR DE VOLATILIDAD
        # ATR 14: Mide la volatilidad del mercado
        # Valores altos = alta volatilidad (mercado nervioso)
        # Valores bajos = baja volatilidad (mercado tranquilo)
        df['ATR_14'] = ta.atr(df['High'], df['Low'], df['Close'], length=14)
        
        # Keltner Channels
        # Canales de volatilidad basados en ATR
        kc_data = ta.kc(df['High'], df['Low'], df['Close'], length=20, scalar=2)
        if isinstance(kc_data, pd.DataFrame):
            cols = kc_data.columns.tolist()
            # Buscar columnas por nombre o usar índices
            kc_u_col = next((c for c in cols if 'KCU' in c or 'Upper' in c), cols[0] if len(cols) > 0 else None)
            kc_m_col = next((c for c in cols if 'KCM' in c or 'Middle' in c), cols[1] if len(cols) > 1 else None)
            kc_l_col = next((c for c in cols if 'KCL' in c or 'Lower' in c), cols[2] if len(cols) > 2 else None)
            
            df['KC_U'] = kc_data[kc_u_col] if kc_u_col else None
            df['KC_M'] = kc_data[kc_m_col] if kc_m_col else None
            df['KC_L'] = kc_data[kc_l_col] if kc_l_col else None
        
        # Donchian Channels
        # Canales basados en máximos y mínimos de N períodos
        dc_data = ta.donchian(df['High'], df['Low'], length=20)
        if isinstance(dc_data, pd.DataFrame):
            cols = dc_data.columns.tolist()
            # Buscar columnas por nombre o usar índices
            dc_u_col = next((c for c in cols if 'DCU' in c or 'DCH' in c or 'Upper' in c), cols[0] if len(cols) > 0 else None)
            dc_m_col = next((c for c in cols if 'DCM' in c or 'Middle' in c), cols[1] if len(cols) > 1 else None)
            dc_l_col = next((c for c in cols if 'DCL' in c or 'DCL' in c or 'Lower' in c), cols[2] if len(cols) > 2 else None)
            
            df['DC_U'] = dc_data[dc_u_col] if dc_u_col else None
            df['DC_M'] = dc_data[dc_m_col] if dc_m_col else None
            df['DC_L'] = dc_data[dc_l_col] if dc_l_col else None
        
        # Manejar NaN en indicadores de volatilidad
        df['BBU_20_2.0'] = df['BBU_20_2.0'].bfill().fillna(df['Close'])
        df['BBL_20_2.0'] = df['BBL_20_2.0'].bfill().fillna(df['Close'])
        # Keltner Channels: si no se pudo extraer, usar Close como fallback
        if 'KC_U' not in df.columns:
            df['KC_U'] = df['Close']
        if 'KC_M' not in df.columns:
            df['KC_M'] = df['Close']
        if 'KC_L' not in df.columns:
            df['KC_L'] = df['Close']
        df['KC_U'] = df['KC_U'].bfill().fillna(df['Close'])
        df['KC_M'] = df['KC_M'].bfill().fillna(df['Close'])
        df['KC_L'] = df['KC_L'].bfill().fillna(df['Close'])
        # Donchian Channels: si no se pudo extraer, usar High/Low/Close como fallback
        if 'DC_U' not in df.columns:
            df['DC_U'] = df['High']
        if 'DC_M' not in df.columns:
            df['DC_M'] = df['Close']
        if 'DC_L' not in df.columns:
            df['DC_L'] = df['Low']
        df['DC_U'] = df['DC_U'].bfill().fillna(df['High'])
        df['DC_M'] = df['DC_M'].bfill().fillna(df['Close'])
        df['DC_L'] = df['DC_L'].bfill().fillna(df['Low'])
        
        return df
    
    def _add_volume_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Añade indicadores de volumen al DataFrame.
        
        Indicadores:
        - OBV: On-Balance Volume
        - OBV_SMA_20: Media móvil simple de 20 períodos del OBV
        - MFI_14: Money Flow Index (14 períodos)
        - Vol_Trend: Indicador booleano de tendencia de volumen
        - CMF_20: Chaikin Money Flow (20 períodos)
        - EOM_14: Ease of Movement (14 períodos)
        - VI_P: Vortex Indicator Positive (+VI)
        - VI_N: Vortex Indicator Negative (-VI)
        
        NOTA: Estos indicadores se calculan para uso en lógica de reglas del backtester,
        pero NO se incluyen en la lista de FEATURES del modelo XGBoost.
        
        Args:
            df: DataFrame con datos OHLCV
            
        Returns:
            DataFrame con indicadores de volumen añadidos
        """
        # OBV (On-Balance Volume): Acumula volumen basado en la dirección del precio
        # Valores crecientes = Acumulación (compradores dominan)
        # Valores decrecientes = Distribución (vendedores dominan)
        df['OBV'] = ta.obv(df['Close'], df['Volume'])
        
        # OBV_SMA_20: Media móvil simple de 20 períodos del OBV
        # Permite identificar la tendencia del volumen acumulado
        df['OBV_SMA_20'] = ta.sma(df['OBV'], length=20)
        
        # MFI_14 (Money Flow Index): Indicador de momentum que incorpora volumen
        # Rango: 0-100
        # > 80: Sobrecompra (posible reversión bajista)
        # < 20: Sobreventa (posible reversión alcista)
        # 14 períodos: Estándar para identificar flujos de dinero
        df['MFI_14'] = ta.mfi(
            df['High'], 
            df['Low'], 
            df['Close'], 
            df['Volume'], 
            length=14
        )
        
        # CMF (Chaikin Money Flow) - 20 períodos
        # Mide el flujo de dinero acumulado usando precio y volumen
        # Rango: -1 a +1
        # > 0: Acumulación (compradores dominan)
        # < 0: Distribución (vendedores dominan)
        cmf_data = ta.cmf(df['High'], df['Low'], df['Close'], df['Volume'], length=20)
        if isinstance(cmf_data, pd.Series):
            df['CMF_20'] = cmf_data
        elif isinstance(cmf_data, pd.DataFrame):
            df['CMF_20'] = cmf_data.iloc[:, 0]
        else:
            df['CMF_20'] = cmf_data
        
        # EOM (Ease of Movement) - 14 períodos
        # Mide la relación entre el cambio de precio y el volumen
        # Valores positivos: Movimiento alcista fácil (bajo volumen, alto cambio de precio)
        # Valores negativos: Movimiento bajista fácil
        eom_data = ta.eom(df['High'], df['Low'], df['Close'], df['Volume'], length=14)
        if isinstance(eom_data, pd.Series):
            df['EOM_14'] = eom_data
        elif isinstance(eom_data, pd.DataFrame):
            df['EOM_14'] = eom_data.iloc[:, 0]
        else:
            df['EOM_14'] = eom_data
        
        # Vortex Indicator
        # Mide la dirección de la tendencia usando máximos y mínimos
        # +VI: Mide movimiento alcista
        # -VI: Mide movimiento bajista
        vi_data = ta.vortex(df['High'], df['Low'], df['Close'], length=14)
        if isinstance(vi_data, pd.DataFrame):
            cols = vi_data.columns.tolist()
            # Buscar columnas por nombre o usar índices
            vi_p_col = next((c for c in cols if 'VI+' in c or 'VIP' in c or 'Positive' in c), cols[0] if len(cols) > 0 else None)
            vi_n_col = next((c for c in cols if 'VI-' in c or 'VIN' in c or 'Negative' in c), cols[1] if len(cols) > 1 else None)
            
            df['VI_P'] = vi_data[vi_p_col] if vi_p_col else None
            df['VI_N'] = vi_data[vi_n_col] if vi_n_col else None
        elif isinstance(vi_data, tuple) and len(vi_data) == 2:
            df['VI_P'] = vi_data[0]
            df['VI_N'] = vi_data[1]
        
        # Manejar NaN iniciales en indicadores de volumen
        # OBV: Rellenar NaN iniciales con 0 (primer valor es 0 por definición)
        df['OBV'] = df['OBV'].fillna(0)
        
        # OBV_SMA_20: Rellenar NaN iniciales con bfill (backward fill) desde el primer valor válido
        df['OBV_SMA_20'] = df['OBV_SMA_20'].bfill().fillna(0)
        
        # MFI_14: Rellenar NaN iniciales con 50 (valor neutral del indicador)
        df['MFI_14'] = df['MFI_14'].fillna(50)
        
        # CMF_20: Rellenar NaN con 0 (valor neutral)
        df['CMF_20'] = df['CMF_20'].fillna(0)
        
        # EOM_14: Rellenar NaN con 0
        df['EOM_14'] = df['EOM_14'].fillna(0)
        
        # VI_P y VI_N: si no se pudo extraer, usar 0 como fallback
        if 'VI_P' not in df.columns:
            df['VI_P'] = 0
        if 'VI_N' not in df.columns:
            df['VI_N'] = 0
        df['VI_P'] = df['VI_P'].fillna(0)
        df['VI_N'] = df['VI_N'].fillna(0)
        
        # Vol_Trend: Indicador booleano de tendencia de volumen
        # 1: OBV > OBV_SMA_20 (volumen acumulado en tendencia alcista)
        # 0: OBV <= OBV_SMA_20 (volumen acumulado en tendencia bajista o neutral)
        # Útil para identificar oportunidades ocultas cuando ADX < 25
        df['Vol_Trend'] = (df['OBV'] > df['OBV_SMA_20']).astype(int)
        
        return df
    
    def _add_target(self, df: pd.DataFrame, target_column: str) -> pd.DataFrame:
        """
        Añade la variable target al DataFrame.
        
        Args:
            df: DataFrame con datos OHLCV y características
            target_column: Nombre de la columna objetivo a crear
            
        Returns:
            DataFrame con la columna target añadida
        """
        # Target: True si el precio de mañana es mayor que el de hoy
        df[target_column] = (df['Close'].shift(-1) > df['Close']).astype(int)
        
        return df
    
    def generate_features(
        self, 
        datos: pd.DataFrame, 
        target_column: str = 'Target'
    ) -> Optional[pd.DataFrame]:
        """
        Método principal que orquesta la generación de todas las características técnicas.
        
        Calcula aproximadamente 35 características técnicas incluyendo medias móviles,
        indicadores de momentum, volatilidad y volumen. Esta "Feature Explosion" permite
        capturar más matices del mercado. Luego se utilizará RFE para seleccionar las mejores.
        
        Args:
            datos: DataFrame con datos OHLCV (debe contener columnas: Open, High, Low, 
                   Close, Volume)
            target_column: Nombre de la columna objetivo a crear (default: 'Target')
        
        Returns:
            DataFrame con características técnicas añadidas y sin valores nulos.
            Retorna None si ocurre un error durante el procesamiento.
            
        Raises:
            Exception: Si ocurre un error al calcular las características técnicas.
        """
        try:
            self.logger.info("[FEATURES] Creando características técnicas...")
            
            # Crear una copia para no modificar los datos originales
            df = datos.copy()
            
            # Añadir indicadores por categoría
            df = self._add_trend_indicators(df)
            df = self._add_momentum_indicators(df)
            df = self._add_volatility_indicators(df)
            df = self._add_volume_indicators(df)
            df = self._add_target(df, target_column)
            
            # Limpieza final: Eliminar filas con valores nulos
            # (especialmente al inicio por los indicadores)
            df_limpio = df.dropna()
            
            self.logger.info(f"[SUCCESS] Características creadas: {len(df_limpio)} registros")
            self.logger.info(f"[INFO] Características disponibles: {list(df_limpio.columns)}")
            self.logger.info("[SUCCESS] Feature engineering completado")
            
            return df_limpio
            
        except Exception as e:
            self.logger.error(f"[ERROR] Error creando características: {str(e)}")
            return None


def crear_caracteristicas(
    datos: pd.DataFrame, 
    target_column: str = 'Target'
) -> Optional[pd.DataFrame]:
    """
    Función wrapper para mantener compatibilidad con código existente.
    
    Crea características técnicas usando pandas-ta.
    
    Calcula aproximadamente 35 características técnicas incluyendo medias móviles,
    indicadores de momentum, volatilidad y volumen. Esta "Feature Explosion" permite
    capturar más matices del mercado. Luego se utilizará RFE para seleccionar las mejores.
    
    Args:
        datos: DataFrame con datos OHLCV (debe contener columnas: Open, High, Low, 
               Close, Volume)
        target_column: Nombre de la columna objetivo a crear (default: 'Target')
    
    Returns:
        DataFrame con características técnicas añadidas y sin valores nulos.
        Retorna None si ocurre un error durante el procesamiento.
        
    Raises:
        Exception: Si ocurre un error al calcular las características técnicas.
    """
    engineer = FeatureEngineer()
    return engineer.generate_features(datos, target_column)
