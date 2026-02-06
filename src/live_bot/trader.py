"""
BZ Alpha - Trader para Live Trading
Módulo responsable de gestionar posiciones, Break-Even, Trailing Stop y ejecutar órdenes.
"""

from typing import Optional, Dict, Any, Tuple
import pandas as pd

from src.core.broker_connection import AlpacaConnection
from src.core.logger_config import get_logger
from src.core.notifications import enviar_mensaje_telegram
from src.core.risk_manager import RiskManager

logger = get_logger()

# Instancia global de RiskManager para reutilización
risk_manager = RiskManager()


def cancelar_ordenes_existentes(alpaca: AlpacaConnection, ticker: str) -> bool:
    """
    Cancela todas las órdenes abiertas para un símbolo específico.
    
    CRÍTICO: Esta función debe llamarse antes de crear nuevas órdenes para liberar
    saldo bloqueado y evitar errores "Insufficient balance".
    
    Args:
        alpaca: Instancia de AlpacaConnection
        ticker: Símbolo del activo (ej: 'BTC-USD')
    
    Returns:
        True si se cancelaron órdenes exitosamente (o no había órdenes), False si hubo error
    """
    try:
        logger.info(f"[TRADE] 🔄 Cancelando órdenes existentes para {ticker}...")
        
        # Obtener todas las órdenes pendientes para este ticker
        ordenes_pendientes = alpaca.obtener_ordenes_pendientes(ticker)
        
        if not ordenes_pendientes:
            logger.info(f"[TRADE] ✅ No hay órdenes pendientes para {ticker}")
            return True
        
        logger.info(f"[TRADE] Encontradas {len(ordenes_pendientes)} órdenes pendientes para {ticker}")
        
        # Cancelar cada orden
        ordenes_canceladas = 0
        ordenes_fallidas = 0
        
        for orden in ordenes_pendientes:
            order_id = orden.get('order_id')
            order_type = orden.get('type', 'unknown')
            order_side = orden.get('side', 'unknown')
            
            if order_id:
                logger.info(f"[TRADE] Cancelando orden {order_id} (tipo: {order_type}, lado: {order_side})...")
                
                if alpaca.cancelar_orden(order_id):
                    ordenes_canceladas += 1
                    logger.info(f"[TRADE] ✅ Orden {order_id} cancelada exitosamente")
                else:
                    ordenes_fallidas += 1
                    logger.warning(f"[TRADE] ⚠️ No se pudo cancelar orden {order_id}")
            else:
                logger.warning(f"[TRADE] ⚠️ Orden sin order_id, saltando...")
                ordenes_fallidas += 1
        
        logger.info(f"[TRADE] ✅ Cancelación completada: {ordenes_canceladas} canceladas, {ordenes_fallidas} fallidas")
        
        # Considerar éxito si cancelamos al menos una orden o no había órdenes
        return ordenes_canceladas > 0 or ordenes_fallidas == 0
        
    except Exception as e:
        logger.error(f"[TRADE] ❌ Error cancelando órdenes existentes: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def obtener_posicion_actual(alpaca: AlpacaConnection, ticker: str) -> Optional[Dict[str, Any]]:
    """
    Obtiene la posición actual del ticker especificado.
    
    Args:
        alpaca: Instancia de AlpacaConnection
        ticker: Símbolo del activo (ej: 'BTC-USD')
    
    Returns:
        Diccionario con información de la posición o None si no hay posición
    """
    try:
        posiciones = alpaca.obtener_posiciones()
        
        if not posiciones:
            return None
        
        # Buscar posición del ticker
        # Alpaca usa diferentes formatos: BTCUSD para trading, BTC/USD para datos
        ticker_alpaca_trading = ticker.replace('-', '')  # BTCUSD
        ticker_alpaca_data = ticker.replace('-', '/')    # BTC/USD
        
        for pos in posiciones:
            symbol = pos['symbol']
            # Verificar ambos formatos posibles
            if symbol == ticker_alpaca_trading or symbol == ticker_alpaca_data or symbol == ticker:
                return pos
        
        return None
        
    except Exception as e:
        logger.error(f"[POSITION] ❌ Error obteniendo posición: {str(e)}")
        return None


def gestionar_stop_loss(alpaca: AlpacaConnection, ticker: str, posicion_actual: Dict[str, Any],
                        precio_actual: float, ultima_fila: pd.DataFrame,
                        trailing_stop_pct: float) -> bool:
    """
    Gestiona el Stop Loss de una posición abierta.
    Incluye lógica de Break-Even (ROI > 5% -> SL a +1%) y Trailing Stop.
    
    CRÍTICO: Esta función contiene la lógica completa de Break-Even y Trailing Stop.
    
    Args:
        alpaca: Instancia de AlpacaConnection
        ticker: Símbolo del activo
        posicion_actual: Diccionario con información de la posición
        precio_actual: Precio actual del activo
        ultima_fila: DataFrame con la última fila de datos (para ATR)
        trailing_stop_pct: Porcentaje de trailing stop loss (ej: 0.20 para 20%)
    
    Returns:
        True si la gestión fue exitosa, False en caso contrario
    """
    try:
        precio_entrada_promedio = float(posicion_actual['avg_entry_price'])
        cantidad_posicion = float(posicion_actual['qty'])
        
        # Calcular ROI flotante actual
        roi_flotante = (precio_actual - precio_entrada_promedio) / precio_entrada_promedio
        
        logger.info(f"[LIVE TRADE] ROI flotante actual: {roi_flotante*100:.2f}%")
        
        # Calcular TSL estándar basado en volatilidad (ATR) si está disponible
        tsl_estandar = None
        if 'ATR_14' in ultima_fila.columns and not pd.isna(ultima_fila['ATR_14'].iloc[0]):
            # Usar el TSL configurado
            # Calcular precio máximo desde entrada (simplificado: usar precio actual como máximo)
            precio_maximo_trade = max(precio_actual, precio_entrada_promedio)
            tsl_estandar = precio_maximo_trade * (1 - trailing_stop_pct)
            logger.debug(f"[LIVE TRADE] TSL estándar calculado: ${tsl_estandar:.2f} (basado en {trailing_stop_pct:.0%})")
        else:
            # Si no hay ATR, usar TSL fijo basado en precio de entrada
            tsl_estandar = precio_entrada_promedio * (1 - trailing_stop_pct)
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
        
        # CRÍTICO: Cancelar órdenes existentes antes de crear nuevas para liberar saldo bloqueado
        logger.info(f"[LIVE TRADE] Cancelando órdenes existentes para {ticker} antes de gestionar Stop Loss...")
        cancelar_ordenes_existentes(alpaca, ticker)
        
        # Verificar si existe una orden de Stop Loss pendiente (después de cancelar)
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
                    return True
                else:
                    logger.error(f"[LIVE TRADE] ❌ Error creando nueva orden Stop Loss")
                    return False
            else:
                logger.debug(f"[LIVE TRADE] Stop Loss actual ya está en nivel correcto: ${precio_stop_actual:.2f} (no se actualiza)")
                return True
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
                return True
            else:
                logger.error(f"[LIVE TRADE] ❌ Error creando orden Stop Loss")
                return False
        
    except Exception as e:
        logger.error(f"[LIVE TRADE] ❌ Error gestionando Stop Loss: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def calcular_tamaño_posicion(info_cuenta: Dict[str, Any], precio_actual: float, 
                            ticker: str, porcentaje_cash: float = 0.95) -> Optional[float]:
    """
    Calcula el tamaño de la posición a comprar usando Quality-Weighted Portfolio (Tiers).
    
    Esta función utiliza el Risk Manager con lógica de "Quality-Weighted Portfolio" basada en Tiers
    para calcular el monto en USD a invertir por trade según el Tier del activo, y luego convierte
    ese monto a cantidad de activo según el precio actual.
    
    Quality-Weighted Portfolio implementa:
    - Asignación de capital por Tier (60% Tier 1, 30% Tier 2, 10% Tier 3)
    - División del capital del Tier entre todos los activos de ese Tier
    - Buffer de seguridad del 5% (solo invierte 95% del capital)
    - Suelo mínimo de $5.00 USD por operación
    
    Args:
        info_cuenta: Diccionario con información de la cuenta de Alpaca
        precio_actual: Precio actual del activo
        ticker: Ticker del activo (ej: 'SOL-USD', 'TSLA') - REQUERIDO para determinar Tier
        porcentaje_cash: (DEPRECADO) Este parámetro ya no se usa, se mantiene por compatibilidad
    
    Returns:
        Cantidad del activo a comprar o None si hay error o monto insuficiente
    """
    try:
        # Obtener equity total de la cuenta
        total_equity = float(info_cuenta.get('equity', 0.0))
        
        if total_equity <= 0:
            logger.error(f"[TRADE] ❌ Equity inválido: ${total_equity:,.2f}")
            return None
        
        # ====================================================================
        # PASO 1: Calcular monto en USD usando Quality-Weighted Portfolio (Tiers)
        # ====================================================================
        monto_usd = risk_manager.calcular_tamano_posicion(ticker, total_equity)
        
        # Validar que el monto sea válido (mayor a 0)
        if monto_usd <= 0:
            logger.warning(
                f"[TRADE] ⚠️ Monto calculado para '{ticker}' es $0.00 "
                f"(activo no está en un Tier válido o capital insuficiente)"
            )
            return None
        
        # ====================================================================
        # PASO 2: Convertir monto USD a cantidad de activo
        # ====================================================================
        cantidad_activo = monto_usd / precio_actual
        
        # Redondear cantidad a 8 decimales para criptomonedas (precisión de Alpaca)
        cantidad_activo = round(cantidad_activo, 8)
        
        # Validar que la cantidad sea mayor a 0
        if cantidad_activo <= 0:
            logger.error(f"[TRADE] ❌ Cantidad calculada inválida: {cantidad_activo}")
            logger.error(f"[TRADE] Monto USD: ${monto_usd:,.2f}, Precio: ${precio_actual:,.2f}")
            return None
        
        logger.info(f"[TRADE] 📊 {ticker} | Equity: ${total_equity:,.2f} | Monto: ${monto_usd:,.2f} | Cantidad: {cantidad_activo:.8f} | Precio: ${precio_actual:,.2f}")
        
        return cantidad_activo
        
    except Exception as e:
        logger.error(f"[TRADE] ❌ Error calculando tamaño de posición: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def ejecutar_compra(alpaca: AlpacaConnection, ticker: str, precio_actual: float,
                   info_cuenta: Dict[str, Any], ultima_fila: pd.DataFrame,
                   adx_threshold: float) -> bool:
    """
    Ejecuta una orden de compra.
    
    Args:
        alpaca: Instancia de AlpacaConnection
        ticker: Símbolo del activo
        precio_actual: Precio actual del activo
        info_cuenta: Diccionario con información de la cuenta
        ultima_fila: DataFrame con la última fila (para notificaciones)
        adx_threshold: Umbral de ADX (para notificaciones)
    
    Returns:
        True si la orden fue exitosa, False en caso contrario
    """
    try:
        logger.info("[TRADE] 🟢 Señal de COMPRA detectada")
        logger.info("[TRADE] Ejecutando orden de compra...")
        
        # Calcular cantidad a comprar usando Quality-Weighted Portfolio (Tiers)
        cantidad_activo = calcular_tamaño_posicion(info_cuenta, precio_actual, ticker)
        
        if cantidad_activo is None or cantidad_activo <= 0:
            logger.error("[TRADE] ❌ No se pudo calcular cantidad válida para compra")
            return False
        
        # CRÍTICO: Cancelar órdenes existentes antes de crear nuevas para liberar saldo bloqueado
        logger.info(f"[TRADE] Cancelando órdenes existentes para {ticker} antes de comprar...")
        cancelar_ordenes_existentes(alpaca, ticker)
        
        # Ejecutar orden de compra
        resultado = alpaca.enviar_orden_mercado(ticker, cantidad_activo, 'buy')
        
        if resultado is not None:
            logger.info("[TRADE] ✅ Orden de compra ejecutada exitosamente")
            
            # Enviar notificación por Telegram
            adx_valor = ultima_fila['ADX_14'].iloc[0] if 'ADX_14' in ultima_fila.columns else None
            adx_texto = f"{adx_valor:.2f} (umbral: {adx_threshold})" if adx_valor is not None else "N/A"
            
            enviar_mensaje_telegram(
                f"🟢 *BZ Alpha - Orden de Compra Ejecutada*\n\n"
                f"📊 *Activo:* {ticker}\n"
                f"💰 *Cantidad:* {cantidad_activo:.8f}\n"
                f"💵 *Precio:* ${precio_actual:,.2f}\n"
                f"📈 *ADX:* {adx_texto}\n"
                f"🤖 *Predicción:* COMPRA (1)\n"
                f"✅ *Estado:* Ejecutada"
            )
            return True
        else:
            logger.error("[TRADE] ❌ Error ejecutando orden de compra")
            return False
            
    except Exception as e:
        logger.error(f"[TRADE] ❌ Error en ejecutar_compra: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def ejecutar_venta(alpaca: AlpacaConnection, ticker: str, precio_actual: float,
                  posicion_actual: Dict[str, Any], ultima_fila: pd.DataFrame) -> bool:
    """
    Ejecuta una orden de venta para cerrar una posición.
    
    Args:
        alpaca: Instancia de AlpacaConnection
        ticker: Símbolo del activo
        precio_actual: Precio actual del activo
        posicion_actual: Diccionario con información de la posición
        ultima_fila: DataFrame con la última fila (para notificaciones)
    
    Returns:
        True si la orden fue exitosa, False en caso contrario
    """
    try:
        logger.info("[TRADE] 🔴 Señal de VENTA detectada")
        logger.info("[TRADE] Ejecutando orden de venta...")
        
        cantidad_venta = float(posicion_actual['qty'])
        logger.info(f"[TRADE] Cantidad a vender: {cantidad_venta:.8f} {ticker}")
        
        # CRÍTICO: Cancelar órdenes existentes antes de crear nuevas para liberar saldo bloqueado
        logger.info(f"[TRADE] Cancelando órdenes existentes para {ticker} antes de vender...")
        cancelar_ordenes_existentes(alpaca, ticker)
        
        # Ejecutar orden de venta
        resultado = alpaca.enviar_orden_mercado(ticker, cantidad_venta, 'sell')
        
        if resultado is not None:
            logger.info("[TRADE] ✅ Orden de venta ejecutada exitosamente")
            
            # Calcular P&L
            pnl = posicion_actual['unrealized_pl']
            pnl_pct = posicion_actual['unrealized_plpc']
            
            # Enviar notificación por Telegram
            adx_valor = ultima_fila['ADX_14'].iloc[0] if 'ADX_14' in ultima_fila.columns else None
            adx_texto = f"{adx_valor:.2f}" if adx_valor is not None else "N/A"
            
            enviar_mensaje_telegram(
                f"🔴 *BZ Alpha - Orden de Venta Ejecutada*\n\n"
                f"📊 *Activo:* {ticker}\n"
                f"💰 *Cantidad:* {cantidad_venta:.8f}\n"
                f"💵 *Precio:* ${precio_actual:,.2f}\n"
                f"📈 *ADX:* {adx_texto}\n"
                f"🤖 *Predicción:* VENTA (0)\n"
                f"💹 *P&L:* ${pnl:,.2f} ({pnl_pct:.2%})\n"
                f"✅ *Estado:* Ejecutada"
            )
            return True
        else:
            logger.error("[TRADE] ❌ Error ejecutando orden de venta")
            return False
            
    except Exception as e:
        logger.error(f"[TRADE] ❌ Error en ejecutar_venta: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False









