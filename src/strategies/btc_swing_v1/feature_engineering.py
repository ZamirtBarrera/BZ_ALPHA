"""
BZ Alpha - Ingeniería de Características v3.3 (HÍBRIDA)
Módulo para crear características técnicas usando pandas-ta.

VERSIÓN 3.3: MODELO HÍBRIDO v2.1 + GESTIÓN DE RIESGO v3.0
===========================================================
Este módulo genera 13 características técnicas, pero el MODELO solo usa 10:

CARACTERÍSTICAS PARA EL MODELO (10 - v2.1):
--------------------------------------------
1. SMA_20: Media móvil simple 20 períodos
2. SMA_50: Media móvil simple 50 períodos  
3. Return: Retorno diario
4. Volatility: Volatilidad móvil 20 períodos
5. RSI: Relative Strength Index
6. ADX_14: Average Directional Index
7. MACDh_12_26_9: MACD Histograma
8. BBP_20_2.0_2.0: Bollinger Bands %B (posición relativa)
9. STOCHk_14_3_3: Stochastic Oscillator %K
10. Dist_SMA200: Distancia % al SMA 200 (Contexto largo plazo)

CARACTERÍSTICAS CALCULADAS PERO NO USADAS EN EL MODELO (3):
------------------------------------------------------------
11. ATR_14: Average True Range → SOLO para gestión de riesgo dinámico
12. BBW_20_2.0: Bollinger Band Width → NO usado en v3.3
13. ROC_10: Rate of Change → NO usado en v3.3

Filosofía v3.3: El modelo predice con las señales probadas de v2.1,
pero el sistema de riesgo se ajusta dinámicamente usando ATR (v3.0).

ARQUITECTURA v4.0: ORIENTADA A OBJETOS
=======================================
Refactorizado a arquitectura modular para soportar 30+ indicadores y RFE.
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
        - Dist_SMA200: Distancia porcentual al SMA 200 (contexto largo plazo)
        
        Args:
            df: DataFrame con datos OHLCV
            
        Returns:
            DataFrame con indicadores de tendencia añadidos
        """
        # Medias móviles simples
        df['SMA_20'] = ta.sma(df['Close'], length=20)
        df['SMA_50'] = ta.sma(df['Close'], length=50)
        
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
        
        return df
    
    def _add_momentum_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Añade indicadores de momentum al DataFrame.
        
        Indicadores:
        - RSI: Relative Strength Index (14 períodos)
        - ADX_14: Average Directional Index (14 períodos)
        - MACDh_12_26_9: MACD Histograma
        - STOCHk_14_3_3: Stochastic Oscillator %K
        - ROC_10: Rate of Change (10 períodos)
        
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
            # Nos interesa la línea %K (STOCHk)
            df['STOCHk_14_3_3'] = stoch_data['STOCHk_14_3_3']
        
        # RATE OF CHANGE (ROC) - INDICADOR DE MOMENTUM
        # ROC 10: Mide el cambio porcentual del precio en los últimos 10 días
        # Valores positivos = Momentum alcista (precio subiendo)
        # Valores negativos = Momentum bajista (precio cayendo)
        # ROC = ((Precio_actual - Precio_hace_10_días) / Precio_hace_10_días) * 100
        df['ROC_10'] = ta.roc(df['Close'], length=10)
        
        return df
    
    def _add_volatility_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Añade indicadores de volatilidad al DataFrame.
        
        Indicadores:
        - Return: Retorno diario (cambio porcentual)
        - Volatility: Volatilidad móvil 20 períodos (desviación estándar)
        - BBP_20_2.0_2.0: Bollinger Bands %B (posición relativa)
        - BBW_20_2.0: Bollinger Band Width
        - ATR_14: Average True Range (14 períodos)
        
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
            # Nos interesa %B (BBP), que muestra la posición relativa del precio
            df['BBP_20_2.0_2.0'] = bbands_data['BBP_20_2.0_2.0']
            
            # También extraemos BBW (Bollinger Band Width)
            # BBW mide el ancho de las bandas como % del precio
            # Valores altos = Alta volatilidad / Expansión
            # Valores bajos = Baja volatilidad / Contracción (squeeze)
            # NOTA: pandas-ta nombra esta columna como BBB_20_2.0_2.0 (Bollinger Band Bandwidth)
            df['BBW_20_2.0'] = bbands_data['BBB_20_2.0_2.0']
        
        # AVERAGE TRUE RANGE (ATR) - INDICADOR DE VOLATILIDAD
        # ATR 14: Mide la volatilidad del mercado
        # Valores altos = alta volatilidad (mercado nervioso)
        # Valores bajos = baja volatilidad (mercado tranquilo)
        df['ATR_14'] = ta.atr(df['High'], df['Low'], df['Close'], length=14)
        
        return df
    
    def _add_volume_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Añade indicadores de volumen al DataFrame.
        
        Indicadores:
        - OBV: On-Balance Volume
        - OBV_SMA_20: Media móvil simple de 20 períodos del OBV
        - MFI_14: Money Flow Index (14 períodos)
        - Vol_Trend: Indicador booleano de tendencia de volumen
        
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
        
        # Manejar NaN iniciales en indicadores de volumen
        # OBV: Rellenar NaN iniciales con 0 (primer valor es 0 por definición)
        df['OBV'] = df['OBV'].fillna(0)
        
        # OBV_SMA_20: Rellenar NaN iniciales con bfill (backward fill) desde el primer valor válido
        df['OBV_SMA_20'] = df['OBV_SMA_20'].bfill().fillna(0)
        
        # MFI_14: Rellenar NaN iniciales con 50 (valor neutral del indicador)
        df['MFI_14'] = df['MFI_14'].fillna(50)
        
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
        
        Calcula 13 características técnicas incluyendo medias móviles, indicadores
        de momentum, volatilidad y volumen. El modelo utiliza 10 de estas características
        para las predicciones.
        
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
    
    Calcula 13 características técnicas incluyendo medias móviles, indicadores
    de momentum, volatilidad y volumen. El modelo utiliza 10 de estas características
    para las predicciones.
    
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
