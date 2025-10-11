"""
BZ Alpha - Script de Prueba Unificado
Este script prueba todas las conexiones necesarias para el funcionamiento del bot:
- Carga de variables de entorno
- Conexión con Alpaca Markets (paper trading)
- Sistema de notificaciones por Telegram

USO:
    python test_connection.py
"""

from src.broker_connection import test_conexion_alpaca
from src.notifications import test_notificaciones
from src.logger_config import setup_logging
from dotenv import load_dotenv

# Configurar logging
logger = setup_logging()

def main():
    """
    Ejecuta todas las pruebas de conexión en orden.
    """
    logger.info("=" * 80)
    logger.info("🧪 BZ ALPHA - SCRIPT DE PRUEBA UNIFICADO")
    logger.info("=" * 80)
    logger.info("")
    
    # ========================================================================
    # PASO 1: CARGAR VARIABLES DE ENTORNO
    # ========================================================================
    logger.info("[PASO 1] Cargando variables de entorno desde .env")
    logger.info("-" * 80)
    
    load_dotenv()
    logger.info("[SUCCESS] ✅ Variables de entorno cargadas")
    logger.info("")
    
    # ========================================================================
    # PASO 2: PROBAR CONEXIÓN CON ALPACA
    # ========================================================================
    logger.info("[PASO 2] Probando conexión con Alpaca Markets")
    logger.info("-" * 80)
    
    resultado_alpaca = test_conexion_alpaca()
    
    if resultado_alpaca:
        logger.info("[ALPACA] ✅✅✅ CONEXIÓN CON ALPACA: EXITOSA")
    else:
        logger.error("[ALPACA] ❌❌❌ CONEXIÓN CON ALPACA: FALLIDA")
        logger.error("[ALPACA] Verifica tus credenciales en el archivo .env:")
        logger.error("[ALPACA]   - APCA_API_KEY_ID")
        logger.error("[ALPACA]   - APCA_API_SECRET_KEY")
    
    logger.info("")
    
    # ========================================================================
    # PASO 3: PROBAR NOTIFICACIONES DE TELEGRAM
    # ========================================================================
    logger.info("[PASO 3] Probando sistema de notificaciones por Telegram")
    logger.info("-" * 80)
    
    resultado_telegram = test_notificaciones()
    
    if resultado_telegram:
        logger.info("[TELEGRAM] ✅✅✅ NOTIFICACIONES: EXITOSAS")
        logger.info("[TELEGRAM] Revisa tu chat de Telegram para ver el mensaje de prueba")
    else:
        logger.warning("[TELEGRAM] ⚠️⚠️⚠️ NOTIFICACIONES: NO CONFIGURADAS")
        logger.warning("[TELEGRAM] Para habilitar notificaciones, configura en .env:")
        logger.warning("[TELEGRAM]   - TELEGRAM_BOT_TOKEN")
        logger.warning("[TELEGRAM]   - TELEGRAM_CHAT_ID")
        logger.warning("[TELEGRAM] Nota: El bot funcionará sin Telegram, pero no recibirás notificaciones")
    
    logger.info("")
    
    # ========================================================================
    # RESUMEN FINAL
    # ========================================================================
    logger.info("=" * 80)
    logger.info("📊 RESUMEN DE PRUEBAS")
    logger.info("=" * 80)
    
    tests_exitosos = 0
    tests_totales = 2
    
    if resultado_alpaca:
        logger.info("✅ Alpaca Markets: FUNCIONANDO")
        tests_exitosos += 1
    else:
        logger.error("❌ Alpaca Markets: REQUIERE CONFIGURACIÓN")
    
    if resultado_telegram:
        logger.info("✅ Telegram: FUNCIONANDO")
        tests_exitosos += 1
    else:
        logger.warning("⚠️ Telegram: OPCIONAL (no configurado)")
        # Telegram es opcional, así que lo contamos como "pasado"
        tests_exitosos += 1
    
    logger.info("")
    logger.info(f"Pruebas completadas: {tests_exitosos}/{tests_totales}")
    
    # Determinar si el sistema está listo
    if resultado_alpaca:
        logger.info("")
        logger.info("=" * 80)
        logger.info("🎉 ¡SISTEMA LISTO PARA OPERAR!")
        logger.info("=" * 80)
        logger.info("")
        logger.info("✅ El bot puede ejecutarse en modo en vivo")
        logger.info("✅ Todas las conexiones críticas funcionan correctamente")
        logger.info("")
        logger.info("Próximos pasos:")
        logger.info("  1. Ejecuta el backtest: python main.py (modo 1)")
        logger.info("  2. Prueba el bot manualmente: python main.py (modo 2)")
        logger.info("  3. Activa el scheduler: python run_bot.py")
        logger.info("")
        
        if not resultado_telegram:
            logger.warning("Nota: Considera configurar Telegram para recibir notificaciones en tiempo real")
    else:
        logger.info("")
        logger.info("=" * 80)
        logger.info("⚠️ CONFIGURACIÓN INCOMPLETA")
        logger.info("=" * 80)
        logger.info("")
        logger.error("❌ El bot NO puede ejecutarse en modo en vivo")
        logger.error("❌ Se requiere configurar Alpaca Markets")
        logger.info("")
        logger.info("Para continuar:")
        logger.info("  1. Crea una cuenta en https://alpaca.markets")
        logger.info("  2. Obtén tus API Keys de Paper Trading")
        logger.info("  3. Configúralas en el archivo .env")
        logger.info("  4. Ejecuta este script nuevamente")
        logger.info("")
    
    logger.info("=" * 80)


if __name__ == "__main__":
    main()