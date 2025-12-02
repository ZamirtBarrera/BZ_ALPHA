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
import sys
from datetime import datetime
from dotenv import load_dotenv

from src.core.logger_config import setup_logging
from src.core.notifications import enviar_mensaje_telegram, verificar_configuracion_telegram
from src.live_bot.controller import LiveTradingBot, ejecutar_modo_bucle, enviar_resumen_diario

# Configurar logger
logger = setup_logging()

# Cargar variables de entorno
load_dotenv()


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
  
  # Ejecutar en modo bucle 24/7
  python run_bot.py --asset btc_usd --loop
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
        # Crear instancia del bot
        bot = LiveTradingBot(
            asset_name=args.asset,
            strategy_name=args.strategy,
            paper=not args.live
        )
        
        # Inicializar el bot
        if not bot.inicializar():
            logger.error("❌ Error inicializando el bot")
            sys.exit(1)
        
        if args.loop:
            # Modo bucle: ejecutar una vez al día a las 00:05 UTC
            logger.info("🔄 Iniciando modo BUCLE (24/7)...")
            ejecutar_modo_bucle(bot, telegram_configurado)
        else:
            # Modo ejecución única
            logger.info("▶️ Ejecutando modo ÚNICO (una ejecución)...")
            resultado = bot.ejecutar_iteracion()
            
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
