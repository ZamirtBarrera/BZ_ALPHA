"""
BZ Alpha - Conexión con Broker (Alpaca)
Módulo para manejar toda la comunicación con la API de Alpaca Markets.

Este módulo proporciona una interfaz robusta y segura para:
- Conectarse a Alpaca en modo paper trading
- Obtener precios actuales del mercado
- Ejecutar órdenes de compra/venta
- Consultar el estado de la cuenta
- Gestionar posiciones abiertas
"""

import os
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from src.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()


class AlpacaConnection:
    """
    Clase para manejar la conexión y operaciones con Alpaca Markets.
    
    Esta clase proporciona métodos para interactuar con la API de Alpaca
    en modo paper trading, incluyendo obtención de precios, ejecución de órdenes,
    y consulta del estado de la cuenta.
    """
    
    def __init__(self, paper: bool = True):
        """
        Inicializa la conexión con Alpaca Markets.
        
        Args:
            paper: Si es True, usa paper trading. Si es False, usa cuenta real.
                   Por defecto es True por seguridad.
        """
        self.paper = paper
        self.api = None
        self.conectado = False
        
        logger.info("[ALPACA] Inicializando conexión con Alpaca Markets...")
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
            
            # Importar librería de Alpaca
            try:
                from alpaca_trade_api import REST
            except ImportError:
                logger.error("[ALPACA] ❌ La librería 'alpaca-trade-api' no está instalada")
                logger.error("[ALPACA] Ejecute: pip install alpaca-trade-api")
                return False
            
            # Determinar la URL base según el modo
            if self.paper:
                base_url = 'https://paper-api.alpaca.markets'
            else:
                base_url = 'https://api.alpaca.markets'
                logger.warning("[ALPACA] ⚠️ ATENCIÓN: Conectando a cuenta REAL")
            
            # Crear instancia de la API
            self.api = REST(
                key_id=api_key,
                secret_key=api_secret,
                base_url=base_url,
                api_version='v2'
            )
            
            # Verificar que la conexión funciona obteniendo información de la cuenta
            cuenta = self.api.get_account()
            
            # Si llegamos aquí, la conexión fue exitosa
            self.conectado = True
            logger.info("[ALPACA] ✅ Conexión establecida exitosamente")
            logger.info(f"[ALPACA] Estado de la cuenta: {cuenta.status}")
            logger.info(f"[ALPACA] Poder de compra: ${float(cuenta.buying_power):,.2f}")
            logger.info(f"[ALPACA] Efectivo: ${float(cuenta.cash):,.2f}")
            
            return True
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error estableciendo conexión: {str(e)}")
            self.conectado = False
            return False
    
    def esta_conectado(self) -> bool:
        """
        Verifica si la conexión con Alpaca está activa.
        
        Returns:
            True si está conectado, False en caso contrario
        """
        return self.conectado and self.api is not None
    
    def obtener_ultimo_precio(self, ticker: str) -> Optional[float]:
        """
        Obtiene el precio más reciente para un ticker específico.
        
        Nota: Este método usa yfinance como fuente de datos principal ya que:
        - Es más confiable para datos de mercado
        - No tiene límites de rate
        - Funciona sin problemas para criptomonedas
        
        Alpaca se usa para la ejecución de órdenes, no para obtener precios de mercado.
        
        Args:
            ticker: Símbolo del activo (ej: 'BTC-USD', 'ETH-USD')
        
        Returns:
            Precio actual como float, o None si hay error
        """
        try:
            logger.info(f"[PRECIO] Obteniendo precio actual de {ticker}...")
            
            # Usar yfinance para obtener el precio actual
            import yfinance as yf
            ticker_obj = yf.Ticker(ticker)
            
            # Intentar obtener datos intradiarios primero
            datos = ticker_obj.history(period='1d', interval='1m')
            
            if datos.empty:
                # Si no hay datos de 1m, intentar con datos diarios
                logger.debug(f"[PRECIO] Sin datos intradiarios, intentando datos diarios...")
                datos = ticker_obj.history(period='5d')
            
            if not datos.empty:
                precio = float(datos['Close'].iloc[-1])
                timestamp = datos.index[-1]
                logger.info(f"[PRECIO] ✅ Precio actual de {ticker}: ${precio:,.2f}")
                logger.debug(f"[PRECIO] Timestamp: {timestamp}")
                return precio
            
            logger.error(f"[PRECIO] ❌ No se pudieron obtener datos para {ticker}")
            return None
            
        except Exception as e:
            logger.error(f"[PRECIO] ❌ Error obteniendo precio de {ticker}: {str(e)}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def obtener_informacion_cuenta(self) -> Optional[Dict[str, Any]]:
        """
        Obtiene información detallada de la cuenta.
        
        Returns:
            Diccionario con información de la cuenta, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            cuenta = self.api.get_account()
            
            info = {
                'equity': float(cuenta.equity),
                'cash': float(cuenta.cash),
                'buying_power': float(cuenta.buying_power),
                'portfolio_value': float(cuenta.portfolio_value),
                'status': cuenta.status,
                'pattern_day_trader': cuenta.pattern_day_trader,
                'trading_blocked': cuenta.trading_blocked,
                'transfers_blocked': cuenta.transfers_blocked
            }
            
            logger.info("[ALPACA] Información de cuenta obtenida")
            logger.debug(f"[ALPACA] Valor del portfolio: ${info['portfolio_value']:,.2f}")
            
            return info
            
        except Exception as e:
            logger.error(f"[ALPACA] Error obteniendo información de cuenta: {str(e)}")
            return None
    
    def obtener_posiciones(self) -> Optional[list]:
        """
        Obtiene todas las posiciones abiertas en la cuenta.
        
        Returns:
            Lista de posiciones, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            posiciones = self.api.list_positions()
            
            logger.info(f"[ALPACA] Posiciones abiertas: {len(posiciones)}")
            
            posiciones_info = []
            for pos in posiciones:
                info_pos = {
                    'symbol': pos.symbol,
                    'qty': float(pos.qty),
                    'avg_entry_price': float(pos.avg_entry_price),
                    'current_price': float(pos.current_price),
                    'market_value': float(pos.market_value),
                    'unrealized_pl': float(pos.unrealized_pl),
                    'unrealized_plpc': float(pos.unrealized_plpc)
                }
                posiciones_info.append(info_pos)
                
                logger.info(f"[ALPACA] {pos.symbol}: {pos.qty} unidades @ ${float(pos.current_price):,.2f}")
            
            return posiciones_info
            
        except Exception as e:
            logger.error(f"[ALPACA] Error obteniendo posiciones: {str(e)}")
            return None
    
    def enviar_orden_mercado(self, ticker: str, cantidad: float, lado: str) -> Optional[Dict[str, Any]]:
        """
        Envía una orden de mercado (compra o venta inmediata al precio actual).
        
        Args:
            ticker: Símbolo del activo
            cantidad: Cantidad a operar
            lado: 'buy' para compra, 'sell' para venta
        
        Returns:
            Información de la orden ejecutada, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            # Convertir ticker al formato de Alpaca (sin guion)
            ticker_alpaca = ticker.replace('-', '')
            
            logger.info(f"[ALPACA] Enviando orden de {lado.upper()}: {cantidad} de {ticker}")
            
            # Enviar orden
            orden = self.api.submit_order(
                symbol=ticker_alpaca,
                qty=cantidad,
                side=lado,
                type='market',
                time_in_force='gtc'
            )
            
            logger.info(f"[ALPACA] ✅ Orden enviada exitosamente")
            logger.info(f"[ALPACA] ID de orden: {orden.id}")
            logger.info(f"[ALPACA] Estado: {orden.status}")
            
            return {
                'order_id': orden.id,
                'status': orden.status,
                'symbol': orden.symbol,
                'qty': float(orden.qty),
                'side': orden.side,
                'type': orden.type,
                'created_at': orden.created_at
            }
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error enviando orden: {str(e)}")
            return None
    
    def cerrar_posicion(self, ticker: str) -> bool:
        """
        Cierra completamente una posición abierta.
        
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
            
            self.api.close_position(ticker_alpaca)
            
            logger.info(f"[ALPACA] ✅ Posición de {ticker} cerrada exitosamente")
            return True
            
        except Exception as e:
            logger.error(f"[ALPACA] Error cerrando posición de {ticker}: {str(e)}")
            return False
    
    def obtener_barras_historicas(self, ticker: str, dias: int = 30) -> Optional[list]:
        """
        Obtiene datos históricos de precios (barras OHLCV).
        
        Args:
            ticker: Símbolo del activo
            dias: Número de días de historia a obtener
        
        Returns:
            Lista de barras históricas, o None si hay error
        """
        try:
            if not self.esta_conectado():
                logger.error("[ALPACA] No hay conexión activa con Alpaca")
                return None
            
            ticker_alpaca = ticker.replace('-', '')
            
            # Calcular fecha de inicio
            fecha_fin = datetime.now()
            fecha_inicio = fecha_fin - timedelta(days=dias)
            
            logger.debug(f"[ALPACA] Obteniendo {dias} días de historia para {ticker}...")
            
            # Obtener barras históricas
            barras = self.api.get_crypto_bars(
                ticker_alpaca,
                '1Day',
                start=fecha_inicio.isoformat(),
                end=fecha_fin.isoformat()
            ).df
            
            if barras.empty:
                logger.warning(f"[ALPACA] No hay datos históricos para {ticker}")
                return None
            
            logger.info(f"[ALPACA] {len(barras)} barras históricas obtenidas")
            
            return barras
            
        except Exception as e:
            logger.error(f"[ALPACA] Error obteniendo barras históricas: {str(e)}")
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

