"""
BZ Alpha - Ejecutor de Portafolio Multidivisa
Script maestro que gestiona trading para múltiples activos de forma secuencial y consolidada.

USO:
    python run_portfolio.py              # Ejecutar una vez
    python run_portfolio.py --loop       # Ejecutar en modo bucle 24/7 (15:30 ET)

El script:
1. Escanea todos los activos disponibles en src/config/assets/
2. Ejecuta la lógica de trading para cada activo secuencialmente
3. Verifica si el mercado está abierto para stocks antes de operar
4. Acumula los resultados en categorías (COMPRAS, VENTAS, MANTENER, CERRADO, ERRORES)
5. Envía UN ÚNICO mensaje consolidado a Telegram al final del ciclo
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dotenv import load_dotenv

# Intentar importar zoneinfo (Python 3.9+), si no está disponible usar pytz
try:
    from zoneinfo import ZoneInfo
    ZONEINFO_AVAILABLE = True
except ImportError:
    try:
        import pytz
        ZONEINFO_AVAILABLE = False
    except ImportError:
        raise ImportError(
            "Se requiere zoneinfo (Python 3.9+) o pytz para manejar zonas horarias. "
            "Instale pytz con: pip install pytz"
        )

from src.core.logger_config import setup_logging
from src.core.notifications import enviar_mensaje_telegram, verificar_configuracion_telegram
from src.core.broker_connection import AlpacaConnection
from src.live_bot.controller import LiveTradingBot

# Configurar logger
logger = setup_logging()

# Cargar variables de entorno
load_dotenv()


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

# Hora de ejecución diaria (15:30 Hora Nueva York - ET)
HORA_EJECUCION_ET = "15:30"
ZONA_HORARIA_ET = "America/New_York"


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


def es_crypto(ticker: str) -> bool:
    """
    Detecta si un ticker es de criptomoneda o de acción.
    
    Args:
        ticker: Símbolo del activo (ej: 'BTC-USD', 'AAPL')
    
    Returns:
        True si es crypto, False si es stock
    """
    return '/' in ticker or '-' in ticker


def verificar_mercado_abierto(broker: AlpacaConnection, ticker: str) -> Tuple[bool, Optional[str]]:
    """
    Verifica si el mercado está abierto para un activo.
    
    Para stocks: Verifica usando broker.get_clock()
    Para crypto: Siempre retorna True (24/7)
    
    Args:
        broker: Instancia de AlpacaConnection
        ticker: Símbolo del activo
    
    Returns:
        Tupla (esta_abierto, mensaje)
        - esta_abierto: True si el mercado está abierto o es crypto
        - mensaje: Mensaje descriptivo o None
    """
    # Si es crypto, el mercado siempre está abierto
    if es_crypto(ticker):
        return True, None
    
    # Para stocks, verificar el reloj del mercado
    try:
        clock = broker.get_clock()
        if clock is None:
            logger.warning(f"[MERCADO] No se pudo obtener estado del mercado para {ticker}, asumiendo abierto")
            return True, None
        
        if clock['is_open']:
            return True, None
        else:
            next_open = clock['next_open']
            mensaje = f"Mercado cerrado. Próxima apertura: {next_open}"
            return False, mensaje
            
    except Exception as e:
        logger.error(f"[MERCADO] Error verificando mercado para {ticker}: {str(e)}")
        # En caso de error, asumir que está abierto para no bloquear
        return True, None


def ejecutar_trading_activo(asset_name: str, strategy: str = DEFAULT_STRATEGY, 
                           paper: bool = True, broker: Optional[AlpacaConnection] = None) -> Dict[str, Any]:
    """
    Ejecuta la lógica de trading para un activo específico.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd')
        strategy: Nombre de la estrategia a usar
        paper: Si es True, usa paper trading
        broker: Instancia de AlpacaConnection para verificar mercado (opcional)
    
    Returns:
        Diccionario con el resultado de la ejecución
    """
    logger.info(f"[PORTFOLIO] 🚀 Procesando activo: {asset_name}")
    
    resultado = {
        'asset_name': asset_name,
        'exito': False,
        'decision': 'ERROR',
        'ticker': asset_name.upper().replace('_', '-'),
        'precio_actual': 0,
        'error': None
    }
    
    try:
        # Obtener ticker real (necesitamos cargar la configuración primero)
        # Crear instancia temporal del bot solo para obtener el ticker
        bot_temp = LiveTradingBot(
            asset_name=asset_name,
            strategy_name=strategy,
            paper=paper
        )
        
        if not bot_temp.cargar_configuracion():
            error_msg = f"Error cargando configuración para {asset_name}"
            logger.error(f"[PORTFOLIO] ❌ {error_msg}")
            resultado['error'] = error_msg
            return resultado
        
        ticker = bot_temp.asset_config.TICKER if bot_temp.asset_config else resultado['ticker']
        resultado['ticker'] = ticker
        
        # Verificar si el mercado está abierto (solo para stocks)
        if broker is not None:
            mercado_abierto, mensaje_mercado = verificar_mercado_abierto(broker, ticker)
            
            if not mercado_abierto:
                logger.info(f"[PORTFOLIO] 💤 Mercado cerrado para {ticker}. {mensaje_mercado}")
                resultado.update({
                    'exito': True,
                    'decision': '💤 CERRADO',
                    'ticker': ticker,
                    'precio_actual': 0,
                    'error': None
                })
                return resultado
        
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
        Categoría: 'COMPRA', 'VENTA', 'MANTENER', 'BLOQUEADO', 'CERRADO', 'ERROR'
    """
    if not resultado.get('exito', False):
        return 'ERROR'
    
    decision = resultado.get('decision', '').upper()
    
    if 'CERRADO' in decision or '💤' in resultado.get('decision', ''):
        return 'CERRADO'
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
            'CERRADO': [...],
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
            'CERRADO': [],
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
            'CERRADO': [],
            'ERROR': []
        }
    
    logger.info(f"[PORTFOLIO] 📊 Total de activos a procesar: {len(asset_files)}")
    logger.info(f"[PORTFOLIO] 🎯 Estrategia: {strategy}")
    logger.info(f"[PORTFOLIO] 💼 Modo: {'Paper Trading' if paper else 'CUENTA REAL'}")
    logger.info("=" * 80)
    
    # Crear conexión con broker para verificar mercado (se reutiliza para todos los activos)
    broker = None
    try:
        broker = AlpacaConnection(paper=paper)
        if not broker.esta_conectado():
            logger.warning("[PORTFOLIO] ⚠️ No se pudo conectar con Alpaca para verificar mercado")
            broker = None
    except Exception as e:
        logger.warning(f"[PORTFOLIO] ⚠️ Error creando conexión con broker: {str(e)}")
        broker = None
    
    # Diccionario para acumular resultados por categoría
    resultados = {
        'COMPRA': [],
        'VENTA': [],
        'MANTENER': [],
        'BLOQUEADO': [],
        'CERRADO': [],
        'ERROR': []
    }
    
    # Procesar cada activo secuencialmente
    for i, asset_name in enumerate(asset_files, 1):
        logger.info(f"\n[PORTFOLIO] [{i}/{len(asset_files)}] Procesando: {asset_name}")
        logger.info("-" * 80)
        
        resultado = ejecutar_trading_activo(asset_name, strategy, paper, broker)
        
        # Categorizar y agregar al diccionario
        categoria = categorizar_resultado(resultado)
        resultados[categoria].append(resultado)
        
        logger.info("-" * 80)
        
        # Pequeña pausa entre activos para no saturar la API
        if i < len(asset_files):
            time.sleep(2)
    
    return resultados


def obtener_info_financiera(broker: Optional[AlpacaConnection] = None) -> Dict[str, Any]:
    """
    Obtiene información financiera de la cuenta.
    
    Args:
        broker: Instancia de AlpacaConnection (opcional)
    
    Returns:
        Diccionario con información financiera
    """
    if broker is None or not broker.esta_conectado():
        return {
            'portfolio_value': 0,
            'cash': 0,
            'buying_power': 0,
            'equity': 0
        }
    
    try:
        info = broker.obtener_informacion_cuenta()
        if info:
            return {
                'portfolio_value': info.get('portfolio_value', 0),
                'cash': info.get('cash', 0),
                'buying_power': info.get('buying_power', 0),
                'equity': info.get('equity', 0)
            }
    except Exception as e:
        logger.warning(f"[FINANZAS] Error obteniendo información financiera: {str(e)}")
    
    return {
        'portfolio_value': 0,
        'cash': 0,
        'buying_power': 0,
        'equity': 0
    }


def generar_mensaje_consolidado(resultados: Dict[str, List[Dict[str, Any]]], 
                                broker: Optional[AlpacaConnection] = None) -> str:
    """
    Genera un mensaje consolidado con todos los resultados del ciclo.
    
    Args:
        resultados: Diccionario con resultados categorizados
        broker: Instancia de AlpacaConnection para obtener información financiera
    
    Returns:
        Mensaje formateado para Telegram
    """
    # Obtener hora actual en ET
    try:
        if ZONEINFO_AVAILABLE:
            tz_et = ZoneInfo(ZONA_HORARIA_ET)
        else:
            tz_et = pytz.timezone(ZONA_HORARIA_ET)
        fecha_hora_et = datetime.now(tz_et).strftime('%Y-%m-%d %H:%M:%S ET')
    except Exception:
        fecha_hora_et = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Obtener información financiera
    info_fin = obtener_info_financiera(broker)
    
    # Contar totales
    total_activos = sum(len(v) for v in resultados.values())
    
    # Encabezado
    mensaje = f"📊 *BZ Alpha - Reporte Diario*\n\n"
    mensaje += f"⏰ *Fecha/Hora:* {fecha_hora_et}\n\n"
    
    # Finanzas
    mensaje += f"*Finanzas:*\n"
    mensaje += f"💰 *Valor Total Portafolio:* ${info_fin['portfolio_value']:,.2f}\n"
    mensaje += f"💵 *Efectivo Disponible:* ${info_fin['cash']:,.2f}\n"
    
    # Calcular P&L del día si es posible (simplificado - se puede mejorar)
    # Por ahora mostramos equity como ROI aproximado
    if info_fin['equity'] > 0 and info_fin['portfolio_value'] > 0:
        # ROI aproximado basado en equity vs portfolio value
        mensaje += f"📈 *Equity:* ${info_fin['equity']:,.2f}\n"
    mensaje += "\n"
    
    # Detalle de acciones
    mensaje += f"*Detalle de Acciones:*\n"
    
    # Lista compacta de acciones
    acciones = []
    
    # COMPRAS
    for r in resultados['COMPRA']:
        acciones.append(f"{r['ticker']}: COMPRA")
    
    # VENTAS
    for r in resultados['VENTA']:
        acciones.append(f"{r['ticker']}: VENTA")
    
    # MANTENER
    for r in resultados['MANTENER']:
        acciones.append(f"{r['ticker']}: MANTENER")
    
    # CERRADO
    for r in resultados['CERRADO']:
        acciones.append(f"{r['ticker']}: 💤 CERRADO")
    
    # BLOQUEADOS
    for r in resultados['BLOQUEADO']:
        acciones.append(f"{r['ticker']}: BLOQUEADO")
    
    # ERRORES
    for r in resultados['ERROR']:
        acciones.append(f"{r['ticker']}: ❌ ERROR")
    
    if acciones:
        mensaje += "\n".join(acciones)
    else:
        mensaje += "Ninguna acción registrada"
    
    mensaje += "\n\n"
    
    # Resumen numérico
    mensaje += f"*Resumen:*\n"
    mensaje += f"🟢 Compras: {len(resultados['COMPRA'])}\n"
    mensaje += f"🔴 Ventas: {len(resultados['VENTA'])}\n"
    mensaje += f"⚪ Mantener: {len(resultados['MANTENER'])}\n"
    if len(resultados['CERRADO']) > 0:
        mensaje += f"💤 Cerrado: {len(resultados['CERRADO'])}\n"
    if len(resultados['BLOQUEADO']) > 0:
        mensaje += f"🚫 Bloqueados: {len(resultados['BLOQUEADO'])}\n"
    if len(resultados['ERROR']) > 0:
        mensaje += f"❌ Errores: {len(resultados['ERROR'])}\n"
    mensaje += f"📊 Total: {total_activos} activos\n"
    
    return mensaje


def obtener_hora_et() -> datetime:
    """
    Obtiene la hora actual en zona horaria ET (America/New_York).
    
    Returns:
        datetime con zona horaria ET
    """
    try:
        if ZONEINFO_AVAILABLE:
            tz_et = ZoneInfo(ZONA_HORARIA_ET)
        else:
            tz_et = pytz.timezone(ZONA_HORARIA_ET)
        return datetime.now(tz_et)
    except Exception:
        # Fallback a UTC si hay error
        return datetime.utcnow()


def ejecutar_modo_bucle(strategy: str = DEFAULT_STRATEGY, paper: bool = True, 
                       telegram_configurado: bool = False) -> None:
    """
    Ejecuta el portafolio en modo bucle 24/7.
    
    El portafolio se ejecutará una vez al día a las 15:30 Hora Nueva York (ET).
    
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
    logger.info(f"[BUCLE] El portafolio ejecutará una vez al día a las {HORA_EJECUCION_ET} ET ({ZONA_HORARIA_ET})")
    logger.info(f"[BUCLE] Presiona Ctrl+C para detener el portafolio")
    logger.info("=" * 80)
    
    # Crear conexión con broker para obtener información financiera
    broker = None
    try:
        broker = AlpacaConnection(paper=paper)
        if not broker.esta_conectado():
            logger.warning("[BUCLE] ⚠️ No se pudo conectar con Alpaca")
            broker = None
    except Exception as e:
        logger.warning(f"[BUCLE] ⚠️ Error creando conexión con broker: {str(e)}")
        broker = None
    
    def ejecutar_ciclo():
        """Función que se ejecuta en cada ciclo del bucle"""
        try:
            ahora_et = obtener_hora_et()
            logger.info("\n" + "=" * 80)
            logger.info(f"[BUCLE] Ejecutando ciclo de portafolio - {ahora_et.strftime('%Y-%m-%d %H:%M:%S %Z')}")
            logger.info("=" * 80)
            
            # Ejecutar ciclo completo
            resultados = ejecutar_ciclo_portfolio(strategy, paper)
            
            # Generar y enviar mensaje consolidado
            if telegram_configurado:
                mensaje = generar_mensaje_consolidado(resultados, broker)
                enviar_mensaje_telegram(mensaje, silencioso=False)
            
            # Imprimir resumen en logs
            logger.info("\n" + "=" * 80)
            logger.info("✅ CICLO DE PORTAFOLIO COMPLETADO")
            logger.info("=" * 80)
            logger.info(f"🟢 Compras: {len(resultados['COMPRA'])}")
            logger.info(f"🔴 Ventas: {len(resultados['VENTA'])}")
            logger.info(f"⚪ Mantener: {len(resultados['MANTENER'])}")
            if len(resultados['CERRADO']) > 0:
                logger.info(f"💤 Cerrado: {len(resultados['CERRADO'])}")
            if len(resultados['BLOQUEADO']) > 0:
                logger.info(f"🚫 Bloqueados: {len(resultados['BLOQUEADO'])}")
            logger.info(f"❌ Errores: {len(resultados['ERROR'])}")
            logger.info("=" * 80)
            
        except Exception as e:
            logger.error(f"[BUCLE] ❌ Error crítico en ciclo: {str(e)}", exc_info=True)
            
            # Enviar notificación de error crítico
            if telegram_configurado:
                ahora_et = obtener_hora_et()
                enviar_mensaje_telegram(
                    f"🚨 *BZ Alpha - Error Crítico en Portafolio*\n\n"
                    f"❌ *Error:* {str(e)[:200]}\n"
                    f"⏰ *Hora:* {ahora_et.strftime('%Y-%m-%d %H:%M:%S %Z')}\n\n"
                    f"⚠️ El portafolio continuará ejecutándose en el próximo ciclo."
                )
    
    # Programar ejecución diaria
    if SCHEDULE_AVAILABLE:
        # Usar schedule si está disponible
        # Schedule usa hora local, así que necesitamos convertir ET a hora local
        # Por simplicidad, usaremos la hora directamente y asumiremos que el servidor está en ET
        # O mejor, usaremos cálculo manual con zona horaria
        logger.warning("[BUCLE] ⚠️ Schedule no maneja zonas horarias correctamente, usando cálculo manual con zona horaria")
        SCHEDULE_AVAILABLE = False
    
    if not SCHEDULE_AVAILABLE:
        # Cálculo manual con zona horaria ET
        logger.info(f"[BUCLE] Usando cálculo manual con zona horaria {ZONA_HORARIA_ET}")
        logger.info("[BUCLE] Ejecutando primer ciclo inmediatamente...")
        ejecutar_ciclo()
        
        # Parsear hora de ejecución
        hora_str, minuto_str = HORA_EJECUCION_ET.split(':')
        hora_obj = int(hora_str)
        minuto_obj = int(minuto_str)
        
        # Bucle manual con zona horaria ET
        logger.info(f"[BUCLE] Entrando en bucle de espera (verificación cada minuto para {HORA_EJECUCION_ET} ET)...")
        while True:
            try:
                # Obtener hora actual en ET
                ahora_et = obtener_hora_et()
                hora_actual = ahora_et.hour
                minuto_actual = ahora_et.minute
                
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
                    ahora_et = obtener_hora_et()
                    enviar_mensaje_telegram(
                        f"🛑 *BZ Alpha - Portafolio Detenido*\n\n"
                        f"⏰ *Hora:* {ahora_et.strftime('%Y-%m-%d %H:%M:%S %Z')}\n"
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
        help=f'Ejecutar en modo bucle 24/7. El portafolio ejecutará una vez al día a las {HORA_EJECUCION_ET} ET'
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
        print(f"     - Hora ejecución: {HORA_EJECUCION_ET} ET ({ZONA_HORARIA_ET}) diario")
    print()
    print("  📊 El portafolio procesará todos los activos encontrados:")
    print("     1. Escaneará activos en src/config/assets/")
    print("     2. Ejecutará trading para cada activo secuencialmente")
    print("     3. Consolidará resultados en un único reporte")
    print("     4. Enviará mensaje consolidado a Telegram")
    if args.loop:
        print()
        print("  🔄 Modo Bucle activado:")
        print(f"     - El portafolio se ejecutará una vez al día a las {HORA_EJECUCION_ET} ET ({ZONA_HORARIA_ET})")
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
            
            # Crear conexión con broker para obtener información financiera
            broker = None
            try:
                broker = AlpacaConnection(paper=not args.live)
                if not broker.esta_conectado():
                    broker = None
            except Exception:
                broker = None
            
            # Generar y enviar mensaje consolidado
            if telegram_configurado:
                mensaje = generar_mensaje_consolidado(resultados, broker)
                enviar_mensaje_telegram(mensaje, silencioso=False)
            
            # Imprimir resumen
            print("\n" + "=" * 80)
            print("📊 RESUMEN DEL PORTAFOLIO")
            print("=" * 80)
            print(f"🟢 Compras: {len(resultados['COMPRA'])}")
            print(f"🔴 Ventas: {len(resultados['VENTA'])}")
            print(f"⚪ Mantener: {len(resultados['MANTENER'])}")
            print(f"🚫 Bloqueados: {len(resultados['BLOQUEADO'])}")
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








