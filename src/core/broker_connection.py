"""
BZ Alpha - Conexión con Broker (Alpaca)
Módulo para manejar toda la comunicación con la API de Alpaca Markets.

Este módulo proporciona una interfaz robusta y segura para:
- Conectarse a Alpaca en modo paper trading
- Obtener precios actuales del mercado
- Ejecutar órdenes de compra/venta
- Consultar el estado de la cuenta
- Gestionar posiciones abiertas

IMPORTANTE: Este módulo usa la librería moderna alpaca-py (no alpaca-trade-api obsoleta)
"""

import os
import time
import math
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()


class AlpacaConnection:
    """
    Clase para manejar la conexión y operaciones con Alpaca Markets.
    
    Esta clase proporciona métodos para interactuar con la API de Alpaca
    en modo paper trading, incluyendo obtención de precios, ejecución de órdenes,
    y consulta del estado de la cuenta.
    
    Usa la librería moderna alpaca-py para compatibilidad con las APIs actuales.
    """
    
    def __init__(self, paper: bool = True):
        """
        Inicializa la conexión con Alpaca Markets.
        
        Args:
            paper: Si es True, usa paper trading. Si es False, usa cuenta real.
                   Por defecto es True por seguridad.
        """
        self.paper = paper
        self.trading_client = None
        self.crypto_data_client = None
        self.stock_data_client = None
        self.conectado = False
        
        logger.info("[ALPACA] Inicializando conexión con Alpaca Markets (alpaca-py)...")
        logger.info(f"[ALPACA] Modo: {'Paper Trading' if paper else 'CUENTA REAL'}")
        
        # Intentar establecer conexión
        self._conectar()
    
    def _conectar(self) -> bool:
        """
        Establece la conexión con la API de Alpaca.
        
        Returns:
            True si la conexión fue exitosa, False en caso contrario
        """
        try:
            # Leer credenciales desde variables de entorno
            api_key = os.getenv('APCA_API_KEY_ID')
            api_secret = os.getenv('APCA_API_SECRET_KEY')
            
            # Validar que las credenciales existen
            if not api_key or not api_secret:
                logger.error("[ALPACA] ❌ Credenciales de Alpaca no configuradas")
                logger.error("[ALPACA] Configure las siguientes variables de entorno:")
                logger.error("[ALPACA]   - APCA_API_KEY_ID")
                logger.error("[ALPACA]   - APCA_API_SECRET_KEY")
                logger.error("[ALPACA] Visite: https://alpaca.markets para obtener credenciales")
                return False
            
            # Importar librerías de Alpaca (alpaca-py)
            try:
                from alpaca.trading.client import TradingClient
                from alpaca.data.historical import CryptoHistoricalDataClient, StockHistoricalDataClient
            except ImportError as e:
                logger.error("[ALPACA] ❌ La librería 'alpaca-py' no está instalada")
                logger.error(f"[ALPACA] Error: {str(e)}")
                logger.error("[ALPACA] Ejecute: pip install alpaca-py")
                return False
            
            # Crear cliente de trading
            # En alpaca-py, paper=True/False controla automáticamente el endpoint
            self.trading_client = TradingClient(
                api_key=api_key,
                secret_key=api_secret,
                paper=self.paper
            )
            
            # Crear clientes de datos históricos para crypto y stocks
            # El cliente de datos no necesita el parámetro paper
            self.crypto_data_client = CryptoHistoricalDataClient()
            self.stock_data_client = StockHistoricalDataClient(api_key=api_key, secret_key=api_secret)
            
            # Verificar que la conexión funciona obteniendo información de la cuenta
            cuenta = self.trading_client.get_account()
            
            # Si llegamos aquí, la conexión fue exitosa
            self.conectado = True
            logger.info("[ALPACA] ✅ Conexión establecida exitosamente")
            
            if not self.paper:
                logger.warning("[ALPACA] ⚠️ ATENCIÓN: Conectado a cuenta REAL")
            
            return True
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error estableciendo conexión: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            self.conectado = False
            return False
    
    def esta_conectado(self) -> bool:
        """
        Verifica si la conexión con Alpaca está activa.
        
        Returns:
            True si está conectado, False en caso contrario
        """
        return self.conectado and self.trading_client is not None
    
    def _es_crypto(self, ticker: str) -> bool:
        """
        Detecta si un símbolo es de criptomoneda o de acción.
        
        Lógica de detección:
        - Si contiene '/' (ej: BTC/USD) -> Crypto
        - Si contiene '-' (ej: BTC-USD, ETH-USD) -> Crypto
        - Si NO contiene '/' ni '-' (ej: AAPL, TSLA) -> Stock
        
        Args:
            ticker: Símbolo del activo
        
        Returns:
            True si es crypto, False si es stock
        """
        return '/' in ticker or '-' in ticker
    
    def _normalizar_simbolo_crypto(self, ticker: str) -> str:
        """
        Normaliza el símbolo de crypto al formato de Alpaca.
        
        Convierte "ADA-USD" -> "ADA/USD" para órdenes de Alpaca.
        Si ya tiene "/", lo mantiene. Si tiene "-", lo convierte a "/".
        
        Args:
            ticker: Símbolo del activo (ej: 'ADA-USD', 'BTC/USD')
        
        Returns:
            Símbolo normalizado (ej: 'ADA/USD')
        """
        if '/' in ticker:
            return ticker
        elif '-' in ticker:
            return ticker.replace('-', '/')
        else:
            return ticker
    
    def _sanitizar_cantidad_crypto(self, cantidad: float, es_venta: bool = False) -> float:
        """
        Sanitiza la cantidad de crypto para evitar errores de precisión decimal.
        
        Para crypto:
        - Redondea hacia abajo a 4 decimales máximo
        - Si es venta, multiplica por 0.995 (99.5%) para evitar errores de "insufficient balance"
          por fees/redondeo y dejar un margen de seguridad
        
        Args:
            cantidad: Cantidad original
            es_venta: True si es una orden de venta, False si es compra
        
        Returns:
            Cantidad sanitizada
        """
        # Redondear hacia abajo a 4 decimales (precisión típica de crypto en Alpaca)
        cantidad_sanitizada = math.floor(cantidad * 10000) / 10000
        
        # Si es venta, aplicar factor de seguridad 0.995 para evitar "insufficient balance"
        if es_venta:
            cantidad_sanitizada = cantidad_sanitizada * 0.995
            # Redondear nuevamente después de aplicar el factor
            cantidad_sanitizada = math.floor(cantidad_sanitizada * 10000) / 10000
        
        return cantidad_sanitizada
    
    def obtener_simbolo_alpaca(self, base_symbol: str) -> Optional[str]:
        """
        Resolución inteligente de símbolos (Smart Symbol Resolution).
        
        Extrae el ticker base y prueba múltiples variantes contra la API de Alpaca
        para encontrar el símbolo exacto que espera la API. Esto resuelve problemas
        de formato de símbolos (ej: ADA-USD vs ADA/USD vs ADAUSD).
        
        Para cryptos, prueba en orden de prioridad: BASE/USD (formato Alpaca), BASEUSD, BASE-USD
        Para stocks, prueba el símbolo directamente en mayúsculas.
        
        Args:
            base_symbol: Símbolo base en cualquier formato (ej: 'ADA', 'ADA-USD', 'ADA/USD', 'AAPL')
        
        Returns:
            El símbolo exacto que devuelve la API de Alpaca si el activo existe y es tradeable,
            o None si no se encuentra o no es tradeable
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            # Detectar si es crypto o stock
            es_crypto = self._es_crypto(base_symbol)
            
            if es_crypto:
                # Para cryptos: extraer ticker base y probar variantes
                # Ejemplos: 'ADA-USD' -> 'ADA', 'ADA/USD' -> 'ADA', 'ADA_USD' -> 'ADA', 'ADAUSD' -> 'ADA'
                ticker_base = base_symbol.upper()
                
                # Remover separadores y sufijo USD para obtener el ticker base
                # Soporta: ADA-USD, ADA/USD, ADA_USD, ADAUSD
                ticker_base = ticker_base.replace('-', '').replace('/', '').replace('_', '')
                if ticker_base.endswith('USD'):
                    ticker_base = ticker_base[:-3]  # Remover 'USD' del final
                
                logger.debug(f"[ALPACA] Resolviendo símbolo crypto para base: {ticker_base} (original: {base_symbol})")
                
                # CRÍTICO: Para Alpaca, el formato de Crypto es BASE/USD (con barra inclinada)
                # Probar variantes en orden de prioridad (formato Alpaca primero)
                variantes = [
                    f"{ticker_base}/USD",  # ADA/USD (formato Alpaca - PRIORIDAD MÁXIMA)
                    f"{ticker_base}USD",   # ADAUSD (formato compacto)
                    f"{ticker_base}-USD"   # ADA-USD (formato Yahoo/Yfinance)
                ]
            else:
                # Para stocks: probar el símbolo directamente en mayúsculas
                variantes = [base_symbol.upper()]
                logger.debug(f"[ALPACA] Resolviendo símbolo stock: {base_symbol}")
            
            activos_no_tradeable = []
            errores_por_variante = []
            
            for variante in variantes:
                try:
                    # Intentar obtener el activo desde Alpaca
                    asset = self.trading_client.get_asset(variante)
                    
                    # Verificar si el activo es tradeable
                    if asset.tradable:
                        logger.debug(f"[ALPACA] ✅ Símbolo resuelto: {variante} -> {asset.symbol} (tradeable)")
                        return asset.symbol  # Retornar el símbolo exacto de la API
                    else:
                        # Activo existe pero no es tradeable
                        activos_no_tradeable.append(variante)
                        logger.debug(f"[ALPACA] ⚠️ Símbolo {variante} existe pero no es tradeable")
                        continue
                except Exception as e:
                    # Si el activo no existe, continuar con la siguiente variante
                    error_msg = str(e)
                    errores_por_variante.append(f"{variante}: {error_msg}")
                    logger.debug(f"[ALPACA] Variante {variante} no encontrada: {error_msg}")
                    continue
            
            # Si ninguna variante funcionó, generar mensaje descriptivo
            if activos_no_tradeable:
                # Hay activos que existen pero no son tradeable
                logger.warning(f"[ALPACA] ⚠️ Activo encontrado pero no es tradeable: {activos_no_tradeable}")
                if es_crypto and self.paper:
                    logger.warning("[ALPACA] 💡 SUGERENCIA: Verifica que tu cuenta de Paper Trading tenga permisos de Crypto habilitados")
                    logger.warning("[ALPACA] 💡 Algunas cryptos pueden no estar disponibles en Paper Trading")
                return None
            else:
                # Ninguna variante fue encontrada
                logger.warning(f"[ALPACA] ⚠️ No se pudo resolver símbolo para {base_symbol}")
                logger.warning(f"[ALPACA] Variantes probadas: {variantes}")
                if es_crypto:
                    logger.warning(f"[ALPACA] 💡 Verifica que el activo {base_symbol} esté disponible en Alpaca")
                    if self.paper:
                        logger.warning("[ALPACA] 💡 SUGERENCIA: Algunas cryptos pueden no estar disponibles en Paper Trading")
                return None
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error en obtener_simbolo_alpaca para {base_symbol}: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def obtener_ultimo_precio(self, ticker: str) -> Optional[float]:
        """
        Obtiene el precio más reciente para un ticker (crypto o stock).
        
        Detecta automáticamente el tipo de activo y usa el cliente apropiado:
        - Crypto (BTC/USD, ETH/USD): CryptoHistoricalDataClient
        - Stocks (AAPL, TSLA): StockHistoricalDataClient
        
        Si Alpaca falla o no encuentra datos, usa yfinance como fallback automático.
        
        Args:
            ticker: Símbolo del activo (ej: 'BTC/USD', 'ETH/USD', 'AAPL', 'TSLA')
        
        Returns:
            Precio actual como float, o None si hay error
        """
        precio_alpaca = None
        
        try:
            logger.debug(f"[PRECIO] Obteniendo precio actual de {ticker} desde Alpaca...")
            
            # Detectar tipo de activo
            es_crypto = self._es_crypto(ticker)
            
            if es_crypto:
                # Procesar crypto
                from alpaca.data.requests import CryptoLatestBarRequest
                
                # Convertir ticker al formato de Alpaca (BTC-USD -> BTC/USD)
                # Si ya tiene /, mantenerlo; si tiene -, convertirlo
                if '/' in ticker:
                    ticker_alpaca = ticker
                else:
                    ticker_alpaca = ticker.replace('-', '/')
                
                # Crear request para obtener la última barra
                request_params = CryptoLatestBarRequest(symbol_or_symbols=ticker_alpaca)
                
                # Obtener la última barra
                latest_bars = self.crypto_data_client.get_crypto_latest_bar(request_params)
                
                # Extraer el precio de cierre de la barra
                if ticker_alpaca in latest_bars:
                    bar = latest_bars[ticker_alpaca]
                    precio_alpaca = float(bar.close)
                    logger.debug(f"[PRECIO] Precio actual de {ticker}: ${precio_alpaca:,.2f}")
                    return precio_alpaca
                else:
                    logger.warning(f"[PRECIO] ⚠️ Alpaca no encontró datos para {ticker} (símbolo: {ticker_alpaca})")
            else:
                # Procesar stock
                from alpaca.data.requests import StockLatestBarRequest
                
                # Para stocks, el símbolo se usa directamente (AAPL, TSLA, etc.)
                ticker_alpaca = ticker.upper()
                
                # Crear request para obtener la última barra
                request_params = StockLatestBarRequest(symbol_or_symbols=ticker_alpaca)
                
                # Obtener la última barra
                latest_bars = self.stock_data_client.get_stock_latest_bar(request_params)
                
                # Extraer el precio de cierre de la barra
                if ticker_alpaca in latest_bars:
                    bar = latest_bars[ticker_alpaca]
                    precio_alpaca = float(bar.close)
                    logger.debug(f"[PRECIO] Precio actual de {ticker}: ${precio_alpaca:,.2f}")
                    return precio_alpaca
                else:
                    logger.warning(f"[PRECIO] ⚠️ Alpaca no encontró datos para {ticker}")
            
        except Exception as e:
            # Si falla Alpaca con excepción, registrar y continuar con fallback
            logger.warning(f"[PRECIO] ⚠️ Error con Alpaca: {str(e)}")
        
        # FALLBACK: Si Alpaca falló o no encontró datos, usar yfinance
        if precio_alpaca is None or precio_alpaca == 0:
            logger.debug(f"[PRECIO] Intentando fallback con yfinance para {ticker}...")
            
            try:
                import yfinance as yf
                
                # Intentar múltiples formatos de ticker para yfinance
                ticker_variantes = [ticker]
                
                # Para crypto, agregar variantes comunes
                if self._es_crypto(ticker):
                    # BNB-USD -> BNB-USD (original), BNBUSD, BNB/USD
                    if '-' in ticker:
                        ticker_variantes.append(ticker.replace('-', ''))  # BNBUSD
                        ticker_variantes.append(ticker.replace('-', '/'))  # BNB/USD
                    elif '/' in ticker:
                        ticker_variantes.append(ticker.replace('/', '-'))  # BNB-USD
                        ticker_variantes.append(ticker.replace('/', ''))   # BNBUSD
                
                precio_yf = None
                
                for ticker_variant in ticker_variantes:
                    try:
                        ticker_obj = yf.Ticker(ticker_variant)
                        
                        # Intentar obtener precio usando fast_info (más rápido y directo)
                        try:
                            fast_info = ticker_obj.fast_info
                            if hasattr(fast_info, 'last_price') and fast_info.last_price:
                                precio_yf = float(fast_info.last_price)
                                logger.debug(f"[PRECIO] Precio obtenido de yfinance (fast_info) para {ticker_variant}: ${precio_yf:,.2f}")
                                return precio_yf
                        except (AttributeError, KeyError, TypeError):
                            pass
                        
                        # Si fast_info falla, intentar con history
                        datos = ticker_obj.history(period='1d', interval='1m')
                        
                        if datos.empty:
                            # Si no hay datos de 1m, intentar con datos diarios
                            logger.debug(f"[PRECIO] Sin datos intradiarios para {ticker_variant}, intentando datos diarios...")
                            datos = ticker_obj.history(period='5d')
                        
                        if not datos.empty:
                            precio_yf = float(datos['Close'].iloc[-1])
                            logger.debug(f"[PRECIO] Precio actual de {ticker} (yfinance, formato {ticker_variant}): ${precio_yf:,.2f}")
                            return precio_yf
                    
                    except Exception as e_variant:
                        logger.debug(f"[PRECIO] Variante {ticker_variant} falló: {str(e_variant)}")
                        continue
                
                if precio_yf is None:
                    logger.error(f"[PRECIO] ❌ No se pudieron obtener datos para {ticker} desde yfinance con ninguna variante")
                    return None
                
            except Exception as e2:
                logger.error(f"[PRECIO] ❌ Error obteniendo precio de {ticker} desde yfinance: {str(e2)}")
                import traceback
                logger.debug(traceback.format_exc())
                return None
        
        return precio_alpaca
    
    def obtener_informacion_cuenta(self) -> Optional[Dict[str, Any]]:
        """
        Obtiene información detallada de la cuenta.
        
        En alpaca-py, usamos trading_client.get_account()
        
        Returns:
            Diccionario con información de la cuenta, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            cuenta = self.trading_client.get_account()
            
            info = {
                'equity': float(cuenta.equity),
                'cash': float(cuenta.cash),
                'buying_power': float(cuenta.buying_power),
                'portfolio_value': float(cuenta.portfolio_value),
                'status': cuenta.status.value if hasattr(cuenta.status, 'value') else str(cuenta.status),
                'pattern_day_trader': cuenta.pattern_day_trader,
                'trading_blocked': cuenta.trading_blocked,
                'transfers_blocked': cuenta.transfers_blocked
            }
            
            logger.debug("[ALPACA] Información de cuenta obtenida")
            
            return info
            
        except Exception as e:
            logger.error(f"[ALPACA] Error obteniendo información de cuenta: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def obtener_posiciones(self) -> Optional[list]:
        """
        Obtiene todas las posiciones abiertas en la cuenta.
        
        En alpaca-py, usamos trading_client.get_all_positions()
        
        Returns:
            Lista de posiciones, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            posiciones = self.trading_client.get_all_positions()
            
            logger.debug(f"[ALPACA] Posiciones abiertas: {len(posiciones)}")
            
            posiciones_info = []
            for pos in posiciones:
                # Obtener cantidad disponible si existe, sino usar qty
                qty_disponible = float(pos.qty_available) if hasattr(pos, 'qty_available') and pos.qty_available is not None else float(pos.qty)
                
                info_pos = {
                    'symbol': pos.symbol,
                    'qty': float(pos.qty),
                    'qty_available': qty_disponible,  # Cantidad disponible para trading
                    'avg_entry_price': float(pos.avg_entry_price),
                    'current_price': float(pos.current_price),
                    'market_value': float(pos.market_value),
                    'unrealized_pl': float(pos.unrealized_pl),
                    'unrealized_plpc': float(pos.unrealized_plpc)
                }
                posiciones_info.append(info_pos)
                
                logger.debug(f"[ALPACA] {pos.symbol}: {pos.qty} unidades (disponible: {qty_disponible}) @ ${float(pos.current_price):,.2f}")
            
            return posiciones_info
            
        except Exception as e:
            logger.error(f"[ALPACA] Error obteniendo posiciones: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def obtener_posicion(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene la posición de un símbolo específico.
        
        Args:
            symbol: Símbolo del activo (ej: 'BTC-USD', 'BTC/USD', 'BTCUSD')
        
        Returns:
            Diccionario con información de la posición, o None si no hay posición
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            # Normalizar símbolo para búsqueda (soportar múltiples formatos)
            symbol_variants = [
                symbol.replace('-', '').replace('/', ''),  # BTCUSD
                symbol.replace('-', '/'),  # BTC/USD
                symbol.replace('/', '-'),  # BTC-USD
                symbol  # Original
            ]
            
            posiciones = self.trading_client.get_all_positions()
            
            for pos in posiciones:
                if pos.symbol in symbol_variants:
                    # Obtener cantidad disponible si existe, sino calcular qty - qty_blocked
                    qty_disponible = float(pos.qty_available) if hasattr(pos, 'qty_available') and pos.qty_available is not None else float(pos.qty)
                    
                    info_pos = {
                        'symbol': pos.symbol,
                        'qty': float(pos.qty),
                        'qty_available': qty_disponible,
                        'avg_entry_price': float(pos.avg_entry_price),
                        'current_price': float(pos.current_price),
                        'market_value': float(pos.market_value),
                        'unrealized_pl': float(pos.unrealized_pl),
                        'unrealized_plpc': float(pos.unrealized_plpc)
                    }
                    return info_pos
            
            return None
            
        except Exception as e:
            logger.error(f"[ALPACA] Error obteniendo posición de {symbol}: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def enviar_orden_mercado(self, ticker: str, cantidad: float, lado: str) -> Optional[Dict[str, Any]]:
        """
        Envía una orden de mercado (compra o venta inmediata al precio actual).
        
        En alpaca-py, usamos trading_client.submit_order() con objetos de request.
        
        Args:
            ticker: Símbolo del activo (ej: 'BTC-USD')
            cantidad: Cantidad a operar
            lado: 'buy' para compra, 'sell' para venta
        
        Returns:
            Información de la orden ejecutada, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            # Importar clases necesarias
            from alpaca.trading.requests import MarketOrderRequest
            from alpaca.trading.enums import OrderSide, TimeInForce
            
            # Detectar tipo de activo para determinar TimeInForce
            es_crypto = self._es_crypto(ticker)
            
            # Validar y resolver símbolo usando Smart Symbol Resolution
            simbolo_real = self.obtener_simbolo_alpaca(ticker)
            if simbolo_real is None:
                logger.warning(f"[WARNING] El activo {ticker} no está disponible o no es tradeable en Alpaca. Omitiendo compra.")
                return None
            
            # Usar el símbolo real resuelto por la API
            ticker_alpaca = simbolo_real
            
            # Normalizar símbolo y sanitizar cantidad
            if es_crypto:
                # Sanitizar cantidad: redondear hacia abajo y aplicar factor de seguridad si es venta
                es_venta = lado.lower() == 'sell'
                cantidad_sanitizada = self._sanitizar_cantidad_crypto(cantidad, es_venta=es_venta)
                logger.debug(f"[ALPACA] Cantidad original: {cantidad:.8f}, sanitizada: {cantidad_sanitizada:.8f}")
            else:
                cantidad_sanitizada = cantidad
            
            # Convertir string de lado a enum
            side_enum = OrderSide.BUY if lado.lower() == 'buy' else OrderSide.SELL
            
            # FIX: Para stocks, usar DAY en lugar de GTC (Alpaca rechaza órdenes fraccionarias con GTC)
            # Para crypto, mantener GTC
            time_in_force = TimeInForce.DAY if not es_crypto else TimeInForce.GTC
            
            # RE-VERIFICACIÓN: Para VENTAS, usar limpieza agresiva y verificar disponibilidad
            es_venta = lado.lower() == 'sell'
            cantidad_real = cantidad_sanitizada
            
            if es_venta:
                # CRÍTICO: Cancelar órdenes pendientes antes de intentar vender (liberar fondos bloqueados)
                logger.info(f"[ALPACA] Ejecutando limpieza agresiva antes de venta para {ticker}...")
                self.cancelar_ordenes_pendientes(ticker)
                
                # Verificar disponibilidad usando el nuevo método de seguridad
                if not self.check_asset_availability(ticker):
                    logger.error(f"[ALPACA] ❌ No hay cantidad disponible para {ticker}. No se puede vender.")
                    return None
                
                # Obtener posición fresca después de la limpieza
                posicion = self.obtener_posicion(ticker)
                if posicion is None:
                    logger.error(f"[ALPACA] ❌ No se encontró posición para {ticker}. No se puede vender sin posición.")
                    return None
                
                qty_available = posicion.get('qty_available', 0.0)
                logger.debug(f"[ALPACA] Cantidad disponible según API: {qty_available:.8f}")
                
                if qty_available <= 0:
                    logger.error(f"[ALPACA] ❌ Cantidad disponible es 0 para {ticker} tras limpieza. No se puede vender.")
                    return None
                
                # Usar qty_available como la cantidad real para la orden (sanitizada para crypto)
                if es_crypto:
                    cantidad_real = self._sanitizar_cantidad_crypto(qty_available, es_venta=True)
                else:
                    cantidad_real = qty_available
                
                logger.info(f"[ALPACA] Usando cantidad disponible de API: {cantidad_real:.8f} (originalmente recibida: {cantidad:.8f})")
            
            # GUARDIA FINAL: Verificar que cantidad_real > 0 antes de crear la orden
            if cantidad_real <= 0:
                logger.warning(f"[ALPACA] ⚠️ Posición fantasma detectada: El sistema cree tener posición en {ticker}, pero Alpaca reporta qty=0")
                logger.warning(f"[ALPACA] ⚠️ No se enviará orden de {lado.upper()} con cantidad 0. Auto-corrección: posición local marcada como 0")
                return None  # Auto-corrección: no enviar orden, el sistema se actualizará en el siguiente ciclo
            
            logger.info(f"[ALPACA] Enviando orden de {lado.upper()}: {cantidad_real:.8f} de {ticker} -> {ticker_alpaca} ({'Stock' if not es_crypto else 'Crypto'})")
            logger.debug(f"[ALPACA] TimeInForce: {time_in_force}")
            
            # Crear objeto de request para orden de mercado
            market_order_data = MarketOrderRequest(
                symbol=ticker_alpaca,
                qty=cantidad_real,
                side=side_enum,
                time_in_force=time_in_force
            )
            
            # Enviar orden
            try:
                orden = self.trading_client.submit_order(order_data=market_order_data)
                
                logger.info(f"[ALPACA] ✅ Orden enviada exitosamente")
                logger.info(f"[ALPACA] ID de orden: {orden.id}")
                logger.info(f"[ALPACA] Estado: {orden.status}")
                
                return {
                    'order_id': str(orden.id),
                    'status': orden.status.value if hasattr(orden.status, 'value') else str(orden.status),
                    'symbol': orden.symbol,
                    'qty': float(orden.qty),
                    'side': orden.side.value if hasattr(orden.side, 'value') else str(orden.side),
                    'type': orden.type.value if hasattr(orden.type, 'value') else str(orden.type),
                    'created_at': orden.created_at
                }
            except Exception as e:
                # Capturar errores de activo no encontrado (422)
                error_str = str(e)
                if "asset" in error_str.lower() and "not found" in error_str.lower():
                    logger.error(f"[CRITICAL] El activo {ticker} no es operable en Alpaca actualmente. Saltando...")
                    return None  # Retornar None para manejarlo suavemente arriba
                else:
                    raise e  # Re-lanzar otros errores
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error enviando orden: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def cerrar_posicion(self, ticker: str) -> bool:
        """
        Cierra completamente una posición abierta.
        
        En alpaca-py, usamos trading_client.close_position()
        
        Args:
            ticker: Símbolo del activo
        
        Returns:
            True si se cerró exitosamente, False en caso contrario
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return False
            
            ticker_alpaca = ticker.replace('-', '')
            
            logger.info(f"[ALPACA] Cerrando posición de {ticker}...")
            
            self.trading_client.close_position(ticker_alpaca)
            
            logger.info(f"[ALPACA] ✅ Posición de {ticker} cerrada exitosamente")
            return True
            
        except Exception as e:
            logger.error(f"[ALPACA] Error cerrando posición de {ticker}: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return False
    
    def obtener_barras_historicas(self, ticker: str, dias: int = 30):
        """
        Obtiene datos históricos de precios (barras OHLCV).
        
        Detecta automáticamente el tipo de activo y usa el cliente apropiado:
        - Crypto (BTC/USD, ETH/USD): CryptoHistoricalDataClient
        - Stocks (AAPL, TSLA): StockHistoricalDataClient
        
        Args:
            ticker: Símbolo del activo (ej: 'BTC/USD', 'ETH/USD', 'AAPL', 'TSLA')
            dias: Número de días de historia a obtener
        
        Returns:
            DataFrame con barras históricas (puede tener MultiIndex), o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            # Detectar tipo de activo
            es_crypto = self._es_crypto(ticker)
            
            # Importar clases necesarias
            from alpaca.data.timeframe import TimeFrame
            
            # Calcular fecha de inicio
            fecha_fin = datetime.now()
            fecha_inicio = fecha_fin - timedelta(days=dias)
            
            logger.debug(f"[ALPACA] Obteniendo {dias} días de historia para {ticker} ({'Crypto' if es_crypto else 'Stock'})...")
            
            if es_crypto:
                # Procesar crypto
                from alpaca.data.requests import CryptoBarsRequest
                
                # Convertir ticker al formato de Alpaca (BTC-USD -> BTC/USD)
                # Si ya tiene /, mantenerlo; si tiene -, convertirlo
                if '/' in ticker:
                    ticker_alpaca = ticker
                else:
                    ticker_alpaca = ticker.replace('-', '/')
                
                # Crear request para barras históricas
                request_params = CryptoBarsRequest(
                    symbol_or_symbols=ticker_alpaca,
                    timeframe=TimeFrame.Day,
                    start=fecha_inicio,
                    end=fecha_fin
                )
                
                # Obtener barras históricas
                barras_dict = self.crypto_data_client.get_crypto_bars(request_params)
            else:
                # Procesar stock
                from alpaca.data.requests import StockBarsRequest
                
                # Para stocks, el símbolo se usa directamente (AAPL, TSLA, etc.)
                ticker_alpaca = ticker.upper()
                
                # Crear request para barras históricas
                request_params = StockBarsRequest(
                    symbol_or_symbols=ticker_alpaca,
                    timeframe=TimeFrame.Day,
                    start=fecha_inicio,
                    end=fecha_fin
                )
                
                # Obtener barras históricas
                barras_dict = self.stock_data_client.get_stock_bars(request_params)
            
            # Convertir a DataFrame
            barras = barras_dict.df
            
            if barras.empty:
                logger.warning(f"[ALPACA] No hay datos históricos para {ticker}")
                return None
            
            logger.info(f"[ALPACA] {len(barras)} barras históricas obtenidas")
            
            return barras
            
        except Exception as e:
            logger.error(f"[ALPACA] Error obteniendo barras históricas: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def obtener_ordenes_pendientes(self, ticker: Optional[str] = None) -> Optional[list]:
        """
        Obtiene todas las órdenes pendientes, opcionalmente filtradas por ticker.
        
        Args:
            ticker: Símbolo del activo (opcional). Si se proporciona, filtra órdenes de ese ticker.
        
        Returns:
            Lista de órdenes pendientes, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            # Importar clases necesarias para el SDK moderno
            from alpaca.trading.requests import GetOrdersRequest
            from alpaca.trading.enums import QueryOrderStatus
            
            # Convertir ticker al formato de Alpaca si se proporciona
            ticker_alpaca = None
            if ticker:
                # Detectar tipo de activo
                es_crypto = self._es_crypto(ticker)
                if es_crypto:
                    # Crypto: BTC-USD -> BTCUSD (sin guiones ni slashes)
                    ticker_alpaca = ticker.replace('-', '').replace('/', '')
                else:
                    # Stock: AAPL -> AAPL (directo, en mayúsculas)
                    ticker_alpaca = ticker.upper()
            
            # Crear request usando GetOrdersRequest (sintaxis moderna del SDK)
            request_params = GetOrdersRequest(
                status=QueryOrderStatus.OPEN,  # Solo órdenes abiertas/pendientes
                limit=100  # Límite de órdenes a obtener
            )
            
            # Si se especificó un ticker, agregarlo al request
            if ticker_alpaca:
                request_params.symbols = [ticker_alpaca]
            
            # Obtener órdenes usando el request
            ordenes = self.trading_client.get_orders(filter=request_params)
            
            ordenes_info = []
            for orden in ordenes:
                # Si se especificó un ticker, filtrar
                if ticker:
                    ticker_alpaca = ticker.replace('-', '')
                    if orden.symbol != ticker_alpaca:
                        continue
                
                info_orden = {
                    'order_id': str(orden.id),
                    'symbol': orden.symbol,
                    'qty': float(orden.qty),
                    'side': orden.side.value if hasattr(orden.side, 'value') else str(orden.side),
                    'type': orden.type.value if hasattr(orden.type, 'value') else str(orden.type),
                    'status': orden.status.value if hasattr(orden.status, 'value') else str(orden.status),
                    'stop_price': float(orden.stop_price) if orden.stop_price else None,
                    'limit_price': float(orden.limit_price) if orden.limit_price else None,
                    'created_at': orden.created_at
                }
                ordenes_info.append(info_orden)
            
            logger.debug(f"[ALPACA] Órdenes pendientes encontradas: {len(ordenes_info)}")
            return ordenes_info
            
        except Exception as e:
            logger.error(f"[ALPACA] Error obteniendo órdenes pendientes: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def crear_orden_stop_loss(self, ticker: str, cantidad: float, precio_stop: float) -> Optional[Dict[str, Any]]:
        """
        Crea una orden de Stop Loss para proteger una posición.
        
        Args:
            ticker: Símbolo del activo (ej: 'BTC-USD')
            cantidad: Cantidad a vender cuando se active el stop
            precio_stop: Precio al que se activará el stop loss
        
        Returns:
            Información de la orden creada, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            # Detectar tipo de activo
            es_crypto = self._es_crypto(ticker)
            
            # Validar y resolver símbolo usando Smart Symbol Resolution
            simbolo_real = self.obtener_simbolo_alpaca(ticker)
            if simbolo_real is None:
                logger.warning(f"[WARNING] El activo {ticker} no está disponible o no es tradeable en Alpaca. Omitiendo creación de Stop Loss.")
                return None
            
            # Usar el símbolo real resuelto por la API
            ticker_alpaca = simbolo_real
            
            # Importar clases necesarias
            from alpaca.trading.requests import StopOrderRequest, StopLimitOrderRequest
            from alpaca.trading.enums import OrderSide, TimeInForce
            
            # Normalizar símbolo y sanitizar cantidad
            if es_crypto:
                # Sanitizar cantidad: redondear hacia abajo y aplicar factor de seguridad (Stop Loss siempre es venta)
                cantidad_sanitizada = self._sanitizar_cantidad_crypto(cantidad, es_venta=True)
                logger.debug(f"[ALPACA] Cantidad original: {cantidad:.8f}, sanitizada: {cantidad_sanitizada:.8f}")
            else:
                cantidad_sanitizada = cantidad
            
            logger.info(f"[ALPACA] Creando orden Stop Loss para {ticker} -> {ticker_alpaca}: {cantidad_sanitizada:.8f} @ ${precio_stop:.2f} ({'Crypto' if es_crypto else 'Stock'})")
            
            # CRÍTICO: Cancelar órdenes pendientes antes de crear Stop Loss (liberar fondos bloqueados)
            logger.info(f"[ALPACA] Ejecutando limpieza agresiva antes de crear Stop Loss para {ticker}...")
            self.cancelar_ordenes_pendientes(ticker)
            
            # Verificar disponibilidad usando el nuevo método de seguridad
            if not self.check_asset_availability(ticker):
                logger.error(f"[ALPACA] ❌ No hay cantidad disponible para {ticker}. No se puede crear Stop Loss.")
                return None
            
            # Obtener posición fresca después de la limpieza
            posicion = self.obtener_posicion(ticker)
            if posicion is None:
                logger.error(f"[ALPACA] ❌ No se encontró posición para {ticker}. No se puede crear Stop Loss sin posición.")
                return None
            
            qty_available = posicion.get('qty_available', 0.0)
            logger.debug(f"[ALPACA] Cantidad disponible según API: {qty_available:.8f}")
            
            if qty_available <= 0:
                logger.error(f"[ALPACA] ❌ Cantidad disponible es 0 para {ticker} tras limpieza. No se puede crear Stop Loss.")
                return None
            
            # Usar qty_available como la cantidad real para la orden (sanitizada para crypto)
            if es_crypto:
                cantidad_real = self._sanitizar_cantidad_crypto(qty_available, es_venta=True)
            else:
                cantidad_real = qty_available
            
            logger.info(f"[ALPACA] Usando cantidad disponible de API: {cantidad_real:.8f} (originalmente recibida: {cantidad:.8f})")
            
            # GUARDIA FINAL: Verificar que cantidad_real > 0 antes de crear la orden
            if cantidad_real <= 0:
                logger.warning(f"[ALPACA] ⚠️ Posición fantasma detectada: El sistema cree tener posición en {ticker}, pero Alpaca reporta qty=0")
                logger.warning(f"[ALPACA] ⚠️ No se creará Stop Loss con cantidad 0. Auto-corrección: posición local marcada como 0")
                return None  # Auto-corrección: no crear stop loss, el sistema se actualizará en el siguiente ciclo
            
            # FIX: Alpaca rechaza OrderType.STOP para Criptomonedas
            # Para crypto, usar STOP_LIMIT con limit_price 1% por debajo del stop_price
            if es_crypto:
                # Calcular limit_price como 1% por debajo del stop_price
                limit_price = precio_stop * 0.99
                logger.debug(f"[ALPACA] Crypto detectado: usando STOP_LIMIT con limit_price ${limit_price:.2f} (1% por debajo de stop)")
                
                stop_order_data = StopLimitOrderRequest(
                    symbol=ticker_alpaca,
                    qty=cantidad_real,
                    side=OrderSide.SELL,  # Stop Loss siempre es venta
                    stop_price=precio_stop,
                    limit_price=limit_price,
                    time_in_force=TimeInForce.GTC  # Good Till Canceled
                )
            else:
                # Para stocks, usar STOP normal
                stop_order_data = StopOrderRequest(
                    symbol=ticker_alpaca,
                    qty=cantidad_real,
                    side=OrderSide.SELL,  # Stop Loss siempre es venta
                    stop_price=precio_stop,
                    time_in_force=TimeInForce.GTC  # Good Till Canceled
                )
            
            # Enviar orden
            orden = self.trading_client.submit_order(order_data=stop_order_data)
            
            logger.info(f"[ALPACA] ✅ Orden Stop Loss creada exitosamente")
            logger.info(f"[ALPACA] ID de orden: {orden.id}")
            logger.info(f"[ALPACA] Precio Stop: ${precio_stop:.2f}")
            if es_crypto:
                logger.info(f"[ALPACA] Precio Limit: ${limit_price:.2f}")
            
            result = {
                'order_id': str(orden.id),
                'status': orden.status.value if hasattr(orden.status, 'value') else str(orden.status),
                'symbol': orden.symbol,
                'qty': float(orden.qty),
                'stop_price': float(orden.stop_price) if orden.stop_price else None,
                'created_at': orden.created_at
            }
            
            # Agregar limit_price si es crypto (STOP_LIMIT)
            if es_crypto:
                result['limit_price'] = float(limit_price)
            
            return result
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error creando orden Stop Loss: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def cancelar_orden(self, order_id: str) -> bool:
        """
        Cancela una orden pendiente.
        
        Args:
            order_id: ID de la orden a cancelar
        
        Returns:
            True si se canceló exitosamente, False en caso contrario
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return False
            
            logger.info(f"[ALPACA] Cancelando orden {order_id}...")
            
            self.trading_client.cancel_order_by_id(order_id)
            
            logger.info(f"[ALPACA] ✅ Orden {order_id} cancelada exitosamente")
            return True
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error cancelando orden {order_id}: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return False
    
    def cancelar_ordenes_pendientes(self, symbol: str):
        """
        Cancela órdenes pendientes realizando una "Limpieza Agresiva" y Agnóstica del Símbolo.
        
        Este método resuelve el problema de deadlock de activos causado por mismatch de formatos
        de símbolos (ej: 'SOL-USD' vs 'SOL/USD'). Obtiene TODAS las órdenes abiertas y las compara
        usando normalización de símbolos para encontrar y cancelar coincidencias.
        
        Args:
            symbol: Símbolo del activo (ej: 'SOL-USD', 'SOL/USD', 'SOLUSD')
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return
            
            logger.info(f"[ALPACA] 🔄 Iniciando limpieza agresiva de órdenes para {symbol}...")
            
            # PASO 1 (FETCH GLOBAL): Obtener TODAS las órdenes abiertas (sin filtrar por símbolo)
            from alpaca.trading.requests import GetOrdersRequest
            from alpaca.trading.enums import QueryOrderStatus
            
            req = GetOrdersRequest(status=QueryOrderStatus.OPEN, limit=500)
            all_orders = self.trading_client.get_orders(filter=req)
            
            logger.debug(f"[ALPACA] Total de órdenes abiertas encontradas: {len(all_orders)}")
            
            # PASO 2 (NORMALIZACIÓN): Normalizar el símbolo objetivo
            target = symbol.replace('-', '').replace('/', '').upper()  # Ej: SOLUSD
            
            orders_cancelled = False
            for order in all_orders:
                # PASO 2 (continuación): Normalizar el símbolo de cada orden
                order_sym = order.symbol.replace('-', '').replace('/', '').upper()
                
                # PASO 3 (MATCH & KILL): Si hay coincidencia, cancelar la orden
                if target == order_sym:
                    logger.info(f"[ALPACA] 🗑️ Orden {order.symbol} cancelada por coincidencia con {symbol}")
                    self.trading_client.cancel_order_by_id(order.id)
                    orders_cancelled = True
            
            # PASO 4 (ESPERA EXTENDIDA): Esperar 10 segundos si se canceló al menos una orden
            if orders_cancelled:
                logger.info("[INFO] Esperando 10s para liberación de fondos en Alpaca...")
                time.sleep(10)
                logger.info(f"[ALPACA] ✅ Limpieza completada. Órdenes canceladas para {symbol}")
            else:
                logger.info(f"[ALPACA] ✅ No se encontraron órdenes pendientes para {symbol}")

        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error en cancelar_ordenes_pendientes: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
    
    def check_asset_availability(self, symbol: str) -> bool:
        """
        Verifica si hay cantidad disponible (qty_available > 0) para un símbolo.
        
        Si la cantidad disponible es 0, llama a cancelar_ordenes_pendientes como medida
        de seguridad para liberar fondos bloqueados.
        
        Args:
            symbol: Símbolo del activo (ej: 'SOL-USD', 'BTC/USD')
        
        Returns:
            True si hay cantidad disponible (qty_available > 0), False en caso contrario
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return False
            
            posicion = self.obtener_posicion(symbol)
            if posicion is None:
                logger.warning(f"[ALPACA] ⚠️ No se encontró posición para {symbol}")
                return False
            
            qty_available = posicion.get('qty_available', 0.0)
            logger.debug(f"[ALPACA] Cantidad disponible para {symbol}: {qty_available:.8f}")
            
            if qty_available <= 0:
                logger.warning(f"[ALPACA] ⚠️ Cantidad disponible es 0 para {symbol}. Ejecutando limpieza agresiva...")
                self.cancelar_ordenes_pendientes(symbol)
                
                # Verificar nuevamente después de la limpieza
                posicion = self.obtener_posicion(symbol)
                if posicion is None:
                    return False
                qty_available = posicion.get('qty_available', 0.0)
                logger.debug(f"[ALPACA] Cantidad disponible tras limpieza: {qty_available:.8f}")
            
            return qty_available > 0
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error en check_asset_availability: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return False
    
    def get_clock(self) -> Optional[Dict[str, Any]]:
        """
        Obtiene el estado del reloj del mercado (si está abierto o cerrado).
        
        Este método es útil para verificar si el mercado de acciones está abierto
        antes de intentar operar. Las criptomonedas operan 24/7, por lo que este
        método solo es relevante para acciones.
        
        Returns:
            Diccionario con información del reloj del mercado:
            {
                'is_open': bool,  # True si el mercado está abierto
                'next_open': datetime,  # Próxima apertura del mercado
                'next_close': datetime,  # Próximo cierre del mercado
                'timestamp': datetime  # Timestamp actual del reloj
            }
            O None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            # Obtener el reloj del mercado usando trading_client
            clock = self.trading_client.get_clock()
            
            info_clock = {
                'is_open': clock.is_open,
                'next_open': clock.next_open,
                'next_close': clock.next_close,
                'timestamp': clock.timestamp
            }
            
            logger.debug(f"[ALPACA] Estado del mercado: {'ABIERTO' if clock.is_open else 'CERRADO'}")
            if not clock.is_open:
                logger.debug(f"[ALPACA] Próxima apertura: {clock.next_open}")
            
            return info_clock
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error obteniendo reloj del mercado: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None


# Función de utilidad para probar la conexión
def test_conexion_alpaca() -> bool:
    """
    Función de prueba para verificar que la conexión con Alpaca funciona.
    
    Returns:
        True si el test fue exitoso, False en caso contrario
    """
    logger.info("[ALPACA] Ejecutando test de conexión...")
    
    try:
        # Crear conexión
        alpaca = AlpacaConnection(paper=True)
        
        if not alpaca.esta_conectado():
            logger.error("[ALPACA] ❌ Test falló: No se pudo conectar")
            return False
        
        # Probar obtener información de cuenta
        info_cuenta = alpaca.obtener_informacion_cuenta()
        if info_cuenta is None:
            logger.error("[ALPACA] ❌ Test falló: No se pudo obtener información de cuenta")
            return False
        
        # Probar obtener precio de BTC
        logger.info("[ALPACA] Probando obtención de precio de BTC-USD...")
        precio = alpaca.obtener_ultimo_precio('BTC-USD')
        if precio is None:
            logger.error("[ALPACA] ❌ Test falló: No se pudo obtener precio de BTC")
            return False
        
        logger.info("[ALPACA] ✅ Test de conexión completamente exitoso")
        logger.info(f"[ALPACA] Precio actual de BTC-USD: ${precio:,.2f}")
        logger.info(f"[ALPACA] Efectivo disponible: ${info_cuenta['cash']:,.2f}")
        logger.info(f"[ALPACA] Poder de compra: ${info_cuenta['buying_power']:,.2f}")
        
        return True
        
    except Exception as e:
        logger.error(f"[ALPACA] ❌ Test falló con error: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False
