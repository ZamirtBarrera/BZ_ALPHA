"""
BZ Alpha - Sistema de Notificaciones
Módulo para enviar notificaciones en tiempo real a través de Telegram.

Este módulo permite al bot comunicarse con el equipo durante su ejecución autónoma,
enviando alertas sobre inicio de ejecución, finalización exitosa, errores críticos,
y decisiones de trading importantes.
"""

import os
import re
import asyncio
from typing import Optional
from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()

# Variable global para rastrear si Telegram está configurado
_telegram_configurado = None


def verificar_configuracion_telegram() -> bool:
    """
    Verifica si las credenciales de Telegram están configuradas.
    
    Returns:
        True si están configuradas, False en caso contrario
    """
    global _telegram_configurado
    
    # Si ya verificamos antes, retornar resultado cacheado
    if _telegram_configurado is not None:
        return _telegram_configurado
    
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    chat_id = os.getenv('TELEGRAM_CHAT_ID')
    
    if not token or not chat_id:
        logger.warning("[TELEGRAM] Credenciales de Telegram no configuradas")
        logger.warning("[TELEGRAM] Para habilitar notificaciones, configure:")
        logger.warning("[TELEGRAM]   - TELEGRAM_BOT_TOKEN")
        logger.warning("[TELEGRAM]   - TELEGRAM_CHAT_ID")
        _telegram_configurado = False
        return False
    
    _telegram_configurado = True
    logger.info("[TELEGRAM] Credenciales de Telegram detectadas")
    return True


def _escape_markdown(text: str) -> str:
    r"""
    Escapa caracteres especiales para MarkdownV2 de Telegram.
    
    MarkdownV2 requiere que ciertos caracteres sean escapados con backslash
    para evitar errores de parsing. Esta función maneja automáticamente el escapado.
    
    Args:
        text: Texto que puede contener caracteres especiales
    
    Returns:
        Texto con todos los caracteres especiales escapados
    """
    # Lista de caracteres especiales en MarkdownV2
    # Según la documentación de Telegram Bot API
    caracteres_especiales = r'_*[]()~`>#+-=|{}.!'
    
    # Escapar cada carácter especial anteponiendo una barra invertida
    texto_escapado = re.sub(f'([{re.escape(caracteres_especiales)}])', r'\\\1', text)
    
    return texto_escapado


async def enviar_mensaje_telegram_async(mensaje: str, silencioso: bool = False) -> bool:
    """
    Función asíncrona que envía un mensaje a Telegram.
    
    Esta es la implementación interna que usa async/await para compatibilidad
    con python-telegram-bot v20+.
    
    Args:
        mensaje: Texto del mensaje a enviar
        silencioso: Si es True, no muestra notificación de sonido
    
    Returns:
        True si se envió exitosamente, False en caso contrario
    """
    try:
        # Verificar si Telegram está configurado
        if not verificar_configuracion_telegram():
            logger.debug(f"[TELEGRAM] Mensaje no enviado (no configurado): {mensaje[:50]}...")
            return False
        
        # Obtener credenciales de variables de entorno
        token = os.getenv('TELEGRAM_BOT_TOKEN')
        chat_id = os.getenv('TELEGRAM_CHAT_ID')
        
        # Importar la librería solo cuando se necesita
        try:
            from telegram import Bot
        except ImportError:
            logger.error("[TELEGRAM] La librería 'python-telegram-bot' no está instalada")
            logger.error("[TELEGRAM] Ejecute: pip install python-telegram-bot")
            return False
        
        # Crear instancia del bot
        bot = Bot(token=token)
        
        # Escapar caracteres especiales para MarkdownV2
        mensaje_escapado = _escape_markdown(mensaje)
        
        # Enviar mensaje (asíncrono)
        await bot.send_message(
            chat_id=chat_id,
            text=mensaje_escapado,
            parse_mode='MarkdownV2',
            disable_notification=silencioso
        )
        
        logger.info("[TELEGRAM] ✅ Mensaje enviado exitosamente")
        logger.debug(f"[TELEGRAM] Contenido: {mensaje[:100]}...")
        return True
        
    except Exception as e:
        # Capturar cualquier error y registrarlo, pero NO interrumpir la ejecución
        error_tipo = type(e).__name__
        logger.error(f"[TELEGRAM] ❌ Error enviando mensaje: {error_tipo} - {str(e)}")
        logger.debug(f"[TELEGRAM] Mensaje que intentaba enviar: {mensaje[:100]}...")
        return False


def enviar_mensaje_telegram(mensaje: str, silencioso: bool = False) -> bool:
    """
    Wrapper síncrono para enviar mensajes a Telegram.
    
    Esta función es la que se usa en todo el proyecto. Internamente ejecuta
    la versión asíncrona usando asyncio.run().
    
    Args:
        mensaje: Texto del mensaje a enviar (puede incluir emojis y formato Markdown)
        silencioso: Si es True, no muestra notificación de sonido en el dispositivo
    
    Returns:
        True si el mensaje se envió exitosamente, False en caso contrario
    """
    try:
        # Ejecutar la función asíncrona de forma síncrona
        return asyncio.run(enviar_mensaje_telegram_async(mensaje, silencioso))
    except Exception as e:
        error_tipo = type(e).__name__
        logger.error(f"[TELEGRAM] ❌ Error en wrapper síncrono: {error_tipo} - {str(e)}")
        return False


def enviar_notificacion_inicio(ticker: str, fecha_inicio: str, fecha_fin: str) -> bool:
    """
    Envía notificación de inicio de ejecución del pipeline.
    
    Args:
        ticker: Símbolo del activo analizado
        fecha_inicio: Fecha de inicio del análisis
        fecha_fin: Fecha de fin del análisis
    
    Returns:
        True si se envió exitosamente, False en caso contrario
    """
    mensaje = f"""
🚀 *BZ Alpha v1.2 - Iniciando Ejecución*

📊 *Activo:* {ticker}
📅 *Período:* {fecha_inicio} a {fecha_fin}
⚙️ *Sistema:* Walk-Forward Analysis + Optimización TSL

_El pipeline está en ejecución. Te notificaré cuando finalice._
    """.strip()
    
    return enviar_mensaje_telegram(mensaje, silencioso=False)


def enviar_notificacion_exito(ticker: str, rendimiento: float, sharpe: float, tsl_optimo: str) -> bool:
    """
    Envía notificación de finalización exitosa del pipeline.
    
    Args:
        ticker: Símbolo del activo analizado
        rendimiento: Rendimiento total obtenido (en porcentaje)
        sharpe: Sharpe Ratio obtenido
        tsl_optimo: Valor óptimo del Trailing Stop Loss
    
    Returns:
        True si se envió exitosamente, False en caso contrario
    """
    emoji_rendimiento = "🎉" if rendimiento > 100 else "✅"
    
    mensaje = f"""
{emoji_rendimiento} *BZ Alpha v1.2 - Pipeline Completado*

📊 *Activo:* {ticker}

*Resultados del Backtest:*
💰 Rendimiento: +{rendimiento:.2f}%
📈 Sharpe Ratio: {sharpe:.3f}
🛡️ TSL Óptimo: {tsl_optimo}

*Estado:*
✅ Modelo entrenado y guardado
✅ Gráficos generados
✅ Sistema listo para producción

📁 Revisa los archivos en: `models/` y `charts/`
    """.strip()
    
    return enviar_mensaje_telegram(mensaje, silencioso=False)


def enviar_notificacion_error(ticker: str, error_mensaje: str) -> bool:
    """
    Envía notificación de error crítico en el pipeline.
    
    Args:
        ticker: Símbolo del activo que se estaba analizando
        error_mensaje: Descripción breve del error
    
    Returns:
        True si se envió exitosamente, False en caso contrario
    """
    mensaje = f"""
🚨 *BZ Alpha v1.2 - ERROR CRÍTICO*

📊 *Activo:* {ticker}
❌ *Error:* {error_mensaje[:200]}

⚠️ *Acción Requerida:*
El pipeline ha fallado y requiere intervención manual.

🔍 Revisa los logs en: `logs/bz_alpha_errors.log`
    """.strip()
    
    return enviar_mensaje_telegram(mensaje, silencioso=False)


def enviar_notificacion_operacion(tipo_operacion: str, ticker: str, precio: float, 
                                  cantidad: Optional[float] = None) -> bool:
    """
    Envía notificación cuando se ejecuta una operación de trading.
    
    Esta función es útil para el bot en vivo (futuro).
    
    Args:
        tipo_operacion: 'COMPRA' o 'VENTA'
        ticker: Símbolo del activo
        precio: Precio de ejecución
        cantidad: Cantidad operada (opcional)
    
    Returns:
        True si se envió exitosamente, False en caso contrario
    """
    emoji = "🟢" if tipo_operacion.upper() == "COMPRA" else "🔴"
    
    mensaje_cantidad = f"Cantidad: {cantidad}" if cantidad else ""
    
    mensaje = f"""
{emoji} *BZ Alpha - {tipo_operacion.upper()}*

📊 *Activo:* {ticker}
💵 *Precio:* ${precio:,.2f}
{mensaje_cantidad}

⏰ *Hora:* {_obtener_timestamp()}
    """.strip()
    
    return enviar_mensaje_telegram(mensaje, silencioso=True)


def _obtener_timestamp() -> str:
    """
    Obtiene el timestamp actual formateado.
    
    Returns:
        String con fecha y hora actual
    """
    from datetime import datetime
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


# Función de prueba para verificar la configuración
def test_notificaciones() -> bool:
    """
    Función de prueba para verificar que las notificaciones funcionan.
    
    Envía un mensaje de prueba al chat configurado.
    
    Returns:
        True si el test fue exitoso, False en caso contrario
    """
    logger.info("[TELEGRAM] Ejecutando test de notificaciones...")
    
    mensaje_test = """
🧪 *BZ Alpha - Test de Notificaciones*

✅ Si recibes este mensaje, las notificaciones están configuradas correctamente.

El sistema puede ahora comunicarse contigo en tiempo real.
    """.strip()
    
    resultado = enviar_mensaje_telegram(mensaje_test)
    
    if resultado:
        logger.info("[TELEGRAM] ✅ Test de notificaciones exitoso")
    else:
        logger.error("[TELEGRAM] ❌ Test de notificaciones falló")
    
    return resultado

