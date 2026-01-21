"""
BZ Alpha - Controller para Live Trading
Clase principal que orquesta el flujo completo: obtener_datos -> analizar -> operar.
"""

from typing import Optional, Dict, Any
import importlib
import sys
from datetime import datetime
import pandas as pd

from src.core.logger_config import get_logger
from src.core.broker_connection import AlpacaConnection
from src.core.notifications import enviar_mensaje_telegram, verificar_configuracion_telegram

from src.live_bot.data_manager import obtener_datos_alpaca
from src.live_bot.analyzer import (
    encontrar_modelo_mas_reciente,
    cargar_modelo_con_metadata,
    cargar_modulos_estrategia,
    calcular_features,
    aplicar_filtros,
    generar_prediccion
)
from src.live_bot.trader import (
    obtener_posicion_actual,
    gestionar_stop_loss,
    ejecutar_compra,
    ejecutar_venta
)

logger = get_logger()


class LiveTradingBot:
    """
    Clase principal para trading en vivo.
    Orquesta el flujo completo: obtener_datos -> analizar -> operar.
    """
    
    def __init__(self, asset_name: str, strategy_name: str, paper: bool = True):
        """
        Inicializa el bot de trading en vivo.
        
        Args:
            asset_name: Nombre del activo (ej: 'btc_usd')
            strategy_name: Nombre de la estrategia (ej: 'btc_swing_v1')
            paper: Si es True, usa paper trading
        """
        self.asset_name = asset_name
        self.strategy_name = strategy_name
        self.paper = paper
        
        # Componentes del bot
        self.asset_config = None
        self.strategy_modules = None
        self.modelo_info = None
        self.alpaca = None
        
        logger.info("=" * 80)
        logger.info("🤖 BZ ALPHA - LIVE TRADING BOT")
        logger.info("=" * 80)
        logger.info(f"[CONFIG] Activo: {asset_name}")
        logger.info(f"[CONFIG] Estrategia: {strategy_name}")
        logger.info(f"[CONFIG] Modo: {'Paper Trading' if paper else 'CUENTA REAL'}")
    
    def cargar_configuracion(self) -> bool:
        """
        Carga la configuración del activo y los módulos de la estrategia.
        
        Busca primero en src.config.assets (ruta nueva modular) y luego
        en config.assets (ruta antigua) como fallback.
        
        Returns:
            True si la carga fue exitosa, False en caso contrario
        """
        # Rutas de búsqueda en orden de prioridad
        rutas_busqueda = [
            f"src.config.assets.{self.asset_name}",  # Ruta nueva (prioridad)
            f"config.assets.{self.asset_name}"       # Ruta antigua (fallback)
        ]
        
        try:
            # Intentar cargar desde cada ruta
            for ruta in rutas_busqueda:
                try:
                    logger.info(f"[CONFIG] Intentando cargar configuración desde: {ruta}")
                    self.asset_config = importlib.import_module(ruta)
                    logger.info(f"[CONFIG] ✅ Configuración cargada exitosamente desde: {ruta}")
                    break
                except ModuleNotFoundError:
                    logger.debug(f"[CONFIG] No se encontró en {ruta}, intentando siguiente ruta...")
                    continue
            else:
                # Si llegamos aquí, ninguna ruta funcionó
                raise ModuleNotFoundError(f"No module named '{rutas_busqueda[0]}' or '{rutas_busqueda[1]}'")
            
            # Cargar módulos de la estrategia
            self.strategy_modules = cargar_modulos_estrategia(self.strategy_name)
            if not self.strategy_modules:
                logger.error("[CONFIG] ❌ No se pudieron cargar los módulos de la estrategia")
                return False
            
            return True
            
        except ModuleNotFoundError:
            logger.error(f"[CONFIG] ❌ No se encontró configuración para el activo: {self.asset_name}")
            logger.error(f"[CONFIG] Rutas intentadas:")
            logger.error(f"[CONFIG]   1. src/config/assets/{self.asset_name}.py (prioridad)")
            logger.error(f"[CONFIG]   2. config/assets/{self.asset_name}.py (fallback)")
            return False
        except Exception as exc:
            logger.error(f"[CONFIG] ❌ Error cargando configuración: {str(exc)}")
            import traceback
            logger.error(traceback.format_exc())
            return False
    
    def cargar_modelo(self) -> bool:
        """
        Encuentra y carga el modelo más reciente.
        
        Returns:
            True si la carga fue exitosa, False en caso contrario
        """
        try:
            # Encontrar modelo más reciente
            ruta_modelo = encontrar_modelo_mas_reciente(self.asset_name)
            if ruta_modelo is None:
                error_msg = f"No se puede continuar sin un modelo entrenado. Ejecute primero: python main.py --asset {self.asset_name} --mode backtest"
                logger.error(f"[MODEL] {error_msg}")
                return False
            
            # Cargar modelo con metadata
            self.modelo_info = cargar_modelo_con_metadata(ruta_modelo)
            if self.modelo_info is None:
                logger.error("[MODEL] ❌ No se pudo cargar el modelo")
                return False
            
            logger.info(f"[MODEL] ✅ Modelo cargado: {len(self.modelo_info['features'])} features, "
                       f"ADX threshold: {self.modelo_info['adx_threshold']}")
            
            return True
            
        except Exception as e:
            logger.error(f"[MODEL] ❌ Error cargando modelo: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            return False
    
    def conectar_alpaca(self) -> bool:
        """
        Conecta con Alpaca.
        
        Returns:
            True si la conexión fue exitosa, False en caso contrario
        """
        try:
            logger.info("[ALPACA] Conectando con Alpaca...")
            self.alpaca = AlpacaConnection(paper=self.paper)
            
            if not self.alpaca.esta_conectado():
                logger.error("[ALPACA] ❌ No se pudo conectar con Alpaca")
                return False
            
            # Obtener información de cuenta
            info_cuenta = self.alpaca.obtener_informacion_cuenta()
            if info_cuenta:
                logger.info(f"[ALPACA] Efectivo disponible: ${info_cuenta['cash']:,.2f}")
                logger.info(f"[ALPACA] Poder de compra: ${info_cuenta['buying_power']:,.2f}")
            
            return True
            
        except Exception as e:
            logger.error(f"[ALPACA] ❌ Error conectando con Alpaca: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            return False
    
    def ejecutar_iteracion(self) -> Dict[str, Any]:
        """
        Ejecuta una iteración completa de trading en vivo.
        
        Returns:
            Diccionario con información del resumen de la ejecución
        """
        # Inicializar resumen con valores por defecto
        resumen_base = {
            'exito': False,
            'ticker': self.asset_config.TICKER if self.asset_config else self.asset_name,
            'precio_actual': 0,
            'prediccion': -1,
            'en_posicion': False,
            'adx': None,
            'adx_threshold': 20,
            'decision': 'ERROR',
            'error': None
        }
        
        try:
            logger.debug("=" * 80)
            logger.debug("🔄 EJECUTANDO ITERACIÓN DE TRADING")
            logger.debug("=" * 80)
            
            # Verificar que todos los componentes estén cargados
            if not self.asset_config or not self.strategy_modules or not self.modelo_info or not self.alpaca:
                error_msg = "Componentes no inicializados. Ejecute inicializar() primero."
                logger.error(f"[ERROR] {error_msg}")
                resumen_base['error'] = error_msg
                return resumen_base
            
            ticker = self.asset_config.TICKER
            modelo = self.modelo_info['modelo']
            features = self.modelo_info['features']
            adx_threshold = self.modelo_info['adx_threshold']
            
            # VALIDACIÓN TEMPRANA (Early Check): Verificar que el activo es tradeable en Alpaca
            # ANTES de procesar datos, calcular features, etc.
            simbolo_alpaca = self.alpaca.obtener_simbolo_alpaca(ticker)
            if simbolo_alpaca is None:
                error_msg = f"Activo {ticker} no está disponible o no es tradeable en Alpaca"
                logger.warning(f"[SKIP] ⚠️ {error_msg}. Omitiendo procesamiento.")
                resumen_base['exito'] = True  # Marcamos como exitoso pero con decisión SKIPPED
                resumen_base['decision'] = f'SKIPPED: Activo no tradeable'
                resumen_base['error'] = error_msg
                return resumen_base
            
            # Paso 1: Obtener datos recientes
            datos_raw = obtener_datos_alpaca(self.alpaca, ticker, dias=365)
            if datos_raw is None or datos_raw.empty:
                error_msg = "No se pudieron obtener datos de Alpaca"
                logger.error(f"[ERROR] {error_msg}")
                resumen_base['error'] = error_msg
                return resumen_base
            
            # Paso 2: Calcular features
            datos_con_features = calcular_features(
                datos_raw,
                self.strategy_modules,
                self.asset_config.TARGET
            )
            if datos_con_features is None or datos_con_features.empty:
                error_msg = "No se pudieron calcular las características"
                logger.error(f"[ERROR] {error_msg}")
                resumen_base['error'] = error_msg
                return resumen_base
            
            # Paso 3: Obtener precio actual
            precio_actual = self.alpaca.obtener_ultimo_precio(ticker)
            if precio_actual is None:
                error_msg = "No se pudo obtener el precio actual"
                logger.error(f"[ERROR] {error_msg}")
                resumen_base['error'] = error_msg
                return resumen_base
            
            # Paso 4: Obtener la última fila de datos
            ultima_fila = datos_con_features.iloc[-1:].copy()
            fecha_actual = ultima_fila.index[0]
            
            # Paso 5: Aplicar filtros (incluyendo verificación de mercado abierto)
            puede_operar, razon_filtro = aplicar_filtros(fecha_actual, datos_con_features, adx_threshold, ticker=ticker)
            logger.debug(f"[FILTER] Resultado de filtros: {razon_filtro}")
            
            if not puede_operar:
                logger.info(f"[FILTER] 🚫 Trading bloqueado: {razon_filtro}")
                logger.info("[FILTER] No se ejecutará ninguna operación en este momento")
                resumen_base['exito'] = True
                resumen_base['precio_actual'] = precio_actual
                resumen_base['decision'] = f'TRADING BLOQUEADO: {razon_filtro}'
                return resumen_base
            
            # Paso 6: Generar predicción
            prediccion = generar_prediccion(self.modelo_info, datos_con_features, features)
            if prediccion is None:
                error_msg = "Error realizando predicción"
                logger.error(f"[ERROR] {error_msg}")
                resumen_base['error'] = error_msg
                resumen_base['precio_actual'] = precio_actual
                return resumen_base
            
            # Paso 6.5: Aplicar filtro ADX si la predicción es COMPRA (1)
            # Este filtro se aplica DESPUÉS de la predicción para filtrar señales falsas
            prediccion_original = prediccion
            if prediccion == 1:
                # Verificar ADX actual
                if 'ADX_14' in datos_con_features.columns:
                    adx_actual = datos_con_features['ADX_14'].iloc[-1]
                    
                    if pd.isna(adx_actual):
                        logger.warning("[FILTER] ⚠️ ADX_14 es NaN, saltando filtro ADX")
                    elif adx_actual < adx_threshold:
                        # ADX bajo: filtrar señal de compra cambiando predicción a MANTENER (0)
                        logger.info(f"[FILTER] 📉 Mercado lateral detectado (ADX={adx_actual:.2f}). Ignorando señal de compra.")
                        prediccion = 0  # Cambiar a MANTENER
                    else:
                        logger.debug(f"[FILTER] ✅ ADX suficiente (ADX={adx_actual:.2f} >= {adx_threshold}). Señal de compra válida.")
                else:
                    logger.warning("[FILTER] ⚠️ ADX_14 no disponible, saltando filtro ADX")
            
            # Paso 7: Verificar posición actual
            posicion_actual = obtener_posicion_actual(self.alpaca, ticker)
            en_posicion = posicion_actual is not None
            
            if en_posicion:
                logger.info(f"[POSITION] Posición actual: {posicion_actual['qty']} unidades a ${posicion_actual['avg_entry_price']:,.2f}")
                logger.info(f"[POSITION] Valor de mercado: ${posicion_actual['market_value']:,.2f}")
                logger.info(f"[POSITION] P&L no realizado: ${posicion_actual['unrealized_pl']:,.2f} ({posicion_actual['unrealized_plpc']:.2%})")
                
                # Gestionar Stop Loss (Break-Even + Trailing Stop)
                gestionar_stop_loss(
                    self.alpaca,
                    ticker,
                    posicion_actual,
                    precio_actual,
                    ultima_fila,
                    self.asset_config.TRAILING_STOP_PCT
                )
            else:
                logger.debug("[POSITION] No hay posición abierta")
            
            # Paso 8: Ejecutar trades según predicción
            info_cuenta = self.alpaca.obtener_informacion_cuenta()
            
            if prediccion == 1 and not en_posicion:
                # Señal de compra y no estamos en posición
                if info_cuenta:
                    ejecutar_compra(
                        self.alpaca,
                        ticker,
                        precio_actual,
                        info_cuenta,
                        ultima_fila,
                        adx_threshold
                    )
                    resumen_base['decision'] = 'COMPRA EJECUTADA'
                else:
                    error_msg = "No se pudo obtener información de cuenta para calcular cantidad"
                    logger.error(f"[TRADE] ❌ {error_msg}")
                    resumen_base['error'] = error_msg
                    
            elif prediccion == 0 and en_posicion:
                # Señal de venta y estamos en posición
                ejecutar_venta(
                    self.alpaca,
                    ticker,
                    precio_actual,
                    posicion_actual,
                    ultima_fila
                )
                resumen_base['decision'] = 'VENTA EJECUTADA'
                
            else:
                # No hay acción necesaria
                if prediccion == 1 and en_posicion:
                    logger.info("[TRADE] ℹ️ Señal de COMPRA pero ya estamos en posición - No acción")
                    resumen_base['decision'] = 'MANTENER POSICIÓN (ya en posición)'
                elif prediccion == 0 and not en_posicion:
                    logger.info("[TRADE] ℹ️ Señal de VENTA pero no hay posición - No acción")
                    resumen_base['decision'] = 'MANTENER EFECTIVO (sin posición)'
            
            logger.debug("=" * 80)
            logger.debug("✅ EJECUCIÓN DE TRADING EN VIVO COMPLETADA")
            logger.debug("=" * 80)
            
            # Preparar resumen
            resumen = {
                'exito': True,
                'ticker': ticker,
                'precio_actual': precio_actual,
                'prediccion': prediccion,
                'en_posicion': en_posicion,
                'adx': ultima_fila['ADX_14'].iloc[0] if 'ADX_14' in ultima_fila.columns else None,
                'adx_threshold': adx_threshold,
                'decision': resumen_base.get('decision', 'SIN ACCIÓN'),
                'error': None
            }
            
            return resumen
            
        except Exception as e:
            error_msg = f"Error crítico en ejecutar_iteracion: {str(e)}"
            logger.error(f"[ERROR] ❌ {error_msg}")
            import traceback
            logger.error(traceback.format_exc())
            resumen_base['error'] = error_msg
            return resumen_base
    
    def inicializar(self) -> bool:
        """
        Inicializa todos los componentes del bot.
        
        Returns:
            True si la inicialización fue exitosa, False en caso contrario
        """
        logger.info("[INIT] Inicializando componentes del bot...")
        
        # Cargar configuración
        if not self.cargar_configuracion():
            return False
        
        # Cargar modelo
        if not self.cargar_modelo():
            return False
        
        # Conectar con Alpaca
        if not self.conectar_alpaca():
            return False
        
        logger.info("[INIT] ✅ Bot inicializado exitosamente")
        return True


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


def ejecutar_modo_bucle(bot: LiveTradingBot, telegram_configurado: bool) -> None:
    """
    Ejecuta el bot en modo bucle 24/7.
    
    El bot ejecutará la lógica de trading una vez al día a las 00:05 UTC.
    
    Args:
        bot: Instancia de LiveTradingBot inicializada
        telegram_configurado: Si Telegram está configurado
    """
    import time
    from datetime import datetime
    
    # Intentar importar schedule, si no está disponible, usar cálculo manual
    try:
        import schedule
        SCHEDULE_AVAILABLE = True
    except ImportError:
        SCHEDULE_AVAILABLE = False
    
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
            
            resultado = bot.ejecutar_iteracion()
            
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
                        f"📊 *Activo:* {bot.asset_name}\n"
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
                    f"📊 *Activo:* {bot.asset_name}\n"
                    f"❌ *Error:* {str(e)[:200]}\n"
                    f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
                    f"⚠️ El bot continuará ejecutándose en el próximo ciclo."
                )
    
    # Programar ejecución diaria a las 00:05 UTC
    if SCHEDULE_AVAILABLE:
        # Usar schedule si está disponible
        schedule.every().day.at("00:05").do(ejecutar_iteracion)
        logger.info("[BUCLE] Programación configurada: 00:05 UTC diario (usando schedule)")
        
        # Ejecutar inmediatamente la primera vez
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

