"""
BZ Alpha - Script de Ejecución Automática
Este script mantiene el bot en ejecución continua y programa la ejecución
automática de la lógica de trading todos los días a una hora específica.

USO:
    python run_bot.py --asset btc_usd --strategy btc_swing_v1

El script permanecerá en ejecución indefinidamente, ejecutando el bot
diariamente a la hora programada (por defecto 17:00 hora del Este / 21:00 UTC).

Para detener el bot: Ctrl+C (o cerrar la terminal)
"""

import schedule
import time
from datetime import datetime, timedelta
import sys
import os
import argparse

# Añadir el directorio actual al path para poder importar main
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Importar la función del bot y el sistema de logging
from main import ejecutar_bot_en_vivo
from dotenv import load_dotenv
from src.core.logger_config import setup_logging
from src.core.notifications import enviar_mensaje_telegram

# Configurar logger
logger = setup_logging()

# ============================================================================
# CONFIGURACIÓN DEL SCHEDULER
# ============================================================================

# Cargar variables de entorno
load_dotenv()

# Hora de ejecución diaria (formato 24 horas)
# Nota: Esta hora es en la zona horaria LOCAL de tu sistema
HORA_EJECUCION = "17:00"  # 5:00 PM hora local

# Para configurar zona horaria específica, instala pytz y ajusta según necesites
# from pytz import timezone
# ET = timezone('America/New_York')


def ejecutar_bot_con_manejo_errores(asset_name: str, strategy_name: str):
    """
    Wrapper que ejecuta el bot con manejo robusto de errores.
    
    Esta función envuelve la ejecución del bot para asegurar que
    si ocurre un error, el scheduler pueda continuar funcionando
    y el bot se ejecutará nuevamente al día siguiente.
    
    Args:
        asset_name: Nombre del activo a operar
        strategy_name: Nombre de la estrategia a utilizar
    """
    try:
        logger.info("=" * 80)
        logger.info("🤖 SCHEDULER: Iniciando ejecución programada del bot")
        logger.info("=" * 80)
        logger.info(f"[SCHEDULER] Activo: {asset_name}")
        logger.info(f"[SCHEDULER] Estrategia: {strategy_name}")
        logger.info(f"[SCHEDULER] Hora de ejecución: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Ejecutar el bot en vivo
        ejecutar_bot_en_vivo(asset_name=asset_name, strategy_name=strategy_name)
        
        logger.info("=" * 80)
        logger.info("✅ SCHEDULER: Ejecución programada completada exitosamente")
        logger.info("=" * 80)
        logger.info(f"[SCHEDULER] Próxima ejecución programada: Mañana a las {HORA_EJECUCION}")
        
    except KeyboardInterrupt:
        # Si el usuario interrumpe con Ctrl+C, propagar la excepción
        logger.warning("[SCHEDULER] ⚠️ Interrupción del usuario detectada")
        raise
        
    except Exception as e:
        # Capturar cualquier otro error y registrarlo
        logger.error("=" * 80)
        logger.error("❌ SCHEDULER: Error durante la ejecución programada")
        logger.error("=" * 80)
        logger.error(f"[SCHEDULER] Error: {str(e)}")
        logger.error(f"[SCHEDULER] Tipo: {type(e).__name__}")
        
        import traceback
        logger.error(f"[SCHEDULER] Traceback:\n{traceback.format_exc()}")
        
        # Notificar el error por Telegram
        try:
            enviar_mensaje_telegram(
                f"🚨 *BZ Alpha - Error en Ejecución Programada*\n\n"
                f"📊 *Activo:* {asset_name}\n"
                f"⚙️ *Estrategia:* {strategy_name}\n"
                f"❌ *Error:* {str(e)[:150]}\n\n"
                f"🔄 El bot intentará ejecutarse nuevamente mañana a las {HORA_EJECUCION}.\n\n"
                f"🔍 Revisa los logs para más detalles."
            )
        except:
            pass  # Si falla la notificación, continuar de todos modos
        
        logger.info(f"[SCHEDULER] El scheduler continuará activo. Próxima ejecución: Mañana a las {HORA_EJECUCION}")


def iniciar_scheduler(asset_name: str, strategy_name: str):
    """
    Configura e inicia el scheduler para ejecución automática diaria.
    
    El scheduler permanecerá activo indefinidamente hasta que:
    - El usuario lo detenga con Ctrl+C
    - Ocurra un error crítico del sistema
    - Se cierre la terminal
    
    Args:
        asset_name: Nombre del activo a operar
        strategy_name: Nombre de la estrategia a utilizar
    """
    logger.info("=" * 80)
    logger.info("🚀 BZ ALPHA - SISTEMA DE EJECUCIÓN AUTOMÁTICA")
    logger.info("=" * 80)
    logger.info(f"[SCHEDULER] Versión: BZ Alpha v1.2 (Multi-Asset)")
    logger.info(f"[SCHEDULER] Activo: {asset_name}")
    logger.info(f"[SCHEDULER] Estrategia: {strategy_name}")
    logger.info(f"[SCHEDULER] Modo: Trading Automatizado")
    logger.info(f"[SCHEDULER] Hora programada: {HORA_EJECUCION} (hora local)")
    logger.info(f"[SCHEDULER] Frecuencia: Diaria")
    
    # Notificar inicio del scheduler
    enviar_mensaje_telegram(
        f"🚀 *BZ Alpha - Scheduler Iniciado*\n\n"
        f"📊 *Activo:* {asset_name}\n"
        f"⚙️ *Estrategia:* {strategy_name}\n"
        f"⏰ *Hora programada:* {HORA_EJECUCION} diario\n"
        f"🤖 *Estado:* Activo y esperando\n"
        f"📅 *Próxima ejecución:* Hoy a las {HORA_EJECUCION}\n\n"
        f"El bot se ejecutará automáticamente todos los días.\n"
        f"_Puedes cerrar este mensaje._"
    )
    
    # Configurar la tarea programada
    schedule.every().day.at(HORA_EJECUCION).do(
        ejecutar_bot_con_manejo_errores, 
        asset_name=asset_name, 
        strategy_name=strategy_name
    )
    
    logger.info(f"[SCHEDULER] ✅ Tarea programada configurada exitosamente")
    logger.info(f"[SCHEDULER] El bot se ejecutará automáticamente cada día a las {HORA_EJECUCION}")
    logger.info("")
    logger.info("=" * 80)
    logger.info("⏰ ESPERANDO PRÓXIMA EJECUCIÓN PROGRAMADA")
    logger.info("=" * 80)
    logger.info(f"[SCHEDULER] Para detener el bot: Presiona Ctrl+C")
    logger.info(f"[SCHEDULER] El scheduler está activo y monitoreando...")
    logger.info("")
    
    # Calcular tiempo hasta la próxima ejecución
    ahora = datetime.now()
    hora_objetivo = datetime.strptime(HORA_EJECUCION, "%H:%M").time()
    proxima_ejecucion = datetime.combine(ahora.date(), hora_objetivo)
    
    # Si la hora ya pasó hoy, programar para mañana
    if ahora.time() > hora_objetivo:
        proxima_ejecucion += timedelta(days=1)
    
    tiempo_restante = proxima_ejecucion - ahora
    horas = int(tiempo_restante.total_seconds() // 3600)
    minutos = int((tiempo_restante.total_seconds() % 3600) // 60)
    
    logger.info(f"[SCHEDULER] ⏳ Tiempo hasta próxima ejecución: {horas}h {minutos}m")
    logger.info(f"[SCHEDULER] 📅 Fecha y hora de próxima ejecución: {proxima_ejecucion.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("")
    
    # Contador para logging periódico
    contador_ciclos = 0
    LOG_CADA_N_CICLOS = 3600  # Log cada hora (3600 segundos)
    
    try:
        # Bucle principal - mantener el scheduler activo indefinidamente
        while True:
            # Verificar y ejecutar tareas pendientes
            schedule.run_pending()
            
            # Log periódico para confirmar que el scheduler está vivo
            contador_ciclos += 1
            if contador_ciclos >= LOG_CADA_N_CICLOS:
                logger.info(f"[SCHEDULER] ❤️ Heartbeat: Scheduler activo - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                logger.info(f"[SCHEDULER] Activo: {asset_name} | Estrategia: {strategy_name}")
                logger.info(f"[SCHEDULER] Próxima ejecución: {proxima_ejecucion.strftime('%Y-%m-%d %H:%M:%S')}")
                contador_ciclos = 0
            
            # Dormir 1 segundo antes de verificar nuevamente
            time.sleep(1)
            
    except KeyboardInterrupt:
        logger.info("")
        logger.info("=" * 80)
        logger.info("🛑 SCHEDULER DETENIDO POR EL USUARIO")
        logger.info("=" * 80)
        logger.info("[SCHEDULER] El bot ha sido detenido manualmente")
        logger.info(f"[SCHEDULER] Para reactivar, ejecute nuevamente: python run_bot.py --asset {asset_name} --strategy {strategy_name}")
        
        # Notificar detención
        enviar_mensaje_telegram(
            f"🛑 *BZ Alpha - Scheduler Detenido*\n\n"
            f"El bot ha sido detenido manualmente.\n\n"
            f"*Configuración:*\n"
            f"📊 Activo: {asset_name}\n"
            f"⚙️ Estrategia: {strategy_name}\n\n"
            f"Para reactivarlo, ejecuta:\n"
            f"`python run_bot.py --asset {asset_name} --strategy {strategy_name}`"
        )
        
    except Exception as e:
        logger.critical("=" * 80)
        logger.critical("💥 ERROR CRÍTICO DEL SCHEDULER")
        logger.critical("=" * 80)
        logger.critical(f"[SCHEDULER] Error crítico: {str(e)}")
        logger.critical(f"[SCHEDULER] El scheduler se detendrá")
        
        import traceback
        logger.critical(traceback.format_exc())
        
        # Notificar error crítico
        enviar_mensaje_telegram(
            f"💥 *BZ Alpha - Scheduler Crítico*\n\n"
            f"❌ El scheduler ha fallado y se detendrá.\n\n"
            f"📊 *Activo:* {asset_name}\n"
            f"⚙️ *Estrategia:* {strategy_name}\n"
            f"❌ *Error:* {str(e)[:100]}\n\n"
            f"🔧 Se requiere intervención manual.\n"
            f"Revisa los logs y reinicia el scheduler."
        )
        
        raise


def main():
    """
    Punto de entrada principal del script de scheduling.
    """
    parser = argparse.ArgumentParser(
        description='BZ Alpha - Script de Ejecución Automática (Multi-Asset)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  # Ejecutar scheduler para BTC con estrategia por defecto
  python run_bot.py --asset btc_usd
  
  # Ejecutar con activo y estrategia personalizada
  python run_bot.py --asset eth_usd --strategy eth_swing_v1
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
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("  BZ ALPHA v1.2 - Sistema de Trading Automatizado (Multi-Asset)")
    print("=" * 80)
    print()
    print("  🤖 Iniciando scheduler de ejecución automática...")
    print()
    print("  ⚙️  Configuración:")
    print(f"     - Activo: {args.asset}")
    print(f"     - Estrategia: {args.strategy}")
    print(f"     - Ejecución diaria a las {HORA_EJECUCION}")
    print(f"     - Modo: Paper Trading en Alpaca")
    print(f"     - Notificaciones: Telegram")
    print()
    print("  ⏰ El bot se ejecutará automáticamente cada día.")
    print("  📊 Los resultados se enviarán por Telegram y se guardarán en logs/")
    print()
    print("  Para detener: Ctrl+C")
    print("=" * 80)
    print()
    
    # Iniciar el scheduler
    iniciar_scheduler(asset_name=args.asset, strategy_name=args.strategy)


if __name__ == "__main__":
    main()
