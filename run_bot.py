"""
BZ Alpha - Script de Ejecución en Vivo (Live Trading)
Este script ejecuta trading en vivo usando Alpaca con la nueva arquitectura refactorizada.

USO:
    python run_bot.py --asset btc_usd              # Ejecutar una vez
    python run_bot.py --asset btc_usd --loop       # Ejecutar en modo bucle 24/7

El script:
1. Carga el modelo más reciente entrenado
2. Obtiene datos recientes de Alpaca
3. Calcula features usando feature_engineering
4. Aplica filtros (Domingo, ADX)
5. Realiza predicciones
6. Ejecuta trades según las señales del modelo

MODO BUCLE (--loop):
- El bot se ejecuta en un bucle infinito
- Ejecuta la lógica de trading una vez al día a las 00:05 UTC
- Envía notificaciones por Telegram sobre el estado y decisiones
"""

import argparse
import importlib
import sys
import os
import glob
import joblib
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import pandas as pd

from dotenv import load_dotenv
from src.core.logger_config import setup_logging
from src.core.broker_connection import AlpacaConnection
from src.core.notifications import enviar_mensaje_telegram, verificar_configuracion_telegram

# Intentar importar schedule, si no está disponible, usar cálculo manual
try:
    import schedule
    SCHEDULE_AVAILABLE = True
except ImportError:
    SCHEDULE_AVAILABLE = False
    logger = None  # Se inicializará después de setup_logging

# Configurar logger
logger = setup_logging()

# Cargar variables de entorno
load_dotenv()


def cargar_configuracion_activo(asset_name: str):
    """
    Carga dinámicamente la configuración de un activo.
    """
    try:
        logger.info(f"[CONFIG] Cargando configuración para activo: {asset_name}")
        asset_config = importlib.import_module(f"config.assets.{asset_name}")
        logger.info("[CONFIG] ✅ Configuración cargada exitosamente")
        return asset_config
    except ModuleNotFoundError:
        logger.error(f"[CONFIG] ❌ No se encontró configuración para el activo: {asset_name}")
        logger.error(f"[CONFIG] Verifique que existe el archivo: config/assets/{asset_name}.py")
        sys.exit(1)
    except Exception as exc:
        logger.error(f"[CONFIG] ❌ Error cargando configuración: {str(exc)}")
        sys.exit(1)


def cargar_modulos_estrategia(strategy_name: str) -> Dict[str, object]:
    """
    Carga dinámicamente los módulos core de una estrategia específica.
    """
    try:
        logger.info(f"[STRATEGY] Cargando estrategia: {strategy_name}")
        base_path = f"src.strategies.{strategy_name}"
        feature_engineering = importlib.import_module(f"{base_path}.feature_engineering")
        model_trainer = importlib.import_module(f"{base_path}.model_trainer")

        logger.info("[STRATEGY] ✅ Estrategia cargada exitosamente")
        return {
            "feature_engineering": feature_engineering,
            "model_trainer": model_trainer,
        }
    except ModuleNotFoundError as exc:
        logger.error(f"[STRATEGY] ❌ No se encontró la estrategia: {strategy_name}")
        logger.error(f"[STRATEGY] Error: {str(exc)}")
        sys.exit(1)
    except Exception as exc:
        logger.error(f"[STRATEGY] ❌ Error cargando estrategia: {str(exc)}")
        sys.exit(1)


def encontrar_modelo_mas_reciente(asset_name: str) -> Optional[str]:
    """
    Encuentra el modelo más reciente para un activo.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
    
    Returns:
        Ruta al modelo más reciente o None si no se encuentra
    """
    pattern = f"models/bz_alpha_model_{asset_name}.joblib"
    modelos = glob.glob(pattern)
    
    if not modelos:
        logger.error(f"[MODEL] ❌ No se encontró modelo para {asset_name}")
        logger.error(f"[MODEL] Buscando archivos que coincidan con: {pattern}")
        return None
    
    # Ordenar por fecha de modificación (más reciente primero)
    modelo_mas_reciente = max(modelos, key=os.path.getmtime)
    logger.info(f"[MODEL] ✅ Modelo encontrado: {modelo_mas_reciente}")
    logger.info(f"[MODEL] Fecha de modificación: {datetime.fromtimestamp(os.path.getmtime(modelo_mas_reciente))}")
    
    return modelo_mas_reciente


def cargar_modelo_con_metadata(ruta_modelo: str) -> Optional[Dict[str, Any]]:
    """
    Carga el modelo y extrae toda la información incluyendo metadata.
    
    Args:
        ruta_modelo: Ruta al archivo .joblib
    
    Returns:
        Diccionario con 'modelo', 'metadata', 'features', 'target' o None si hay error
    """
    try:
        logger.info(f"[MODEL] Cargando modelo desde: {ruta_modelo}")
        modelo_cargado = joblib.load(ruta_modelo)
        
        modelo = modelo_cargado.get('modelo')
        metadata = modelo_cargado.get('metadata', {})
        features = modelo_cargado.get('features', [])
        target = modelo_cargado.get('target', 'Target')
        
        if modelo is None:
            logger.error("[MODEL] ❌ El modelo cargado no contiene un modelo válido")
            return None
        
        logger.info("[MODEL] ✅ Modelo cargado exitosamente")
        logger.info(f"[MODEL] Features: {len(features)} características")
        logger.info(f"[MODEL] Target: {target}")
        
        if metadata:
            logger.info("[MODEL] Metadata del modelo:")
            for key, value in metadata.items():
                logger.info(f"        - {key}: {value}")
        
        # Extraer adx_threshold de los best_params_optuna en metadata
        adx_threshold = None
        if 'best_params_optuna' in metadata and metadata['best_params_optuna']:
            best_params = metadata['best_params_optuna']
            if isinstance(best_params, dict) and 'adx_threshold' in best_params:
                adx_threshold = best_params['adx_threshold']
                logger.info(f"[MODEL] ✅ ADX Threshold extraído: {adx_threshold}")
            else:
                logger.warning("[MODEL] ⚠️ best_params_optuna no contiene adx_threshold")
        else:
            logger.warning("[MODEL] ⚠️ No se encontró best_params_optuna en metadata, usando valor por defecto")
            adx_threshold = 20  # Valor conservador por defecto
        
        if adx_threshold is None:
            adx_threshold = 20  # Fallback a valor por defecto
        
        return {
            'modelo': modelo,
            'metadata': metadata,
            'features': features,
            'target': target,
            'adx_threshold': adx_threshold
        }
        
    except Exception as e:
        logger.error(f"[MODEL] ❌ Error cargando modelo: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def obtener_datos_recientes_alpaca(alpaca: AlpacaConnection, ticker: str, dias: int = 365) -> Optional[pd.DataFrame]:
    """
    Obtiene datos recientes de Alpaca y los convierte a DataFrame.
    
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
        
        barras = alpaca.obtener_barras_historicas(ticker, dias=dias)
        
        if barras is None or barras.empty:
            logger.error(f"[DATA] ❌ No se obtuvieron datos de Alpaca para {ticker}")
            return None
        
        # Convertir a DataFrame si es necesario
        if isinstance(barras, list):
            # Si es una lista, convertir a DataFrame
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
                # Extraer el nivel de timestamp como índice
                df.index = df.index.get_level_values(timestamp_level)
                logger.debug(f"[DATA] DEBUG: Extraído nivel {timestamp_level} como índice")
            else:
                # Si no encontramos el nivel de timestamp, usar el último nivel
                logger.warning("[DATA] ⚠️ No se identificó nivel de timestamp en MultiIndex, usando último nivel")
                df.index = df.index.get_level_values(-1)
        
        # ========================================================================
        # PASO 2: Asegurar que el índice sea datetime
        # ========================================================================
        if not isinstance(df.index, pd.DatetimeIndex):
            logger.debug("[DATA] DEBUG: El índice no es DatetimeIndex, intentando convertir...")
            
            # Intentar convertir el índice directamente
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


def aplicar_filtros(fecha: datetime, datos: pd.DataFrame, adx_threshold: float):
    """
    Aplica los filtros de trading (Domingo y ADX).
    
    Args:
        fecha: Fecha actual
        datos: DataFrame con datos (debe tener ADX_14)
        adx_threshold: Umbral de ADX del modelo
    
    Returns:
        Tupla (puede_operar: bool, razon: str)
    """
    # Filtro Domingo
    dia_semana = fecha.weekday()  # 0=Lunes, 6=Domingo
    if dia_semana == 6:
        return False, "Domingo - Trading no permitido"
    
    # Filtro ADX
    if 'ADX_14' not in datos.columns:
        logger.warning("[FILTER] ⚠️ ADX_14 no disponible, saltando filtro ADX")
        return True, "Filtros pasados (ADX no disponible)"
    
    # Obtener ADX más reciente
    adx_actual = datos['ADX_14'].iloc[-1]
    
    if pd.isna(adx_actual):
        logger.warning("[FILTER] ⚠️ ADX_14 es NaN, saltando filtro ADX")
        return True, "Filtros pasados (ADX NaN)"
    
    if adx_actual < adx_threshold:
        return False, f"ADX insuficiente ({adx_actual:.2f} < {adx_threshold})"
    
    return True, f"Filtros pasados (ADX={adx_actual:.2f} >= {adx_threshold})"


def ejecutar_trading_vivo(asset_name: str, strategy_name: str, paper: bool = True) -> Dict[str, Any]:
    """
    Ejecuta una iteración de trading en vivo.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
        strategy_name: Nombre de la estrategia (ej: 'btc_swing_v1')
        paper: Si es True, usa paper trading
    
    Returns:
        Diccionario con información del resumen de la ejecución
    """
    # Inicializar resumen con valores por defecto
    resumen_base = {
        'exito': False,
        'ticker': asset_name,
        'precio_actual': 0,
        'prediccion': -1,
        'en_posicion': False,
        'adx': None,
        'adx_threshold': 20,
        'decision': 'ERROR',
        'error': None
    }
    
    try:
        logger.info("=" * 80)
        logger.info("🤖 BZ ALPHA - EJECUCIÓN DE TRADING EN VIVO")
        logger.info("=" * 80)
        logger.info(f"[CONFIG] Activo: {asset_name}")
        logger.info(f"[CONFIG] Estrategia: {strategy_name}")
        logger.info(f"[CONFIG] Modo: {'Paper Trading' if paper else 'CUENTA REAL'}")
        logger.info(f"[CONFIG] Fecha/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Paso 1: Cargar configuración y módulos
        asset_config = cargar_configuracion_activo(asset_name)
        strategy_modules = cargar_modulos_estrategia(strategy_name)
        
        # Paso 2: Encontrar y cargar modelo más reciente
        ruta_modelo = encontrar_modelo_mas_reciente(asset_name)
        if ruta_modelo is None:
            error_msg = f"No se puede continuar sin un modelo entrenado. Ejecute primero: python main.py --asset {asset_name} --mode backtest"
            logger.error(f"[ERROR] {error_msg}")
            resumen_base['error'] = error_msg
            return resumen_base
        
        modelo_info = cargar_modelo_con_metadata(ruta_modelo)
        if modelo_info is None:
            error_msg = "No se pudo cargar el modelo"
            logger.error(f"[ERROR] {error_msg}")
            resumen_base['error'] = error_msg
            return resumen_base
        
        modelo = modelo_info['modelo']
        features = modelo_info['features']
        adx_threshold = modelo_info['adx_threshold']
        
        logger.info(f"[MODEL] ✅ Modelo cargado: {len(features)} features, ADX threshold: {adx_threshold}")
        
        # Paso 3: Conectar con Alpaca
        logger.info("[ALPACA] Conectando con Alpaca...")
        alpaca = AlpacaConnection(paper=paper)
        
        if not alpaca.esta_conectado():
            error_msg = "No se pudo conectar con Alpaca"
            logger.error(f"[ALPACA] ❌ {error_msg}")
            resumen_base['error'] = error_msg
            return resumen_base
        
        # Obtener información de cuenta
        info_cuenta = alpaca.obtener_informacion_cuenta()
        if info_cuenta:
            logger.info(f"[ALPACA] Efectivo disponible: ${info_cuenta['cash']:,.2f}")
            logger.info(f"[ALPACA] Poder de compra: ${info_cuenta['buying_power']:,.2f}")
        
        # Paso 4: Obtener datos recientes
        # IMPORTANTE: Solicitamos 365 días para que indicadores largos (SMA_200, etc.) se calculen correctamente
        ticker = asset_config.TICKER
        datos_raw = obtener_datos_recientes_alpaca(alpaca, ticker, dias=365)
        
        if datos_raw is None or datos_raw.empty:
            error_msg = "No se pudieron obtener datos de Alpaca"
            logger.error(f"[ERROR] {error_msg}")
            resumen_base['error'] = error_msg
            return resumen_base
        
        # Paso 5: Calcular features
        logger.info("[FEATURES] Calculando características técnicas...")
        feature_engineering = strategy_modules['feature_engineering']
        datos_con_features = feature_engineering.crear_caracteristicas(datos_raw, target_column=asset_config.TARGET)
        
        if datos_con_features is None or datos_con_features.empty:
            error_msg = "No se pudieron calcular las características"
            logger.error(f"[ERROR] {error_msg}")
            resumen_base['error'] = error_msg
            return resumen_base
        
        # Verificar que tenemos todas las features necesarias
        features_faltantes = [f for f in features if f not in datos_con_features.columns]
        if features_faltantes:
            error_msg = f"Features faltantes: {features_faltantes}"
            logger.error(f"[ERROR] {error_msg}")
            resumen_base['error'] = error_msg
            return resumen_base
        
        # Paso 6: Obtener precio actual y datos más recientes
        precio_actual = alpaca.obtener_ultimo_precio(ticker)
        if precio_actual is None:
            error_msg = "No se pudo obtener el precio actual"
            logger.error(f"[ERROR] {error_msg}")
            resumen_base['error'] = error_msg
            return resumen_base
        
        logger.info(f"[PRECIO] Precio actual de {ticker}: ${precio_actual:,.2f}")
        
        # Obtener la última fila de datos (más reciente)
        ultima_fila = datos_con_features.iloc[-1:].copy()
        fecha_actual = ultima_fila.index[0]
        
        logger.info(f"[DATA] Fecha de datos más recientes: {fecha_actual.date()}")
        
        # Paso 7: Aplicar filtros
        puede_operar, razon_filtro = aplicar_filtros(fecha_actual, datos_con_features, adx_threshold)
        
        logger.info(f"[FILTER] Resultado de filtros: {razon_filtro}")
        
        if not puede_operar:
            logger.info(f"[FILTER] 🚫 Trading bloqueado: {razon_filtro}")
            logger.info("[FILTER] No se ejecutará ninguna operación en este momento")
            resumen_base['exito'] = True
            resumen_base['precio_actual'] = precio_actual
            resumen_base['decision'] = f'TRADING BLOQUEADO: {razon_filtro}'
            return resumen_base  # No es un error, simplemente no operamos
        
        # Paso 8: Preparar datos para predicción
        X_prediccion = ultima_fila[features].copy()
        
        # Rellenar NaN si hay alguno
        if X_prediccion.isnull().any().any():
            logger.warning("[PREDICT] ⚠️ Valores NaN detectados, rellenando con 0")
            X_prediccion = X_prediccion.fillna(0)
        
        # Paso 9: Realizar predicción
        logger.info("[PREDICT] Realizando predicción con el modelo...")
        try:
            prediccion = modelo.predict(X_prediccion)[0]
            logger.info(f"[PREDICT] ✅ Predicción del modelo: {prediccion} ({'COMPRA' if prediccion == 1 else 'VENTA/MANTENER'})")
        except Exception as e:
            error_msg = f"Error realizando predicción: {str(e)}"
            logger.error(f"[PREDICT] ❌ {error_msg}")
            import traceback
            logger.error(traceback.format_exc())
            resumen_base['error'] = error_msg
            resumen_base['precio_actual'] = precio_actual
            return resumen_base
        
        # Paso 10: Verificar posición actual
        posiciones = alpaca.obtener_posiciones()
        posicion_actual = None
        
        if posiciones:
            # Buscar posición del ticker
            # Alpaca usa diferentes formatos: BTCUSD para trading, BTC/USD para datos
            # Intentar ambos formatos
            ticker_alpaca_trading = ticker.replace('-', '')  # BTCUSD
            ticker_alpaca_data = ticker.replace('-', '/')    # BTC/USD
            
            for pos in posiciones:
                symbol = pos['symbol']
                # Verificar ambos formatos posibles
                if symbol == ticker_alpaca_trading or symbol == ticker_alpaca_data or symbol == ticker:
                    posicion_actual = pos
                    break
        
        en_posicion = posicion_actual is not None
        
        if en_posicion:
            logger.info(f"[POSITION] Posición actual: {posicion_actual['qty']} unidades a ${posicion_actual['avg_entry_price']:,.2f}")
            logger.info(f"[POSITION] Valor de mercado: ${posicion_actual['market_value']:,.2f}")
            logger.info(f"[POSITION] P&L no realizado: ${posicion_actual['unrealized_pl']:,.2f} ({posicion_actual['unrealized_plpc']:.2%})")
            
            # ====================================================================
            # GESTIÓN DE POSICIONES ABIERTAS: Break-Even + Trailing Stop Loss
            # ====================================================================
            precio_entrada_promedio = float(posicion_actual['avg_entry_price'])
            cantidad_posicion = float(posicion_actual['qty'])
            
            # Calcular ROI flotante actual
            roi_flotante = (precio_actual - precio_entrada_promedio) / precio_entrada_promedio
            
            logger.info(f"[LIVE TRADE] ROI flotante actual: {roi_flotante*100:.2f}%")
            
            # Calcular TSL estándar basado en volatilidad (ATR) si está disponible
            tsl_estandar = None
            if 'ATR_14' in ultima_fila.columns and not pd.isna(ultima_fila['ATR_14'].iloc[0]):
                # Usar el TSL configurado en asset_config
                tsl_pct = asset_config.TRAILING_STOP_PCT
                # Calcular precio máximo desde entrada (simplificado: usar precio actual como máximo)
                precio_maximo_trade = max(precio_actual, precio_entrada_promedio)
                tsl_estandar = precio_maximo_trade * (1 - tsl_pct)
                logger.debug(f"[LIVE TRADE] TSL estándar calculado: ${tsl_estandar:.2f} (basado en {tsl_pct:.0%})")
            else:
                # Si no hay ATR, usar TSL fijo basado en precio de entrada
                tsl_pct = asset_config.TRAILING_STOP_PCT
                tsl_estandar = precio_entrada_promedio * (1 - tsl_pct)
                logger.debug(f"[LIVE TRADE] TSL estándar calculado (sin ATR): ${tsl_estandar:.2f}")
            
            # ====================================================================
            # LÓGICA DE BREAK-EVEN: Si ROI > 5%, mover Stop Loss a +1%
            # ====================================================================
            stop_loss_final = tsl_estandar
            break_even_activo = False
            
            if roi_flotante > 0.05:  # ROI > 5%
                break_even_stop = precio_entrada_promedio * 1.01  # Precio entrada + 1%
                # El Stop Loss nunca debe bajar: usar el máximo entre TSL estándar y Break-Even
                stop_loss_final = max(tsl_estandar, break_even_stop)
                break_even_activo = True
                
                logger.info(f"[LIVE TRADE] 🛡️ Break-Even activado! Stop Loss movido a +1%")
                logger.info(f"[LIVE TRADE]   → ROI actual: {roi_flotante*100:.2f}%")
                logger.info(f"[LIVE TRADE]   → Precio entrada: ${precio_entrada_promedio:.2f}")
                logger.info(f"[LIVE TRADE]   → Break-Even Stop: ${break_even_stop:.2f}")
                logger.info(f"[LIVE TRADE]   → TSL estándar: ${tsl_estandar:.2f}")
                logger.info(f"[LIVE TRADE]   → Stop Loss final: ${stop_loss_final:.2f} (max de ambos)")
            
            # Verificar si existe una orden de Stop Loss pendiente
            ordenes_pendientes = alpaca.obtener_ordenes_pendientes(ticker)
            orden_stop_loss_existente = None
            
            if ordenes_pendientes:
                # Buscar orden de Stop Loss (tipo 'stop' o 'stop_limit')
                for orden in ordenes_pendientes:
                    if orden['type'] in ['stop', 'stop_limit'] and orden['side'] == 'sell':
                        orden_stop_loss_existente = orden
                        break
            
            # Gestionar la orden de Stop Loss (el Stop Loss nunca debe bajar)
            if orden_stop_loss_existente:
                precio_stop_actual = orden_stop_loss_existente.get('stop_price')
                if precio_stop_actual is not None:
                    # El Stop Loss nunca debe bajar: usar el máximo entre el actual y el nuevo
                    stop_loss_final = max(stop_loss_final, precio_stop_actual)
                    logger.debug(f"[LIVE TRADE] Stop Loss actual: ${precio_stop_actual:.2f}, Stop Loss calculado: ${stop_loss_final:.2f}")
                
                # Solo actualizar si el nuevo Stop Loss es mayor que el actual
                if precio_stop_actual is not None and precio_stop_actual < stop_loss_final:
                    # Cancelar orden vieja y crear nueva
                    logger.info(f"[LIVE TRADE] Actualizando Stop Loss: ${precio_stop_actual:.2f} → ${stop_loss_final:.2f}")
                    if break_even_activo:
                        logger.info(f"[LIVE TRADE] Razón: Break-Even activado (ROI > 5%)")
                    else:
                        logger.info(f"[LIVE TRADE] Razón: TSL estándar subió")
                    
                    alpaca.cancelar_orden(orden_stop_loss_existente['order_id'])
                    
                    # Crear nueva orden de Stop Loss
                    nueva_orden = alpaca.crear_orden_stop_loss(ticker, cantidad_posicion, stop_loss_final)
                    if nueva_orden:
                        logger.info(f"[LIVE TRADE] ✅ Nueva orden Stop Loss creada a ${stop_loss_final:.2f}")
                    else:
                        logger.error(f"[LIVE TRADE] ❌ Error creando nueva orden Stop Loss")
                else:
                    logger.debug(f"[LIVE TRADE] Stop Loss actual ya está en nivel correcto: ${precio_stop_actual:.2f} (no se actualiza)")
            else:
                # No hay orden de Stop Loss, crear una nueva
                logger.info(f"[LIVE TRADE] Creando orden Stop Loss inicial a ${stop_loss_final:.2f}")
                if break_even_activo:
                    logger.info(f"[LIVE TRADE] Tipo: Break-Even (ROI > 5%)")
                else:
                    logger.info(f"[LIVE TRADE] Tipo: TSL estándar")
                
                nueva_orden = alpaca.crear_orden_stop_loss(ticker, cantidad_posicion, stop_loss_final)
                if nueva_orden:
                    logger.info(f"[LIVE TRADE] ✅ Orden Stop Loss creada exitosamente")
                else:
                    logger.error(f"[LIVE TRADE] ❌ Error creando orden Stop Loss")
        else:
            logger.info("[POSITION] No hay posición abierta")
        
        # Paso 11: Ejecutar trades según predicción
        if prediccion == 1 and not en_posicion:
            # Señal de compra y no estamos en posición
            logger.info("[TRADE] 🟢 Señal de COMPRA detectada")
            logger.info("[TRADE] Ejecutando orden de compra...")
            
            # Calcular cantidad a comprar (usar 95% del efectivo disponible para dejar margen)
            if info_cuenta:
                # Obtener efectivo disponible (cash) - NO usar buying_power (margen)
                efectivo_disponible = float(info_cuenta['cash'])
                monto_inversion = efectivo_disponible * 0.95  # Usar 95% del efectivo (5% de colchón)
                cantidad_activo = monto_inversion / precio_actual
                
                # Redondear cantidad a 8 decimales para criptomonedas (precisión de Alpaca)
                # Para acciones, Alpaca manejará el redondeo automáticamente
                cantidad_activo = round(cantidad_activo, 8)
                
                # Validar que la cantidad sea mayor a 0
                if cantidad_activo <= 0:
                    logger.error(f"[TRADE] ❌ Cantidad calculada inválida: {cantidad_activo}")
                    logger.error(f"[TRADE] Efectivo disponible: ${efectivo_disponible:,.2f}, Precio: ${precio_actual:,.2f}")
                    resumen_base['error'] = "Cantidad calculada inválida"
                    resumen_base['precio_actual'] = precio_actual
                    resumen_base['prediccion'] = prediccion
                    return resumen_base
                
                logger.info(f"[TRADE] Efectivo disponible (cash): ${efectivo_disponible:,.2f}")
                logger.info(f"[TRADE] Monto a invertir (95% del cash): ${monto_inversion:,.2f}")
                logger.info(f"[TRADE] Cantidad a comprar: {cantidad_activo:.8f} {ticker}")
                logger.info(f"[TRADE] Precio estimado: ${precio_actual:,.2f}")
                
                # Ejecutar orden de compra
                resultado = alpaca.enviar_orden_mercado(ticker, cantidad_activo, 'buy')
                
                if resultado is not None:
                    logger.info("[TRADE] ✅ Orden de compra ejecutada exitosamente")
                    enviar_mensaje_telegram(
                        f"🟢 *BZ Alpha - Orden de Compra Ejecutada*\n\n"
                        f"📊 *Activo:* {ticker}\n"
                        f"💰 *Cantidad:* {cantidad_activo:.8f}\n"
                        f"💵 *Precio:* ${precio_actual:,.2f}\n"
                        f"📈 *ADX:* {ultima_fila['ADX_14'].iloc[0]:.2f} (umbral: {adx_threshold})\n"
                        f"🤖 *Predicción:* COMPRA (1)\n"
                        f"✅ *Estado:* Ejecutada"
                    )
                else:
                    error_msg = "Error ejecutando orden de compra"
                    logger.error(f"[TRADE] ❌ {error_msg}")
                    resumen_base['error'] = error_msg
                    resumen_base['precio_actual'] = precio_actual
                    resumen_base['prediccion'] = prediccion
                    resumen_base['adx'] = ultima_fila['ADX_14'].iloc[0] if 'ADX_14' in ultima_fila.columns else None
                    resumen_base['adx_threshold'] = adx_threshold
                    return resumen_base
            else:
                error_msg = "No se pudo obtener información de cuenta para calcular cantidad"
                logger.error(f"[TRADE] ❌ {error_msg}")
                resumen_base['error'] = error_msg
                resumen_base['precio_actual'] = precio_actual
                resumen_base['prediccion'] = prediccion
                return resumen_base
                
        elif prediccion == 0 and en_posicion:
            # Señal de venta y estamos en posición
            logger.info("[TRADE] 🔴 Señal de VENTA detectada")
            logger.info("[TRADE] Ejecutando orden de venta...")
            
            cantidad_venta = float(posicion_actual['qty'])
            logger.info(f"[TRADE] Cantidad a vender: {cantidad_venta:.8f} {ticker}")
            
            # Ejecutar orden de venta
            resultado = alpaca.enviar_orden_mercado(ticker, cantidad_venta, 'sell')
            
            if resultado is not None:
                logger.info("[TRADE] ✅ Orden de venta ejecutada exitosamente")
                pnl = posicion_actual['unrealized_pl']
                pnl_pct = posicion_actual['unrealized_plpc']
                
                enviar_mensaje_telegram(
                    f"🔴 *BZ Alpha - Orden de Venta Ejecutada*\n\n"
                    f"📊 *Activo:* {ticker}\n"
                    f"💰 *Cantidad:* {cantidad_venta:.8f}\n"
                    f"💵 *Precio:* ${precio_actual:,.2f}\n"
                    f"📈 *ADX:* {ultima_fila['ADX_14'].iloc[0]:.2f}\n"
                    f"🤖 *Predicción:* VENTA (0)\n"
                    f"💹 *P&L:* ${pnl:,.2f} ({pnl_pct:.2%})\n"
                    f"✅ *Estado:* Ejecutada"
                )
            else:
                error_msg = "Error ejecutando orden de venta"
                logger.error(f"[TRADE] ❌ {error_msg}")
                resumen_base['error'] = error_msg
                resumen_base['precio_actual'] = precio_actual
                resumen_base['prediccion'] = prediccion
                resumen_base['en_posicion'] = en_posicion
                resumen_base['adx'] = ultima_fila['ADX_14'].iloc[0] if 'ADX_14' in ultima_fila.columns else None
                resumen_base['adx_threshold'] = adx_threshold
                return resumen_base
                
        else:
            # No hay acción necesaria
            if prediccion == 1 and en_posicion:
                logger.info("[TRADE] ℹ️ Señal de COMPRA pero ya estamos en posición - No acción")
            elif prediccion == 0 and not en_posicion:
                logger.info("[TRADE] ℹ️ Señal de VENTA pero no hay posición - No acción")
        
        logger.info("=" * 80)
        logger.info("✅ EJECUCIÓN DE TRADING EN VIVO COMPLETADA")
        logger.info("=" * 80)
        
        # Preparar información para resumen diario
        resumen = {
            'exito': True,
            'ticker': ticker,
            'precio_actual': precio_actual,
            'prediccion': prediccion,
            'en_posicion': en_posicion,
            'adx': ultima_fila['ADX_14'].iloc[0] if 'ADX_14' in ultima_fila.columns else None,
            'adx_threshold': adx_threshold,
            'decision': None,
            'error': None
        }
        
        # Determinar decisión tomada
        if prediccion == 1 and not en_posicion:
            resumen['decision'] = 'COMPRA EJECUTADA'
        elif prediccion == 0 and en_posicion:
            resumen['decision'] = 'VENTA EJECUTADA'
        elif prediccion == 1 and en_posicion:
            resumen['decision'] = 'MANTENER POSICIÓN (ya en posición)'
        elif prediccion == 0 and not en_posicion:
            resumen['decision'] = 'MANTENER EFECTIVO (sin posición)'
        else:
            resumen['decision'] = 'SIN ACCIÓN'
        
        return resumen
        
    except Exception as e:
        # Capturar cualquier error no manejado
        error_msg = f"Error crítico en ejecutar_trading_vivo: {str(e)}"
        logger.error(f"[ERROR] ❌ {error_msg}")
        import traceback
        logger.error(traceback.format_exc())
        resumen_base['error'] = error_msg
        return resumen_base


def enviar_resumen_diario(resumen: Dict[str, Any]) -> None:
    """
    Envía un resumen diario por Telegram con la información de la ejecución.
    
    Args:
        resumen: Diccionario con información del resumen de la ejecución
    """
    try:
        ticker = resumen.get('ticker', 'N/A')
        precio = resumen.get('precio_actual', 0)
        prediccion = resumen.get('prediccion', -1)
        decision = resumen.get('decision', 'N/A')
        adx = resumen.get('adx')
        adx_threshold = resumen.get('adx_threshold', 20)
        en_posicion = resumen.get('en_posicion', False)
        
        # Emoji según la decisión
        if 'COMPRA' in decision:
            emoji = "🟢"
        elif 'VENTA' in decision:
            emoji = "🔴"
        elif 'MANTENER' in decision:
            emoji = "⚪"
        else:
            emoji = "ℹ️"
        
        # Formatear ADX
        adx_texto = f"{adx:.2f} (umbral: {adx_threshold})" if adx is not None else "N/A"
        
        # Formatear predicción
        prediccion_texto = "COMPRA (1)" if prediccion == 1 else "VENTA/MANTENER (0)"
        
        mensaje = f"""
{emoji} *BZ Alpha - Resumen Diario*

📊 *Activo:* {ticker}
💵 *Precio Actual:* ${precio:,.2f}
📈 *ADX:* {adx_texto}
🤖 *Predicción:* {prediccion_texto}
📋 *Decisión:* {decision}
{'✅ *Estado:* En Posición' if en_posicion else '⚪ *Estado:* Sin Posición'}

⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
        """.strip()
        
        enviar_mensaje_telegram(mensaje, silencioso=False)
        
    except Exception as e:
        logger.error(f"[TELEGRAM] Error enviando resumen diario: {str(e)}")


def ejecutar_modo_bucle(asset_name: str, strategy_name: str, paper: bool, telegram_configurado: bool) -> None:
    """
    Ejecuta el bot en modo bucle 24/7.
    
    El bot ejecutará la lógica de trading una vez al día a las 00:05 UTC.
    
    Args:
        asset_name: Nombre del activo
        strategy_name: Nombre de la estrategia
        paper: Si es True, usa paper trading
        telegram_configurado: Si Telegram está configurado
    """
    logger.info("=" * 80)
    logger.info("🔄 MODO BUCLE ACTIVADO - Bot ejecutándose 24/7")
    logger.info("=" * 80)
    logger.info(f"[BUCLE] El bot ejecutará la lógica de trading una vez al día a las 00:05 UTC")
    logger.info(f"[BUCLE] Presiona Ctrl+C para detener el bot")
    logger.info("=" * 80)
    
    def ejecutar_iteracion():
        """Función que se ejecuta en cada iteración del bucle"""
        try:
            logger.info("\n" + "=" * 80)
            logger.info(f"[BUCLE] Ejecutando iteración - {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
            logger.info("=" * 80)
            
            resultado = ejecutar_trading_vivo(
                asset_name=asset_name,
                strategy_name=strategy_name,
                paper=paper
            )
            
            if resultado and resultado.get('exito'):
                logger.info("[BUCLE] ✅ Iteración completada exitosamente")
                # Enviar resumen diario
                if telegram_configurado:
                    enviar_resumen_diario(resultado)
            else:
                logger.error("[BUCLE] ❌ Iteración falló")
                # Enviar notificación de error
                if telegram_configurado:
                    error_msg = resultado.get('error', 'Error desconocido') if resultado else 'Error desconocido'
                    enviar_mensaje_telegram(
                        f"🚨 *BZ Alpha - Error en Iteración*\n\n"
                        f"📊 *Activo:* {asset_name}\n"
                        f"❌ *Error:* {error_msg}\n"
                        f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                    )
                    
        except Exception as e:
            logger.error(f"[BUCLE] ❌ Error crítico en iteración: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            
            # Enviar notificación de error crítico
            if telegram_configurado:
                enviar_mensaje_telegram(
                    f"🚨 *BZ Alpha - Error Crítico*\n\n"
                    f"📊 *Activo:* {asset_name}\n"
                    f"❌ *Error:* {str(e)[:200]}\n"
                    f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
                    f"⚠️ El bot continuará ejecutándose en el próximo ciclo."
                )
    
    # Programar ejecución diaria a las 00:05 UTC
    if SCHEDULE_AVAILABLE:
        # Usar schedule si está disponible
        schedule.every().day.at("00:05").do(ejecutar_iteracion)
        logger.info("[BUCLE] Programación configurada: 00:05 UTC diario (usando schedule)")
        
        # Ejecutar inmediatamente la primera vez (opcional, comentar si no se desea)
        logger.info("[BUCLE] Ejecutando primera iteración inmediatamente...")
        ejecutar_iteracion()
        
        # Bucle principal
        logger.info("[BUCLE] Entrando en bucle de espera...")
        while True:
            schedule.run_pending()
            time.sleep(60)  # Verificar cada minuto
    else:
        # Fallback: cálculo manual de tiempo
        logger.warning("[BUCLE] ⚠️ Librería 'schedule' no disponible, usando cálculo manual")
        logger.warning("[BUCLE] Instale con: pip install schedule")
        logger.info("[BUCLE] Ejecutando primera iteración inmediatamente...")
        ejecutar_iteracion()
        
        # Bucle manual
        logger.info("[BUCLE] Entrando en bucle de espera (verificación cada hora)...")
        while True:
            try:
                # Obtener hora actual en UTC
                ahora_utc = datetime.utcnow()
                hora_actual = ahora_utc.hour
                minuto_actual = ahora_utc.minute
                
                # Verificar si es 00:05 UTC
                if hora_actual == 0 and minuto_actual == 5:
                    ejecutar_iteracion()
                    # Esperar 1 hora para evitar ejecuciones múltiples
                    time.sleep(3600)
                else:
                    # Esperar 1 minuto antes de verificar de nuevo
                    time.sleep(60)
                    
            except KeyboardInterrupt:
                logger.info("\n[BUCLE] Deteniendo bot por interrupción del usuario...")
                if telegram_configurado:
                    enviar_mensaje_telegram(
                        f"🛑 *BZ Alpha - Bot Detenido*\n\n"
                        f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
                        f"El bot ha sido detenido manualmente."
                    )
                break
            except Exception as e:
                logger.error(f"[BUCLE] Error en bucle: {str(e)}")
                time.sleep(60)  # Esperar antes de reintentar


def main():
    """
    Punto de entrada principal del script de trading en vivo.
    """
    parser = argparse.ArgumentParser(
        description='BZ Alpha - Script de Trading en Vivo (Live Trading)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  # Ejecutar trading en vivo para BTC (paper trading)
  python run_bot.py --asset btc_usd
  
  # Ejecutar con activo y estrategia personalizada
  python run_bot.py --asset eth_usd --strategy eth_swing_v1
  
  # Ejecutar en cuenta real (¡CUIDADO!)
  python run_bot.py --asset btc_usd --live
        """
    )
    
    parser.add_argument(
        '--asset',
        type=str,
        default='btc_usd',
        help='Nombre del activo a operar (default: btc_usd). Debe existir config/assets/<asset>.py'
    )
    
    parser.add_argument(
        '--strategy',
        type=str,
        default='btc_swing_v1',
        help='Nombre de la estrategia a utilizar (default: btc_swing_v1). Debe existir src/strategies/<strategy>/'
    )
    
    parser.add_argument(
        '--live',
        action='store_true',
        help='Usar cuenta REAL en lugar de paper trading (¡CUIDADO! Usa dinero real)'
    )
    
    parser.add_argument(
        '--loop',
        action='store_true',
        help='Ejecutar en modo bucle 24/7. El bot ejecutará la lógica de trading una vez al día a las 00:05 UTC'
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("  BZ ALPHA - Sistema de Trading en Vivo")
    print("=" * 80)
    print()
    print("  🤖 Iniciando ejecución de trading en vivo...")
    print()
    print("  ⚙️  Configuración:")
    print(f"     - Activo: {args.asset}")
    print(f"     - Estrategia: {args.strategy}")
    print(f"     - Modo: {'CUENTA REAL ⚠️' if args.live else 'Paper Trading'}")
    print(f"     - Bucle: {'SÍ (24/7)' if args.loop else 'NO (una ejecución)'}")
    print()
    print("  📊 El bot ejecutará una iteración de trading:")
    print("     1. Cargará el modelo más reciente")
    print("     2. Obtendrá datos de Alpaca")
    print("     3. Aplicará filtros (Domingo, ADX)")
    print("     4. Realizará predicción")
    print("     5. Ejecutará trades según las señales")
    if args.loop:
        print()
        print("  🔄 Modo Bucle activado:")
        print("     - El bot se ejecutará una vez al día a las 00:05 UTC")
        print("     - Presiona Ctrl+C para detener el bot")
    print()
    print("=" * 80)
    print()
    
    # Verificar configuración de Telegram
    telegram_configurado = verificar_configuracion_telegram()
    if not telegram_configurado:
        logger.warning("[TELEGRAM] ⚠️ Telegram no configurado. Las notificaciones no se enviarán.")
        logger.warning("[TELEGRAM] Configure TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID en .env")
    
    # Enviar notificación de inicio
    if telegram_configurado:
        modo_texto = "CUENTA REAL ⚠️" if args.live else "Paper Trading"
        bucle_texto = "SÍ (24/7)" if args.loop else "NO"
        enviar_mensaje_telegram(
            f"🚀 *BZ Alpha - Bot Iniciado*\n\n"
            f"📊 *Activo:* {args.asset}\n"
            f"⚙️ *Estrategia:* {args.strategy}\n"
            f"💼 *Modo:* {modo_texto}\n"
            f"🔄 *Bucle:* {bucle_texto}\n"
            f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )
    
    # Bucle Principal
    try:
        if args.loop:
            # Modo bucle: ejecutar una vez al día a las 00:05 UTC
            logger.info("🔄 Iniciando modo BUCLE (24/7)...")
            ejecutar_modo_bucle(
                asset_name=args.asset,
                strategy_name=args.strategy,
                paper=not args.live,
                telegram_configurado=telegram_configurado
            )
        else:
            # Modo ejecución única
            logger.info("▶️ Ejecutando modo ÚNICO (una ejecución)...")
            resultado = ejecutar_trading_vivo(
                asset_name=args.asset,
                strategy_name=args.strategy,
                paper=not args.live
            )
            
            if resultado and resultado.get('exito'):
                logger.info("✅ Ejecución completada exitosamente")
                # Enviar resumen diario
                if telegram_configurado:
                    enviar_resumen_diario(resultado)
                sys.exit(0)
            else:
                logger.error("❌ Ejecución falló")
                # Enviar notificación de error
                if telegram_configurado and resultado:
                    enviar_mensaje_telegram(
                        f"🚨 *BZ Alpha - Error en Ejecución*\n\n"
                        f"📊 *Activo:* {resultado.get('ticker', args.asset)}\n"
                        f"❌ *Error:* {resultado.get('error', 'Error desconocido')}\n"
                        f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                    )
                sys.exit(1)
        
    except KeyboardInterrupt:
        logger.info("\n🛑 Bot detenido por el usuario.")
        if telegram_configurado:
            enviar_mensaje_telegram(
                f"🛑 *BZ Alpha - Bot Detenido*\n\n"
                f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
                f"El bot ha sido detenido manualmente por el usuario."
            )
        sys.exit(0)
    except Exception as exc:
        logger.critical(f"❌ Error crítico no manejado: {exc}", exc_info=True)
        if telegram_configurado:
            enviar_mensaje_telegram(
                f"🚨 *BZ Alpha - Crash Crítico*\n\n"
                f"📊 *Activo:* {args.asset}\n"
                f"❌ *Error:* {str(exc)[:200]}\n"
                f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
                f"⚠️ El bot ha fallado críticamente y requiere intervención manual."
            )
        sys.exit(1)


if __name__ == "__main__":
    main()
