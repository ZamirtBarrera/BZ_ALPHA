"""
BZ Alpha - Experimento: Concentración de Capital (Tier 1)
Script de experimento aislado para probar la hipótesis de "Concentración de Capital".

HIPÓTESIS:
¿Qué pasaría si SOLO invirtiéramos en el Top 5 de activos Elite en lugar de los 20 actuales?

OBJETIVO:
Simular el rendimiento de un portafolio concentrado en los 5 mejores activos históricos
y compararlo con el rendimiento promedio del portafolio completo de 20 activos.

METODOLOGÍA:
1. Definir el "Elite Squad" (Top 5 activos basados en rendimiento histórico)
2. Ejecutar backtesting para cada activo Elite
3. Calcular rendimiento consolidado del portafolio Elite
4. Comparar con métricas del portafolio completo
5. Generar reporte comparativo
"""

# FIX: Configurar backend de Matplotlib ANTES de cualquier importación que lo use
import matplotlib
matplotlib.use('Agg')  # Fuerza modo sin interfaz gráfica para evitar errores de hilos

# FIX: Configurar UTF-8 para Windows
import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import os
import importlib
import joblib
import pandas as pd
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from datetime import datetime

from src.core.logger_config import setup_logging
from src.core.data_manager import descargar_datos
from src.live_bot.analyzer import encontrar_modelo_mas_reciente, cargar_modelo_con_metadata
from src.strategies.btc_swing_v1.feature_engineering import crear_caracteristicas
from src.strategies.btc_swing_v1.model_trainer import predecir_ventana
from src.strategies.btc_swing_v1.backtester import ejecutar_backtesting

# Configurar logger
logger = setup_logging()

# ============================================================================
# CONFIGURACIÓN DEL EXPERIMENTO: ELITE SQUAD
# ============================================================================

# Definir el "Elite Squad" basado en los mejores resultados históricos
ELITE_ASSETS = [
    'FTM-USD',  # El mejor rendimiento (+694%)
    'RNDR-USD', # Alto rendimiento (+166%)
    'DOGE-USD', # Alto rendimiento (+114%)
    'SOL-USD',  # Mejor Profit Factor (10.77)
    'BNB-USD'   # Alta estabilidad (Tier 2 fuerte)
]

# Función auxiliar para convertir ticker a nombre de archivo de configuración
def ticker_to_config_name(ticker: str) -> str:
    """
    Convierte un ticker (ej: 'FTM-USD') al formato de nombre de archivo de configuración (ej: 'ftm_usd').
    """
    return ticker.lower().replace('-', '_')

# Mapear tickers a nombres de configuración
ELITE_CONFIG_NAMES = [ticker_to_config_name(ticker) for ticker in ELITE_ASSETS]

# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================

def cargar_configuracion_activo(asset_name: str):
    """
    Carga la configuración de un activo con fallback.
    
    Args:
        asset_name: Nombre del archivo de configuración (ej: 'ftm_usd')
    
    Returns:
        Módulo de configuración del activo o None si no se encuentra
    """
    rutas_busqueda = [
        f"src.config.assets.{asset_name}",
        f"config.assets.{asset_name}"
    ]
    
    for ruta in rutas_busqueda:
        try:
            asset_config = importlib.import_module(ruta)
            logger.debug(f"[ELITE] Configuración cargada desde: {ruta}")
            return asset_config
        except ModuleNotFoundError:
            continue
    
    logger.error(f"[ELITE] ❌ No se encontró configuración para: {asset_name}")
    return None


def ejecutar_backtest_elite_activo(ticker: str, asset_name: str) -> Optional[Dict]:
    """
    Ejecuta backtesting para un activo Elite específico.
    
    Args:
        ticker: Ticker del activo (ej: 'FTM-USD')
        asset_name: Nombre del archivo de configuración (ej: 'ftm_usd')
    
    Returns:
        Diccionario con métricas o None si falla
    """
    logger.info(f"\n[ELITE] {'='*80}")
    logger.info(f"[ELITE] Procesando activo Elite: {ticker} ({asset_name})")
    logger.info(f"[ELITE] {'='*80}")
    
    try:
        # 1. Cargar configuración
        asset_config = cargar_configuracion_activo(asset_name)
        if asset_config is None:
            return None
        
        ticker_config = asset_config.TICKER
        logger.info(f"[ELITE] Ticker configurado: {ticker_config}")
        
        # 2. Buscar y cargar modelo
        # Los modelos se guardan con asset_name (ej: ftm_usd), no con TICKER (ej: FTM-USD)
        # Primero intentamos con asset_name
        model_path_asset = os.path.join('models', f'bz_alpha_model_{asset_name}.joblib')
        model_path_ticker = os.path.join('models', f'bz_alpha_model_{ticker_config}.joblib')
        
        logger.info(f"[ELITE] Buscando modelo en: {model_path_asset}")
        
        ruta_modelo = None
        
        # Verificar si existe con asset_name (formato estándar)
        if os.path.exists(model_path_asset):
            ruta_modelo = model_path_asset
            logger.info(f"[ELITE] ✅ Modelo encontrado con asset_name: {ruta_modelo}")
        elif os.path.exists(model_path_ticker):
            # Si no existe con asset_name, intentamos con TICKER
            ruta_modelo = model_path_ticker
            logger.info(f"[ELITE] ✅ Modelo encontrado con TICKER: {ruta_modelo}")
        else:
            # Último fallback: usar función de búsqueda
            logger.info(f"[ELITE] Modelo no encontrado, intentando búsqueda automática...")
            ruta_modelo = encontrar_modelo_mas_reciente(asset_name)
            if ruta_modelo is not None:
                logger.info(f"[ELITE] ✅ Modelo encontrado con búsqueda automática: {ruta_modelo}")
        
        # Verificar que el modelo existe
        if ruta_modelo is None or not os.path.exists(ruta_modelo):
            logger.warning(f"[ELITE] ⚠️ No se encontró modelo para {asset_name} (Ticker: {ticker_config})")
            logger.warning(f"[ELITE] Buscado en: {model_path}")
            return {
                'ticker': ticker,
                'asset_name': asset_name,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'sharpe_ratio': None,
                'total_trades': None,
                'error': 'Modelo no encontrado'
            }
        
        # Cargar modelo con metadata
        logger.info(f"[ELITE] Cargando modelo desde: {ruta_modelo}")
        modelo_info = cargar_modelo_con_metadata(ruta_modelo)
        if modelo_info is None:
            logger.warning(f"[ELITE] ⚠️ Error cargando modelo para {asset_name}")
            return {
                'ticker': ticker,
                'asset_name': asset_name,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'sharpe_ratio': None,
                'total_trades': None,
                'error': 'Error cargando modelo'
            }
        
        modelo = modelo_info['modelo']
        features = modelo_info['features']
        metadata = modelo_info.get('metadata', {})
        
        # Extraer umbral optimizado si está disponible
        umbral_long = metadata.get('umbral_long_optimizado', 0.5)
        if umbral_long != 0.5:
            logger.info(f"[ELITE] Usando umbral optimizado para Long: {umbral_long:.3f}")
        
        # Extraer best_params si están disponibles
        best_params_raw = metadata.get('best_params_optuna')
        if best_params_raw is None:
            best_params_raw = metadata.get('hiperparametros', {})
        
        if best_params_raw is None:
            best_params_raw = {}
        
        # Extraer adx_threshold si existe, sino usar valor por defecto
        if isinstance(best_params_raw, dict) and 'adx_threshold' in best_params_raw:
            best_params = {'adx_threshold': best_params_raw['adx_threshold']}
        else:
            best_params = {'adx_threshold': 20}  # Valor por defecto
        
        logger.info(f"[ELITE] Modelo cargado: {len(features)} features")
        
        # 3. Descargar datos
        logger.info(f"[ELITE] Descargando datos para {ticker_config}...")
        datos = descargar_datos(ticker_config, asset_config.FECHA_INICIO, asset_config.FECHA_FIN)
        if datos is None or datos.empty:
            logger.warning(f"[ELITE] ⚠️ No se pudieron obtener datos para {ticker_config}")
            return {
                'ticker': ticker,
                'asset_name': asset_name,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'sharpe_ratio': None,
                'total_trades': None,
                'error': 'Error descargando datos'
            }
        
        logger.info(f"[ELITE] Datos descargados: {len(datos)} registros")
        
        # 4. Calcular features
        logger.info(f"[ELITE] Calculando características técnicas...")
        datos_con_features = crear_caracteristicas(datos, asset_config.TARGET)
        if datos_con_features is None or datos_con_features.empty:
            logger.warning(f"[ELITE] ⚠️ Error calculando features para {ticker_config}")
            return {
                'ticker': ticker,
                'asset_name': asset_name,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'sharpe_ratio': None,
                'total_trades': None,
                'error': 'Error calculando features'
            }
        
        logger.info(f"[ELITE] Features calculadas: {len(datos_con_features)} registros")
        
        # 5. Generar predicciones para todo el período
        logger.info(f"[ELITE] Generando predicciones...")
        fecha_inicio = datos_con_features.index[0].strftime('%Y-%m-%d')
        fecha_fin = datos_con_features.index[-1].strftime('%Y-%m-%d')
        
        predicciones = predecir_ventana(
            modelo,
            datos_con_features,
            fecha_inicio,
            fecha_fin,
            features,
            umbral_long=umbral_long
        )
        
        if predicciones is None or len(predicciones) == 0:
            logger.warning(f"[ELITE] ⚠️ No se generaron predicciones para {ticker_config}")
            return {
                'ticker': ticker,
                'asset_name': asset_name,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'sharpe_ratio': None,
                'total_trades': None,
                'error': 'No se generaron predicciones'
            }
        
        logger.info(f"[ELITE] Predicciones generadas: {len(predicciones)}")
        
        # 6. Ejecutar backtesting
        logger.info(f"[ELITE] Ejecutando backtesting...")
        rendimiento_bz, rendimiento_bh, metricas_bz = ejecutar_backtesting(
            datos_completos=datos_con_features,
            predicciones=predicciones,
            ticker=ticker_config,
            tsl_valor=None,  # Usar el de la configuración
            asset_config=asset_config,
            params_optimizados=best_params
        )
        
        # 7. Extraer métricas adicionales del CSV generado
        ticker_sanitizado = ticker_config.replace('/', '-').replace(' ', '_')
        csv_path = f'reports/trade_log_{ticker_sanitizado}.csv'
        
        win_rate = None
        profit_factor = None
        total_trades = 0
        
        if os.path.exists(csv_path):
            try:
                trades_df = pd.read_csv(csv_path)
                if len(trades_df) > 0:
                    total_trades = len(trades_df)
                    winning_trades = trades_df[trades_df['return_pct'] > 0]
                    losing_trades = trades_df[trades_df['return_pct'] <= 0]
                    
                    num_winning = len(winning_trades)
                    win_rate = (num_winning / total_trades * 100) if total_trades > 0 else 0
                    
                    total_gains = winning_trades['return_pct'].sum() if num_winning > 0 else 0
                    total_losses = abs(losing_trades['return_pct'].sum()) if len(losing_trades) > 0 else 0
                    profit_factor = (total_gains / total_losses) if total_losses > 0 else float('inf')
            except Exception as e:
                logger.warning(f"[ELITE] Error leyendo CSV: {str(e)}")
        
        max_drawdown = metricas_bz.get('max_drawdown', None) if metricas_bz else None
        sharpe_ratio = metricas_bz.get('sharpe_ratio', None) if metricas_bz else None
        
        resultado = {
            'ticker': ticker,
            'asset_name': asset_name,
            'rendimiento_total': rendimiento_bz,
            'win_rate': win_rate,
            'profit_factor': profit_factor if profit_factor != float('inf') else None,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'total_trades': total_trades,
            'error': None
        }
        
        logger.info(f"[ELITE] ✅ Completado: {ticker}")
        logger.info(f"[ELITE]   Rendimiento: {rendimiento_bz:.2f}%")
        logger.info(f"[ELITE]   Win Rate: {win_rate:.2f}%" if win_rate is not None else "[ELITE]   Win Rate: N/A")
        logger.info(f"[ELITE]   Profit Factor: {profit_factor:.2f}" if profit_factor is not None else "[ELITE]   Profit Factor: N/A")
        logger.info(f"[ELITE]   Max Drawdown: {max_drawdown:.2f}%" if max_drawdown is not None else "[ELITE]   Max Drawdown: N/A")
        logger.info(f"[ELITE]   Total Trades: {total_trades}")
        
        return resultado
        
    except Exception as e:
        logger.error(f"[ELITE] ❌ Error procesando {ticker}: {str(e)}", exc_info=True)
        return {
            'ticker': ticker,
            'asset_name': asset_name,
            'rendimiento_total': None,
            'win_rate': None,
            'profit_factor': None,
            'max_drawdown': None,
            'sharpe_ratio': None,
            'total_trades': None,
            'error': str(e)[:100]  # Limitar longitud del error
        }


def calcular_rendimiento_portafolio_elite(resultados: List[Dict]) -> Dict:
    """
    Calcula el rendimiento consolidado del portafolio Elite.
    
    Asume distribución equitativa del capital (20% por activo).
    
    Args:
        resultados: Lista de diccionarios con resultados de cada activo Elite
    
    Returns:
        Diccionario con métricas consolidadas del portafolio
    """
    # Filtrar solo resultados válidos (sin errores)
    resultados_validos = [r for r in resultados if r.get('error') is None and r.get('rendimiento_total') is not None]
    
    if len(resultados_validos) == 0:
        return {
            'rendimiento_promedio': None,
            'rendimiento_ponderado': None,
            'win_rate_promedio': None,
            'profit_factor_promedio': None,
            'max_drawdown_promedio': None,
            'sharpe_ratio_promedio': None,
            'total_trades_consolidado': 0,
            'activos_exitosos': 0,
            'activos_totales': len(resultados)
        }
    
    # Calcular promedio simple (distribución equitativa)
    rendimientos = [r['rendimiento_total'] for r in resultados_validos]
    win_rates = [r['win_rate'] for r in resultados_validos if r.get('win_rate') is not None]
    profit_factors = [r['profit_factor'] for r in resultados_validos if r.get('profit_factor') is not None]
    max_drawdowns = [r['max_drawdown'] for r in resultados_validos if r.get('max_drawdown') is not None]
    sharpe_ratios = [r['sharpe_ratio'] for r in resultados_validos if r.get('sharpe_ratio') is not None]
    total_trades = sum([r.get('total_trades', 0) for r in resultados_validos])
    
    return {
        'rendimiento_promedio': sum(rendimientos) / len(rendimientos) if rendimientos else None,
        'rendimiento_ponderado': sum(rendimientos) / len(rendimientos) if rendimientos else None,  # Equitativo = promedio
        'win_rate_promedio': sum(win_rates) / len(win_rates) if win_rates else None,
        'profit_factor_promedio': sum(profit_factors) / len(profit_factors) if profit_factors else None,
        'max_drawdown_promedio': sum(max_drawdowns) / len(max_drawdowns) if max_drawdowns else None,
        'sharpe_ratio_promedio': sum(sharpe_ratios) / len(sharpe_ratios) if sharpe_ratios else None,
        'total_trades_consolidado': total_trades,
        'activos_exitosos': len(resultados_validos),
        'activos_totales': len(resultados)
    }


def ejecutar_experimento_elite() -> pd.DataFrame:
    """
    Ejecuta el experimento completo de concentración de capital.
    
    Returns:
        DataFrame con los resultados del experimento
    """
    logger.info("=" * 80)
    logger.info("BZ ALPHA - EXPERIMENTO: CONCENTRACIÓN DE CAPITAL (TIER 1)")
    logger.info("=" * 80)
    logger.info(f"[ELITE] Elite Squad: {', '.join(ELITE_ASSETS)}")
    logger.info(f"[ELITE] Total de activos Elite: {len(ELITE_ASSETS)}")
    logger.info("=" * 80)
    
    resultados = []
    
    # Procesar cada activo Elite
    for i, (ticker, asset_name) in enumerate(zip(ELITE_ASSETS, ELITE_CONFIG_NAMES), 1):
        logger.info(f"\n[ELITE] [{i}/{len(ELITE_ASSETS)}] Procesando: {ticker} ({asset_name})")
        
        resultado = ejecutar_backtest_elite_activo(ticker, asset_name)
        if resultado:
            resultados.append(resultado)
        
        logger.info("-" * 80)
    
    # Crear DataFrame
    df = pd.DataFrame(resultados)
    
    return df


def guardar_reporte_elite(df: pd.DataFrame, metricas_portafolio: Dict) -> str:
    """
    Guarda el reporte del experimento Elite en CSV.
    
    Args:
        df: DataFrame con resultados individuales
        metricas_portafolio: Diccionario con métricas consolidadas del portafolio
    
    Returns:
        Ruta del archivo guardado
    """
    os.makedirs('reports', exist_ok=True)
    csv_path = 'reports/ELITE_ALLOCATION_EXPERIMENT.csv'
    
    # Asegurar que todas las columnas necesarias estén presentes
    columnas_requeridas = ['ticker', 'asset_name', 'rendimiento_total', 'win_rate', 
                          'profit_factor', 'max_drawdown', 'sharpe_ratio', 'total_trades', 'error']
    for col in columnas_requeridas:
        if col not in df.columns:
            df[col] = None
    
    # Reordenar columnas
    df = df[columnas_requeridas]
    
    # Agregar métricas consolidadas al final del DataFrame
    fila_consolidada = {
        'ticker': 'PORTFOLIO_ELITE',
        'asset_name': 'Consolidado (Promedio Equitativo)',
        'rendimiento_total': metricas_portafolio.get('rendimiento_promedio'),
        'win_rate': metricas_portafolio.get('win_rate_promedio'),
        'profit_factor': metricas_portafolio.get('profit_factor_promedio'),
        'max_drawdown': metricas_portafolio.get('max_drawdown_promedio'),
        'sharpe_ratio': metricas_portafolio.get('sharpe_ratio_promedio'),
        'total_trades': metricas_portafolio.get('total_trades_consolidado'),
        'error': None
    }
    
    df_consolidado = pd.DataFrame([fila_consolidada])
    df_final = pd.concat([df, df_consolidado], ignore_index=True)
    
    df_final.to_csv(csv_path, index=False)
    logger.info(f"[ELITE] ✅ Reporte guardado en: {csv_path}")
    return csv_path


def imprimir_reporte_elite(df: pd.DataFrame, metricas_portafolio: Dict):
    """
    Imprime el reporte del experimento Elite de forma legible.
    
    Args:
        df: DataFrame con resultados individuales
        metricas_portafolio: Diccionario con métricas consolidadas del portafolio
    """
    if df.empty:
        print("\n❌ No hay resultados para mostrar")
        return
    
    # Filtrar solo resultados válidos
    df_validos = df[df['error'].isna()].copy()
    
    if df_validos.empty:
        print("\n⚠️  No hay activos con resultados válidos")
        return
    
    print("\n" + "=" * 100)
    print("📊 EXPERIMENTO: CONCENTRACIÓN DE CAPITAL (TIER 1) - REPORTE ELITE SQUAD")
    print("=" * 100)
    print()
    
    # Ordenar por rendimiento (descendente)
    df_sorted = df_validos.copy()
    df_sorted['rendimiento_total'] = pd.to_numeric(df_sorted['rendimiento_total'], errors='coerce')
    df_sorted = df_sorted.sort_values('rendimiento_total', ascending=False, na_position='last')
    
    # Formatear para impresión
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', None)
    pd.set_option('display.max_colwidth', 20)
    
    # Seleccionar y formatear columnas
    columnas_display = ['ticker', 'rendimiento_total', 'win_rate', 'profit_factor', 
                       'max_drawdown', 'sharpe_ratio', 'total_trades']
    df_display = df_sorted[columnas_display].copy()
    
    # Formatear valores
    df_display['rendimiento_total'] = df_display['rendimiento_total'].apply(
        lambda x: f"{x:.2f}%" if pd.notna(x) else "N/A"
    )
    df_display['win_rate'] = df_display['win_rate'].apply(
        lambda x: f"{x:.2f}%" if pd.notna(x) else "N/A"
    )
    df_display['profit_factor'] = df_display['profit_factor'].apply(
        lambda x: f"{x:.2f}" if pd.notna(x) else "N/A"
    )
    df_display['max_drawdown'] = df_display['max_drawdown'].apply(
        lambda x: f"{x:.2f}%" if pd.notna(x) else "N/A"
    )
    df_display['sharpe_ratio'] = df_display['sharpe_ratio'].apply(
        lambda x: f"{x:.2f}" if pd.notna(x) else "N/A"
    )
    
    # Renombrar columnas para mejor visualización
    df_display.columns = ['Ticker', 'Rendimiento %', 'Win Rate %', 'Profit Factor', 
                          'Max Drawdown %', 'Sharpe Ratio', 'Total Trades']
    
    print("RESULTADOS INDIVIDUALES:")
    print("-" * 100)
    print(df_display.to_string(index=False))
    print()
    
    # Mostrar métricas consolidadas
    print("=" * 100)
    print("📈 MÉTRICAS CONSOLIDADAS DEL PORTAFOLIO ELITE")
    print("=" * 100)
    print()
    
    rend_prom = metricas_portafolio.get('rendimiento_promedio')
    wr_prom = metricas_portafolio.get('win_rate_promedio')
    pf_prom = metricas_portafolio.get('profit_factor_promedio')
    dd_prom = metricas_portafolio.get('max_drawdown_promedio')
    sharpe_prom = metricas_portafolio.get('sharpe_ratio_promedio')
    total_trades = metricas_portafolio.get('total_trades_consolidado', 0)
    activos_exitosos = metricas_portafolio.get('activos_exitosos', 0)
    activos_totales = metricas_portafolio.get('activos_totales', 0)
    
    print(f"🎯 Rendimiento Promedio (Equitativo): {rend_prom:.2f}%" if rend_prom is not None else "🎯 Rendimiento Promedio: N/A")
    print(f"📊 Win Rate Promedio: {wr_prom:.2f}%" if wr_prom is not None else "📊 Win Rate Promedio: N/A")
    print(f"💰 Profit Factor Promedio: {pf_prom:.2f}" if pf_prom is not None else "💰 Profit Factor Promedio: N/A")
    print(f"📉 Max Drawdown Promedio: {dd_prom:.2f}%" if dd_prom is not None else "📉 Max Drawdown Promedio: N/A")
    print(f"📈 Sharpe Ratio Promedio: {sharpe_prom:.2f}" if sharpe_prom is not None else "📈 Sharpe Ratio Promedio: N/A")
    print(f"🔢 Total de Trades Consolidado: {total_trades}")
    print(f"✅ Activos Exitosos: {activos_exitosos}/{activos_totales}")
    print()
    
    # Comparación con portafolio completo (referencia)
    print("=" * 100)
    print("📊 COMPARACIÓN CON PORTAFOLIO COMPLETO (20 ACTIVOS)")
    print("=" * 100)
    print()
    print("⚠️  NOTA: Para comparar con el portafolio completo de 20 activos,")
    print("    ejecuta 'python audit_fleet.py' y compara los resultados.")
    print()
    print("📌 HIPÓTESIS A VALIDAR:")
    print("   • ¿El portafolio Elite (5 activos) supera el rendimiento promedio del portafolio completo?")
    print("   • ¿La concentración de capital mejora el Profit Factor promedio?")
    print("   • ¿El riesgo (Max Drawdown) es mayor o menor con concentración?")
    print()
    print("=" * 100)


def main():
    """Función principal del experimento."""
    start_time = datetime.now()
    
    print("=" * 100)
    print("BZ ALPHA - EXPERIMENTO: CONCENTRACIÓN DE CAPITAL (TIER 1)")
    print("=" * 100)
    print(f"Inicio: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Elite Squad: {', '.join(ELITE_ASSETS)}")
    print(f"Total de activos Elite: {len(ELITE_ASSETS)}")
    print()
    
    logger.info("=" * 80)
    logger.info("INICIO DE EXPERIMENTO: CONCENTRACIÓN DE CAPITAL")
    logger.info("=" * 80)
    
    try:
        # Ejecutar experimento
        df = ejecutar_experimento_elite()
        
        if df.empty:
            logger.error("[ELITE] ❌ No se generaron resultados")
            print("\n❌ No se generaron resultados")
            return 1
        
        # Calcular métricas consolidadas
        resultados_lista = df.to_dict('records')
        metricas_portafolio = calcular_rendimiento_portafolio_elite(resultados_lista)
        
        # Guardar reporte
        csv_path = guardar_reporte_elite(df, metricas_portafolio)
        
        # Imprimir reporte
        imprimir_reporte_elite(df, metricas_portafolio)
        
        # Tiempo total
        end_time = datetime.now()
        duration = end_time - start_time
        print(f"\n⏱️  Tiempo total de ejecución: {duration}")
        logger.info(f"Tiempo total de ejecución: {duration}")
        
        print(f"\n✅ Experimento completado. Reporte guardado en: {csv_path}")
        
        return 0
        
    except KeyboardInterrupt:
        logger.warning("[ELITE] ⚠️  Proceso interrumpido por el usuario (Ctrl+C)")
        print("\n⚠️  Proceso interrumpido por el usuario")
        return 130
        
    except Exception as e:
        logger.critical(f"[ELITE] ❌ Error crítico: {str(e)}", exc_info=True)
        print(f"\n❌ Error crítico: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
