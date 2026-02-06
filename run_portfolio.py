"""
BZ Alpha - Ejecutor de Portafolio Multidivisa
Script maestro que gestiona trading para múltiples activos de forma secuencial y consolidada.

USO:
    python run_portfolio.py              # Ejecutar una vez
    python run_portfolio.py --loop       # Ejecutar en modo bucle 24/7 (00:10 UTC)

El script:
1. Escanea todos los activos disponibles en src/config/assets/
2. Ejecuta la lógica de trading para cada activo secuencialmente
3. Acumula los resultados en categorías (COMPRAS, VENTAS, MANTENER, ERRORES)
4. Envía UN ÚNICO mensaje consolidado a Telegram al final del ciclo
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

from src.core.logger_config import setup_logging
from src.core.notifications import enviar_mensaje_telegram, verificar_configuracion_telegram
from src.core.risk_manager import RiskManager
from src.config.settings import ACTIVE_TICKERS, TIER_1_ASSETS, TIER_2_ASSETS, TIER_3_ASSETS
from src.live_bot.controller import LiveTradingBot

# Configurar logger
logger = setup_logging()

# Cargar variables de entorno
load_dotenv()

# Instancia global de RiskManager para gestión de capital basada en Tiers
risk_manager = RiskManager()


# ============================================================================
# CONFIGURACIÓN
# ============================================================================

# Directorios donde buscar configuraciones (orden de prioridad)
ASSETS_DIRS = [
    'src/config/assets',  # Nuevo directorio (preferido)
    'config/assets',      # Directorio existente (fallback)
]

# Estrategia por defecto
DEFAULT_STRATEGY = 'btc_swing_v1'

# Hora de ejecución diaria (UTC)
# 15:30 ET (Eastern Time) = 19:30 UTC (durante horario de verano EDT)
# 15:30 ET (Eastern Time) = 20:30 UTC (durante horario estándar EST)
# Usamos 19:30 UTC para operar al cierre de mercado (15:30 ET durante horario de verano)
# NOTA: Durante horario estándar (nov-mar), ajustar manualmente a 20:30 UTC si es necesario
HORA_EJECUCION = "19:30"


# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================

def find_assets_directory() -> Optional[Path]:
    """
    Busca el directorio de activos, priorizando src/config/assets.
    
    Returns:
        Path al directorio de activos si existe, None en caso contrario
    """
    for dir_path in ASSETS_DIRS:
        path = Path(dir_path)
        if path.exists() and path.is_dir():
            logger.info(f"[PORTFOLIO] ✅ Directorio encontrado: {dir_path}")
            return path
    
    logger.error(f"[PORTFOLIO] ❌ No se encontró ningún directorio de activos en: {ASSETS_DIRS}")
    return None


def scan_asset_files(assets_dir: Path) -> List[str]:
    """
    Escanea el directorio de activos y extrae los nombres de los archivos de configuración.
    
    Args:
        assets_dir: Directorio donde están los archivos de configuración
    
    Returns:
        Lista de nombres de activos (sin extensión .py y sin __init__)
    """
    asset_files = []
    
    # Buscar todos los archivos .py
    for file_path in assets_dir.glob('*.py'):
        filename = file_path.stem  # Nombre sin extensión
        
        # Excluir __init__.py
        if filename == '__init__':
            continue
        
        asset_files.append(filename)
    
    # Ordenar alfabéticamente
    asset_files.sort()
    
    logger.info(f"[PORTFOLIO] 📁 Archivos de configuración encontrados: {len(asset_files)}")
    return asset_files


def determinar_tier_ticker(ticker: str) -> Optional[str]:
    """
    Determina a qué Tier pertenece un ticker.
    
    Args:
        ticker: Ticker del activo (ej: 'SOL-USD', 'TSLA')
    
    Returns:
        String con el tier ('TIER_1', 'TIER_2', 'TIER_3') o None si no está en ningún tier
    """
    if ticker in TIER_1_ASSETS:
        return 'TIER_1'
    elif ticker in TIER_2_ASSETS:
        return 'TIER_2'
    elif ticker in TIER_3_ASSETS:
        return 'TIER_3'
    else:
        return None


def ejecutar_trading_activo(asset_name: str, strategy: str = DEFAULT_STRATEGY, 
                           paper: bool = True) -> Dict[str, Any]:
    """
    Ejecuta la lógica de trading para un activo específico.
    
    Ahora incluye validación de Tier y cálculo de capital basado en Quality-Weighted Portfolio.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
        strategy: Nombre de la estrategia a usar
        paper: Si es True, usa paper trading
    
    Returns:
        Diccionario con el resultado de la ejecución
    """
    # Convertir nombre de activo a ticker
    ticker = asset_name.upper().replace('_', '-')
    
    logger.info(f"[PORTFOLIO] 🚀 Procesando activo: {asset_name} ({ticker})")
    
    resultado = {
        'asset_name': asset_name,
        'exito': False,
        'decision': 'ERROR',
        'ticker': ticker,
        'precio_actual': 0,
        'error': None
    }
    
    try:
        # Validar que el ticker esté en algún Tier
        tier = determinar_tier_ticker(ticker)
        if tier is None:
            skip_msg = f"Ticker '{ticker}' no está en ningún Tier configurado. Saltando..."
            logger.warning(f"[PORTFOLIO] ⏭️ [SKIP] {skip_msg}")
            resultado.update({
                'exito': True,
                'decision': 'SKIPPED (no en Tier)',
                'error': skip_msg
            })
            return resultado
        
        # Obtener información de cuenta para calcular capital asignado
        try:
            from src.core.broker_connection import AlpacaConnection
            alpaca_conn = AlpacaConnection(paper=paper)
            if alpaca_conn.conectar():
                info_cuenta = alpaca_conn.obtener_informacion_cuenta()
                if info_cuenta:
                    total_equity = float(info_cuenta.get('equity', 0.0))
                    monto_inversion = risk_manager.calcular_tamano_posicion(ticker, total_equity)
                    
                    if monto_inversion <= 0:
                        skip_msg = f"Capital asignado para '{ticker}' es $0.00 (insuficiente o no en Tier válido). Saltando..."
                        logger.warning(f"[PORTFOLIO] ⏭️ [SKIP] {skip_msg}")
                        resultado.update({
                            'exito': True,
                            'decision': 'SKIPPED (sin capital)',
                            'error': skip_msg
                        })
                        return resultado
                    
                    tier_label = {'TIER_1': 'Elite', 'TIER_2': 'Strong', 'TIER_3': 'Speculative'}.get(tier, tier)
                    logger.info(f"[PORTFOLIO] 📊 Analizando {ticker} ({tier_label}) | Capital Asignado: ${monto_inversion:,.2f}")
                else:
                    logger.warning(f"[PORTFOLIO] ⚠️ No se pudo obtener información de cuenta, continuando sin validación de capital")
            else:
                logger.warning(f"[PORTFOLIO] ⚠️ No se pudo conectar a Alpaca, continuando sin validación de capital")
        except Exception as e:
            logger.warning(f"[PORTFOLIO] ⚠️ Error obteniendo información de cuenta: {str(e)}, continuando...")
        
        # Crear instancia del bot
        bot = LiveTradingBot(
            asset_name=asset_name,
            strategy_name=strategy,
            paper=paper
        )
        
        # Inicializar el bot
        if not bot.inicializar():
            error_msg = f"Error inicializando bot para {asset_name}"
            logger.error(f"[PORTFOLIO] ❌ {error_msg}")
            resultado['error'] = error_msg
            return resultado
        
        # Ejecutar iteración
        resumen = bot.ejecutar_iteracion()
        
        if resumen and resumen.get('exito'):
            logger.info(f"[PORTFOLIO] ✅ {asset_name}: {resumen.get('decision', 'Completado')}")
            resultado.update({
                'exito': True,
                'decision': resumen.get('decision', 'SIN ACCIÓN'),
                'ticker': resumen.get('ticker', resultado['ticker']),
                'precio_actual': resumen.get('precio_actual', 0),
                'prediccion': resumen.get('prediccion', -1),
                'en_posicion': resumen.get('en_posicion', False),
                'adx': resumen.get('adx'),
            })
        else:
            error_msg = resumen.get('error', 'Error desconocido') if resumen else 'Error desconocido'
            logger.error(f"[PORTFOLIO] ❌ {asset_name}: {error_msg}")
            resultado['error'] = error_msg
        
        return resultado
        
    except Exception as e:
        error_msg = f"Excepción no manejada: {str(e)}"
        logger.error(f"[PORTFOLIO] ❌ {asset_name}: {error_msg}", exc_info=True)
        resultado['error'] = error_msg
        return resultado


def categorizar_resultado(resultado: Dict[str, Any]) -> str:
    """
    Categoriza un resultado según la decisión tomada.
    
    Args:
        resultado: Diccionario con el resultado de la ejecución
    
    Returns:
        Categoría: 'COMPRA', 'VENTA', 'MANTENER', 'BLOQUEADO', 'SKIPPED', 'ERROR'
    """
    if not resultado.get('exito', False):
        return 'ERROR'
    
    decision = resultado.get('decision', '').upper()
    
    if 'SKIPPED' in decision:
        return 'SKIPPED'
    elif 'COMPRA' in decision:
        return 'COMPRA'
    elif 'VENTA' in decision:
        return 'VENTA'
    elif 'BLOQUEADO' in decision:
        return 'BLOQUEADO'
    elif 'MANTENER' in decision:
        return 'MANTENER'
    else:
        return 'MANTENER'  # Default


def ejecutar_ciclo_portfolio(strategy: str = DEFAULT_STRATEGY, paper: bool = True) -> Dict[str, List[Dict[str, Any]]]:
    """
    Ejecuta un ciclo completo del portafolio procesando todos los activos.
    
    Args:
        strategy: Nombre de la estrategia a usar
        paper: Si es True, usa paper trading
    
    Returns:
        Diccionario con resultados categorizados:
        {
            'COMPRA': [...],
            'VENTA': [...],
            'MANTENER': [...],
            'BLOQUEADO': [...],
            'ERROR': [...]
        }
    """
    # Buscar directorio de activos
    assets_dir = find_assets_directory()
    if assets_dir is None:
        logger.error("[PORTFOLIO] ❌ No se puede continuar sin directorio de activos")
        return {
            'COMPRA': [],
            'VENTA': [],
            'MANTENER': [],
            'BLOQUEADO': [],
            'SKIPPED': [],
            'ERROR': [{'asset_name': 'ERROR', 'error': 'No se encontró directorio de activos'}]
        }
    
    # Escanear archivos
    asset_files = scan_asset_files(assets_dir)
    
    if not asset_files:
        logger.warning("[PORTFOLIO] ⚠️ No se encontraron archivos de configuración")
        return {
            'COMPRA': [],
            'VENTA': [],
            'MANTENER': [],
            'BLOQUEADO': [],
            'SKIPPED': [],
            'ERROR': []
        }
    
    logger.info(f"[PORTFOLIO] 📊 Total de activos a procesar: {len(asset_files)}")
    logger.info(f"[PORTFOLIO] 🎯 Estrategia: {strategy}")
    logger.info(f"[PORTFOLIO] 💼 Modo: {'Paper Trading' if paper else 'CUENTA REAL'}")
    logger.info("=" * 80)
    
    # Diccionario para acumular resultados por categoría
    resultados = {
        'COMPRA': [],
        'VENTA': [],
        'MANTENER': [],
        'BLOQUEADO': [],
        'SKIPPED': [],
        'ERROR': []
    }
    
    # Procesar cada activo secuencialmente
    for i, asset_name in enumerate(asset_files, 1):
        logger.info(f"\n[PORTFOLIO] [{i}/{len(asset_files)}] Procesando: {asset_name}")
        logger.info("-" * 80)
        
        resultado = ejecutar_trading_activo(asset_name, strategy, paper)
        
        # Categorizar y agregar al diccionario
        categoria = categorizar_resultado(resultado)
        resultados[categoria].append(resultado)
        
        logger.info("-" * 80)
        
        # Pequeña pausa entre activos para no saturar la API
        if i < len(asset_files):
            time.sleep(2)
    
    return resultados


def generar_mensaje_consolidado(resultados: Dict[str, List[Dict[str, Any]]]) -> str:
    """
    Genera un mensaje consolidado con todos los resultados del ciclo.
    
    Args:
        resultados: Diccionario con resultados categorizados
    
    Returns:
        Mensaje formateado para Telegram
    """
    fecha_hora = datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')
    
    # Contar totales
    total_activos = sum(len(v) for v in resultados.values())
    
    mensaje = f"📊 *BZ Alpha - Resumen del Portafolio*\n\n"
    mensaje += f"⏰ *Fecha/Hora:* {fecha_hora}\n"
    mensaje += f"📈 *Total de activos:* {total_activos}\n\n"
    
    # COMPRAS
    if resultados['COMPRA']:
        compras = [r['ticker'] for r in resultados['COMPRA']]
        mensaje += f"🟢 *COMPRAS:* {', '.join(compras)}\n"
    
    # VENTAS
    if resultados['VENTA']:
        ventas = [r['ticker'] for r in resultados['VENTA']]
        mensaje += f"🔴 *VENTAS:* {', '.join(ventas)}\n"
    
    # MANTENER
    if resultados['MANTENER']:
        mantener = [r['ticker'] for r in resultados['MANTENER']]
        mensaje += f"⚪ *MANTENER:* {', '.join(mantener)}\n"
    
    # BLOQUEADOS
    if resultados['BLOQUEADO']:
        bloqueados = [r['ticker'] for r in resultados['BLOQUEADO']]
        mensaje += f"🚫 *BLOQUEADOS:* {', '.join(bloqueados)}\n"
    
    # SKIPPED (Activos no tradeables)
    if resultados.get('SKIPPED'):
        skipped = [r['ticker'] for r in resultados['SKIPPED']]
        mensaje += f"⏭️ *OMITIDOS:* {', '.join(skipped)}\n"
    
    # ERRORES
    if resultados['ERROR']:
        errores = [f"{r['ticker']}" for r in resultados['ERROR']]
        mensaje += f"❌ *ERRORES:* {', '.join(errores)}\n"
    
    # Resumen numérico
    mensaje += f"\n*Resumen:*\n"
    mensaje += f"🟢 Compras: {len(resultados['COMPRA'])}\n"
    mensaje += f"🔴 Ventas: {len(resultados['VENTA'])}\n"
    mensaje += f"⚪ Mantener: {len(resultados['MANTENER'])}\n"
    mensaje += f"🚫 Bloqueados: {len(resultados['BLOQUEADO'])}\n"
    mensaje += f"⏭️ Omitidos: {len(resultados.get('SKIPPED', []))}\n"
    mensaje += f"❌ Errores: {len(resultados['ERROR'])}\n"
    
    return mensaje


def ejecutar_modo_bucle(strategy: str = DEFAULT_STRATEGY, paper: bool = True, 
                       telegram_configurado: bool = False) -> None:
    """
    Ejecuta el portafolio en modo bucle 24/7.
    
    El portafolio se ejecutará una vez al día a la hora especificada en HORA_EJECUCION (UTC).
    
    Args:
        strategy: Nombre de la estrategia a usar
        paper: Si es True, usa paper trading
        telegram_configurado: Si Telegram está configurado
    """
    # Intentar importar schedule, si no está disponible, usar cálculo manual
    try:
        import schedule
        SCHEDULE_AVAILABLE = True
    except ImportError:
        SCHEDULE_AVAILABLE = False
    
    logger.info("=" * 80)
    logger.info("🔄 MODO BUCLE ACTIVADO - Portafolio ejecutándose 24/7")
    logger.info("=" * 80)
    logger.info(f"[BUCLE] El portafolio ejecutará una vez al día a las {HORA_EJECUCION} UTC")
    logger.info(f"[BUCLE] Presiona Ctrl+C para detener el portafolio")
    logger.info("=" * 80)
    
    def ejecutar_ciclo():
        """Función que se ejecuta en cada ciclo del bucle"""
        try:
            logger.info("\n" + "=" * 80)
            logger.info(f"[BUCLE] Ejecutando ciclo de portafolio - {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
            logger.info("=" * 80)
            
            # Ejecutar ciclo completo
            resultados = ejecutar_ciclo_portfolio(strategy, paper)
            
            # Generar y enviar mensaje consolidado
            if telegram_configurado:
                mensaje = generar_mensaje_consolidado(resultados)
                enviar_mensaje_telegram(mensaje, silencioso=False)
            
            # Imprimir resumen en logs
            logger.info("\n" + "=" * 80)
            logger.info("✅ CICLO DE PORTAFOLIO COMPLETADO")
            logger.info("=" * 80)
            logger.info(f"🟢 Compras: {len(resultados['COMPRA'])}")
            logger.info(f"🔴 Ventas: {len(resultados['VENTA'])}")
            logger.info(f"⚪ Mantener: {len(resultados['MANTENER'])}")
            logger.info(f"🚫 Bloqueados: {len(resultados['BLOQUEADO'])}")
            logger.info(f"⏭️ Omitidos: {len(resultados.get('SKIPPED', []))}")
            logger.info(f"❌ Errores: {len(resultados['ERROR'])}")
            logger.info("=" * 80)
            
        except Exception as e:
            logger.error(f"[BUCLE] ❌ Error crítico en ciclo: {str(e)}", exc_info=True)
            
            # Enviar notificación de error crítico
            if telegram_configurado:
                enviar_mensaje_telegram(
                    f"🚨 *BZ Alpha - Error Crítico en Portafolio*\n\n"
                    f"❌ *Error:* {str(e)[:200]}\n"
                    f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
                    f"⚠️ El portafolio continuará ejecutándose en el próximo ciclo."
                )
    
    # Programar ejecución diaria
    if SCHEDULE_AVAILABLE:
        # Usar schedule si está disponible
        schedule.every().day.at(HORA_EJECUCION).do(ejecutar_ciclo)
        logger.info(f"[BUCLE] Programación configurada: {HORA_EJECUCION} UTC diario (usando schedule)")
        
        # Ejecutar inmediatamente la primera vez
        logger.info("[BUCLE] Ejecutando primer ciclo inmediatamente...")
        ejecutar_ciclo()
        
        # Bucle principal
        logger.info("[BUCLE] Entrando en bucle de espera...")
        while True:
            schedule.run_pending()
            time.sleep(60)  # Verificar cada minuto
    else:
        # Fallback: cálculo manual de tiempo
        logger.warning("[BUCLE] ⚠️ Librería 'schedule' no disponible, usando cálculo manual")
        logger.warning("[BUCLE] Instale con: pip install schedule")
        logger.info("[BUCLE] Ejecutando primer ciclo inmediatamente...")
        ejecutar_ciclo()
        
        # Parsear hora de ejecución
        hora_str, minuto_str = HORA_EJECUCION.split(':')
        hora_obj = int(hora_str)
        minuto_obj = int(minuto_str)
        
        # Bucle manual
        logger.info(f"[BUCLE] Entrando en bucle de espera (verificación cada hora para {HORA_EJECUCION} UTC)...")
        while True:
            try:
                # Obtener hora actual en UTC
                ahora_utc = datetime.utcnow()
                hora_actual = ahora_utc.hour
                minuto_actual = ahora_utc.minute
                
                # Verificar si es la hora de ejecución
                if hora_actual == hora_obj and minuto_actual == minuto_obj:
                    ejecutar_ciclo()
                    # Esperar 1 hora para evitar ejecuciones múltiples
                    time.sleep(3600)
                else:
                    # Esperar 1 minuto antes de verificar de nuevo
                    time.sleep(60)
                    
            except KeyboardInterrupt:
                logger.info("\n[BUCLE] Deteniendo portafolio por interrupción del usuario...")
                if telegram_configurado:
                    enviar_mensaje_telegram(
                        f"🛑 *BZ Alpha - Portafolio Detenido*\n\n"
                        f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
                        f"El portafolio ha sido detenido manualmente."
                    )
                break
            except Exception as e:
                logger.error(f"[BUCLE] Error en bucle: {str(e)}")
                time.sleep(60)  # Esperar antes de reintentar


def main():
    """
    Función principal del ejecutor de portafolio.
    """
    parser = argparse.ArgumentParser(
        description='BZ Alpha - Ejecutor de Portafolio Multidivisa',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  # Ejecutar portafolio una vez (procesa todos los activos)
  python run_portfolio.py
  
  # Ejecutar en modo bucle 24/7 (ejecuta una vez al día a las 00:10 UTC)
  python run_portfolio.py --loop
  
  # Ejecutar con estrategia personalizada
  python run_portfolio.py --strategy eth_swing_v1
  
  # Ejecutar en cuenta real (¡CUIDADO!)
  python run_portfolio.py --live
        """
    )
    
    parser.add_argument(
        '--strategy',
        type=str,
        default=DEFAULT_STRATEGY,
        help=f'Nombre de la estrategia a utilizar (default: {DEFAULT_STRATEGY})'
    )
    
    parser.add_argument(
        '--live',
        action='store_true',
        help='Usar cuenta REAL en lugar de paper trading (¡CUIDADO! Usa dinero real)'
    )
    
    parser.add_argument(
        '--loop',
        action='store_true',
        help=f'Ejecutar en modo bucle 24/7. El portafolio ejecutará una vez al día a las {HORA_EJECUCION} UTC'
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("  BZ ALPHA - Ejecutor de Portafolio Multidivisa")
    print("=" * 80)
    print()
    print("  🤖 Iniciando ejecución de portafolio...")
    print()
    print("  ⚙️  Configuración:")
    print(f"     - Estrategia: {args.strategy}")
    print(f"     - Modo: {'CUENTA REAL ⚠️' if args.live else 'Paper Trading'}")
    print(f"     - Bucle: {'SÍ (24/7)' if args.loop else 'NO (una ejecución)'}")
    if args.loop:
        print(f"     - Hora ejecución: {HORA_EJECUCION} UTC diario")
    print()
    print("  📊 El portafolio procesará todos los activos encontrados:")
    print("     1. Escaneará activos en src/config/assets/")
    print("     2. Ejecutará trading para cada activo secuencialmente")
    print("     3. Consolidará resultados en un único reporte")
    print("     4. Enviará mensaje consolidado a Telegram")
    if args.loop:
        print()
        print("  🔄 Modo Bucle activado:")
        print(f"     - El portafolio se ejecutará una vez al día a las {HORA_EJECUCION} UTC")
        print("     - Presiona Ctrl+C para detener el portafolio")
    print()
    print("=" * 80)
    print()
    
    # Verificar configuración de Telegram
    telegram_configurado = verificar_configuracion_telegram()
    if not telegram_configurado:
        logger.warning("[TELEGRAM] ⚠️ Telegram no configurado. Las notificaciones no se enviarán.")
        logger.warning("[TELEGRAM] Configure TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID en .env")
    
    # Enviar notificación de inicio
    if telegram_configurado and not args.loop:
        enviar_mensaje_telegram(
            f"🚀 *BZ Alpha - Portafolio Iniciado*\n\n"
            f"⚙️ *Estrategia:* {args.strategy}\n"
            f"💼 *Modo:* {'CUENTA REAL ⚠️' if args.live else 'Paper Trading'}\n"
            f"🔄 *Bucle:* NO\n"
            f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )
    
    # Ejecutar
    try:
        if args.loop:
            # Modo bucle: ejecutar una vez al día
            logger.info("🔄 Iniciando modo BUCLE (24/7)...")
            ejecutar_modo_bucle(args.strategy, not args.live, telegram_configurado)
        else:
            # Modo ejecución única
            logger.info("▶️ Ejecutando modo ÚNICO (una ejecución)...")
            resultados = ejecutar_ciclo_portfolio(args.strategy, not args.live)
            
            # Generar y enviar mensaje consolidado
            if telegram_configurado:
                mensaje = generar_mensaje_consolidado(resultados)
                enviar_mensaje_telegram(mensaje, silencioso=False)
            
            # Imprimir resumen
            print("\n" + "=" * 80)
            print("📊 RESUMEN DEL PORTAFOLIO")
            print("=" * 80)
            print(f"🟢 Compras: {len(resultados['COMPRA'])}")
            print(f"🔴 Ventas: {len(resultados['VENTA'])}")
            print(f"⚪ Mantener: {len(resultados['MANTENER'])}")
            print(f"🚫 Bloqueados: {len(resultados['BLOQUEADO'])}")
            print(f"⏭️ Omitidos: {len(resultados.get('SKIPPED', []))}")
            print(f"❌ Errores: {len(resultados['ERROR'])}")
            print("=" * 80)
            
            # Código de salida
            exit_code = 0 if len(resultados['ERROR']) == 0 else 1
            sys.exit(exit_code)
        
    except KeyboardInterrupt:
        logger.info("\n🛑 Portafolio detenido por el usuario.")
        if telegram_configurado:
            enviar_mensaje_telegram(
                f"🛑 *BZ Alpha - Portafolio Detenido*\n\n"
                f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
                f"El portafolio ha sido detenido manualmente por el usuario."
            )
        sys.exit(0)
    except Exception as exc:
        logger.critical(f"❌ Error crítico no manejado: {exc}", exc_info=True)
        if telegram_configurado:
            enviar_mensaje_telegram(
                f"🚨 *BZ Alpha - Crash Crítico*\n\n"
                f"❌ *Error:* {str(exc)[:200]}\n"
                f"⏰ *Hora:* {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}\n\n"
                f"⚠️ El portafolio ha fallado críticamente y requiere intervención manual."
            )
        sys.exit(1)


if __name__ == "__main__":
    main()



