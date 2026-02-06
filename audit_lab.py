"""
BZ Alpha - Simulador Financiero de Asignación de Capital (Elite Squad)
Script para simular el rendimiento del portafolio Elite (Top 5 activos).

Este script ejecuta backtesting para el Elite Squad y genera un reporte consolidado
con simulación de asignación de capital equitativa (20% por activo).

CARACTERÍSTICAS:
- Simulación financiera del Elite Squad (Top 5 activos validados)
- Backtesting individual para cada activo Elite
- Métricas consolidadas con asignación equitativa (20% por activo)
- Análisis de concentración de capital (Tier 1)
- Reportes comparativos y métricas agregadas

ELITE SQUAD (Top 5):
- FTM-USD: Mejor rendimiento histórico (+694%)
- RNDR-USD: Alto rendimiento (+166%)
- DOGE-USD: Alto rendimiento (+114%)
- SOL-USD: Mejor Profit Factor (10.77)
- BNB-USD: Alta estabilidad (Tier 2 fuerte)
"""

# FIX: Configurar backend de Matplotlib ANTES de cualquier importación que lo use
import matplotlib
matplotlib.use('Agg')  # <--- FIX: Fuerza modo sin interfaz gráfica para evitar errores de hilos

# FIX: Configurar UTF-8 para Windows
import sys
import io
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import os
import importlib
import argparse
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
# CONFIGURACIÓN: ELITE SQUAD - CONCENTRACIÓN DE CAPITAL (TIER 1)
# ============================================================================
# Top 5 activos validados con mejor rendimiento histórico
# Basado en experimentos de concentración de capital

# Convertir tickers al formato de nombres de archivo (minúsculas, guiones a guiones bajos)
def ticker_to_filename(ticker: str) -> str:
    """Convierte un ticker (ej: 'FTM-USD') al formato de nombre de archivo (ej: 'ftm_usd')."""
    return ticker.lower().replace('-', '_')

# ELITE SQUAD: Top 5 activos validados
ELITE_TICKERS = ['FTM-USD', 'RNDR-USD', 'DOGE-USD', 'SOL-USD', 'BNB-USD']
ELITE_FILENAMES = [ticker_to_filename(t) for t in ELITE_TICKERS]

# Por defecto, este script simula el Elite Squad completo
DEFAULT_ASSETS = ELITE_FILENAMES


# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================

def cargar_configuracion_activo(asset_name: str):
    """Carga la configuración de un activo con fallback."""
    rutas_busqueda = [
        f"src.config.assets.{asset_name}",
        f"config.assets.{asset_name}"
    ]
    
    for ruta in rutas_busqueda:
        try:
            asset_config = importlib.import_module(ruta)
            logger.debug(f"[LAB-AUDIT] Configuración cargada desde: {ruta}")
            return asset_config
        except ModuleNotFoundError:
            continue
    
    logger.error(f"[ELITE-SIM] ❌ No se encontró configuración para: {asset_name}")
    return None


def ejecutar_backtest_activo(asset_name: str) -> Optional[Dict]:
    """
    Ejecuta backtesting para un activo específico del Elite Squad.
    
    Returns:
        Diccionario con métricas o None si falla
    """
    logger.info(f"\n[ELITE-SIM] {'='*80}")
    logger.info(f"[ELITE-SIM] Procesando activo Elite: {asset_name}")
    logger.info(f"[ELITE-SIM] {'='*80}")
    
    try:
        # 1. Cargar configuración
        asset_config = cargar_configuracion_activo(asset_name)
        if asset_config is None:
            return None
        
        ticker = asset_config.TICKER
        logger.info(f"[ELITE-SIM] Ticker: {ticker}")
        
        # 2. Buscar y cargar modelo
        # Los modelos se guardan con asset_name (ej: ftm_usd), no con TICKER (ej: FTM-USD)
        # Primero intentamos con asset_name (formato estándar)
        model_path_asset = os.path.join('models', f'bz_alpha_model_{asset_name}.joblib')
        model_path_ticker = os.path.join('models', f'bz_alpha_model_{ticker}.joblib')
        
        logger.info(f"[ELITE-SIM] Buscando modelo en: {model_path_asset}")
        
        ruta_modelo = None
        
        # Verificar si existe con asset_name (formato estándar)
        if os.path.exists(model_path_asset):
            ruta_modelo = model_path_asset
            logger.info(f"[ELITE-SIM] ✅ Modelo encontrado con asset_name: {ruta_modelo}")
        elif os.path.exists(model_path_ticker):
            # Si no existe con asset_name, intentamos con TICKER
            ruta_modelo = model_path_ticker
            logger.info(f"[ELITE-SIM] ✅ Modelo encontrado con TICKER: {ruta_modelo}")
        else:
            # Último fallback: usar función de búsqueda
            logger.info(f"[ELITE-SIM] Modelo no encontrado, intentando búsqueda automática...")
            ruta_modelo = encontrar_modelo_mas_reciente(asset_name)
            if ruta_modelo is not None:
                logger.info(f"[ELITE-SIM] ✅ Modelo encontrado con búsqueda automática: {ruta_modelo}")
        
        # Verificar que el modelo existe
        if ruta_modelo is None or not os.path.exists(ruta_modelo):
            logger.warning(f"[ELITE-SIM] ⚠️ No se encontró modelo para {asset_name} (Ticker: {ticker})")
            logger.warning(f"[ELITE-SIM] Buscado en: {model_path_asset} y {model_path_ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Modelo no encontrado'
            }
        
        logger.info(f"[ELITE-SIM] Modelo encontrado: {ruta_modelo}")
        modelo_info = cargar_modelo_con_metadata(ruta_modelo)
        if modelo_info is None:
            logger.warning(f"[ELITE-SIM] ⚠️ Error cargando modelo para {asset_name}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Error cargando modelo'
            }
        
        modelo = modelo_info['modelo']
        features = modelo_info['features']
        metadata = modelo_info.get('metadata', {})
        
        # Extraer umbral optimizado si está disponible
        umbral_long = metadata.get('umbral_long_optimizado', 0.5)
        if umbral_long != 0.5:
            logger.info(f"[ELITE-SIM] Usando umbral optimizado para Long: {umbral_long:.3f}")
        
        # Extraer best_params si están disponibles (manejo robusto de None)
        best_params_raw = metadata.get('best_params_optuna')
        if best_params_raw is None:
            # Si no hay optimización (Fast Track), intentamos usar los hiperparámetros manuales o un dict vacío
            best_params_raw = metadata.get('hiperparametros', {})
        
        # Asegurar que best_params_raw sea un diccionario iterable
        if best_params_raw is None:
            best_params_raw = {}
        
        # Extraer adx_threshold si existe, sino usar valor por defecto
        if isinstance(best_params_raw, dict) and 'adx_threshold' in best_params_raw:
            best_params = {'adx_threshold': best_params_raw['adx_threshold']}
        else:
            best_params = {'adx_threshold': 20}  # Valor por defecto
        
        logger.info(f"[ELITE-SIM] Modelo cargado: {len(features)} features")
        
        # 3. Descargar datos
        logger.info(f"[ELITE-SIM] Descargando datos para {ticker}...")
        datos = descargar_datos(ticker, asset_config.FECHA_INICIO, asset_config.FECHA_FIN)
        if datos is None or datos.empty:
            logger.warning(f"[ELITE-SIM] ⚠️ No se pudieron obtener datos para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Error descargando datos'
            }
        
        logger.info(f"[ELITE-SIM] Datos descargados: {len(datos)} registros")
        
        # 4. Calcular features
        logger.info(f"[ELITE-SIM] Calculando características técnicas...")
        datos_con_features = crear_caracteristicas(datos, asset_config.TARGET)
        if datos_con_features is None or datos_con_features.empty:
            logger.warning(f"[ELITE-SIM] ⚠️ Error calculando features para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Error calculando features'
            }
        
        logger.info(f"[ELITE-SIM] Features calculadas: {len(datos_con_features)} registros")
        
        # 5. Generar predicciones para todo el período
        logger.info(f"[ELITE-SIM] Generando predicciones...")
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
            logger.warning(f"[ELITE-SIM] ⚠️ No se generaron predicciones para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'No se generaron predicciones'
            }
        
        logger.info(f"[ELITE-SIM] Predicciones generadas: {len(predicciones)}")
        
        # 6. Ejecutar backtesting
        logger.info(f"[ELITE-SIM] Ejecutando backtesting...")
        rendimiento_bz, rendimiento_bh, metricas_bz = ejecutar_backtesting(
            datos_completos=datos_con_features,
            predicciones=predicciones,
            ticker=ticker,
            tsl_valor=None,  # Usar el de la configuración
            asset_config=asset_config,
            params_optimizados=best_params
        )
        
        # 7. Extraer métricas adicionales del CSV generado
        ticker_sanitizado = ticker.replace('/', '-').replace(' ', '_')
        csv_path = f'reports/trade_log_{ticker_sanitizado}.csv'
        
        win_rate = None
        profit_factor = None
        
        if os.path.exists(csv_path):
            try:
                trades_df = pd.read_csv(csv_path)
                if len(trades_df) > 0:
                    winning_trades = trades_df[trades_df['return_pct'] > 0]
                    losing_trades = trades_df[trades_df['return_pct'] <= 0]
                    
                    total_trades = len(trades_df)
                    num_winning = len(winning_trades)
                    
                    win_rate = (num_winning / total_trades * 100) if total_trades > 0 else 0
                    
                    total_gains = winning_trades['return_pct'].sum() if num_winning > 0 else 0
                    total_losses = abs(losing_trades['return_pct'].sum()) if len(losing_trades) > 0 else 0
                    profit_factor = (total_gains / total_losses) if total_losses > 0 else float('inf')
            except Exception as e:
                logger.warning(f"[ELITE-SIM] Error leyendo CSV: {str(e)}")
        
        max_drawdown = metricas_bz.get('max_drawdown', None) if metricas_bz else None
        
        resultado = {
            'asset_name': asset_name,
            'ticker': ticker,
            'rendimiento_total': rendimiento_bz,
            'win_rate': win_rate,
            'profit_factor': profit_factor if profit_factor != float('inf') else None,
            'max_drawdown': max_drawdown,
            'error': None
        }
        
        logger.info(f"[ELITE-SIM] ✅ Completado: {asset_name}")
        logger.info(f"[ELITE-SIM]   Rendimiento: {rendimiento_bz:.2f}%")
        logger.info(f"[ELITE-SIM]   Win Rate: {win_rate:.2f}%" if win_rate is not None else "[ELITE-SIM]   Win Rate: N/A")
        logger.info(f"[ELITE-SIM]   Profit Factor: {profit_factor:.2f}" if profit_factor is not None else "[ELITE-SIM]   Profit Factor: N/A")
        logger.info(f"[ELITE-SIM]   Max Drawdown: {max_drawdown:.2f}%" if max_drawdown is not None else "[ELITE-SIM]   Max Drawdown: N/A")
        
        return resultado
        
    except Exception as e:
        logger.error(f"[ELITE-SIM] ❌ Error procesando {asset_name}: {str(e)}", exc_info=True)
        return {
            'asset_name': asset_name,
            'ticker': asset_name.upper().replace('_', '-'),
            'rendimiento_total': None,
            'win_rate': None,
            'profit_factor': None,
            'max_drawdown': None,
            'error': str(e)[:100]  # Limitar longitud del error
        }


def simular_elite_squad(assets: List[str] = None) -> pd.DataFrame:
    """
    Ejecuta simulación financiera del Elite Squad (Top 5 activos).
    
    Args:
        assets: Lista de activos a simular (si es None, usa ELITE_FILENAMES por defecto)
    
    Returns:
        DataFrame con los resultados del backtesting
    """
    if assets is None:
        assets = DEFAULT_ASSETS  # Por defecto: Elite Squad completo
    
    logger.info(f"[ELITE-SIM] 🎯 SIMULADOR FINANCIERO - ELITE SQUAD")
    logger.info(f"[ELITE-SIM] 📊 Total de activos Elite a simular: {len(assets)}")
    logger.info(f"[ELITE-SIM] 📋 Activos: {', '.join(assets)}")
    logger.info("=" * 80)
    
    resultados = []
    
    # Procesar cada activo del Elite Squad
    for i, asset_name in enumerate(assets, 1):
        logger.info(f"\n[ELITE-SIM] [{i}/{len(assets)}] Procesando activo Elite: {asset_name}")
        
        resultado = ejecutar_backtest_activo(asset_name)
        if resultado:
            resultados.append(resultado)
        
        logger.info("-" * 80)
    
    # Crear DataFrame
    df = pd.DataFrame(resultados)
    
    return df


def calcular_metricas_portafolio_elite(df: pd.DataFrame) -> Dict:
    """
    Calcula métricas consolidadas del portafolio Elite (Top 5 activos).
    
    Asume distribución equitativa del capital (20% por activo).
    
    Args:
        df: DataFrame con resultados de backtesting
    
    Returns:
        Diccionario con métricas consolidadas del portafolio Elite
    """
    # Filtrar solo activos Elite válidos (sin errores)
    df_elite = df[df['ticker'].isin(ELITE_TICKERS)].copy()
    df_elite_validos = df_elite[df_elite['error'].isna()].copy()
    
    if len(df_elite_validos) == 0:
        return {
            'rendimiento_promedio': None,
            'rendimiento_ponderado': None,
            'win_rate_promedio': None,
            'profit_factor_promedio': None,
            'max_drawdown_promedio': None,
            'total_trades_consolidado': 0,
            'activos_exitosos': 0,
            'activos_totales': len(df_elite)
        }
    
    # Convertir a numérico
    df_elite_validos['rendimiento_total'] = pd.to_numeric(df_elite_validos['rendimiento_total'], errors='coerce')
    df_elite_validos['win_rate'] = pd.to_numeric(df_elite_validos['win_rate'], errors='coerce')
    df_elite_validos['profit_factor'] = pd.to_numeric(df_elite_validos['profit_factor'], errors='coerce')
    df_elite_validos['max_drawdown'] = pd.to_numeric(df_elite_validos['max_drawdown'], errors='coerce')
    
    # Calcular promedio simple (distribución equitativa)
    rendimientos = df_elite_validos['rendimiento_total'].dropna()
    win_rates = df_elite_validos['win_rate'].dropna()
    profit_factors = df_elite_validos['profit_factor'].dropna()
    max_drawdowns = df_elite_validos['max_drawdown'].dropna()
    
    # Calcular total de trades (necesitamos leer los CSVs individuales)
    total_trades = 0
    for ticker in df_elite_validos['ticker']:
        ticker_sanitizado = ticker.replace('/', '-').replace(' ', '_')
        csv_path = f'reports/trade_log_{ticker_sanitizado}.csv'
        if os.path.exists(csv_path):
            try:
                trades_df = pd.read_csv(csv_path)
                total_trades += len(trades_df)
            except Exception:
                pass
    
    return {
        'rendimiento_promedio': rendimientos.mean() if len(rendimientos) > 0 else None,
        'rendimiento_ponderado': rendimientos.mean() if len(rendimientos) > 0 else None,  # Equitativo = promedio
        'win_rate_promedio': win_rates.mean() if len(win_rates) > 0 else None,
        'profit_factor_promedio': profit_factors.mean() if len(profit_factors) > 0 else None,
        'max_drawdown_promedio': max_drawdowns.mean() if len(max_drawdowns) > 0 else None,
        'total_trades_consolidado': total_trades,
        'activos_exitosos': len(df_elite_validos),
        'activos_totales': len(df_elite)
    }


def guardar_resumen(df: pd.DataFrame, metricas_elite: Optional[Dict] = None) -> str:
    """
    Guarda el resumen en CSV con métricas consolidadas del Elite Squad.
    
    Args:
        df: DataFrame con resultados individuales
        metricas_elite: Diccionario opcional con métricas consolidadas del portafolio Elite
    """
    os.makedirs('reports', exist_ok=True)
    csv_path = 'reports/ELITE_SQUAD_SIMULATION.csv'
    
    # Asegurar que todas las columnas necesarias estén presentes
    columnas_requeridas = ['asset_name', 'ticker', 'rendimiento_total', 'win_rate', 'profit_factor', 'max_drawdown', 'error']
    for col in columnas_requeridas:
        if col not in df.columns:
            df[col] = None
    
    # Reordenar columnas
    df = df[columnas_requeridas]
    
    # Agregar métricas consolidadas del Elite Squad si están disponibles
    if metricas_elite:
        fila_consolidada = {
            'asset_name': 'PORTFOLIO_ELITE',
            'ticker': 'ELITE_SQUAD',
            'rendimiento_total': metricas_elite.get('rendimiento_promedio'),
            'win_rate': metricas_elite.get('win_rate_promedio'),
            'profit_factor': metricas_elite.get('profit_factor_promedio'),
            'max_drawdown': metricas_elite.get('max_drawdown_promedio'),
            'error': None
        }
        df_consolidado = pd.DataFrame([fila_consolidada])
        df = pd.concat([df, df_consolidado], ignore_index=True)
    
    df.to_csv(csv_path, index=False)
    logger.info(f"[ELITE-SIM] ✅ Resumen guardado en: {csv_path}")
    return csv_path


def imprimir_tabla(df: pd.DataFrame):
    """Imprime la tabla ordenada por rendimiento."""
    if df.empty:
        print("\n❌ No hay resultados para mostrar")
        return
    
    # Ordenar por rendimiento (descendente, None al final)
    df_sorted = df.copy()
    df_sorted['rendimiento_total'] = pd.to_numeric(df_sorted['rendimiento_total'], errors='coerce')
    df_sorted = df_sorted.sort_values('rendimiento_total', ascending=False, na_position='last')
    
    print("\n" + "=" * 100)
    print("📊 SIMULACIÓN FINANCIERA - ELITE SQUAD (TOP 5)")
    print("=" * 100)
    print()
    
    # Formatear para impresión
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', None)
    pd.set_option('display.max_colwidth', 20)
    
    # Seleccionar y formatear columnas
    columnas_display = ['ticker', 'rendimiento_total', 'win_rate', 'profit_factor', 'max_drawdown']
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
    
    # Renombrar columnas para mejor visualización
    df_display.columns = ['Ticker', 'Rendimiento %', 'Win Rate %', 'Profit Factor', 'Max Drawdown %']
    
    print(df_display.to_string(index=False))
    print()


def imprimir_mini_resumen(df: pd.DataFrame, metricas_elite: Optional[Dict] = None):
    """
    Imprime un mini resumen con Profit Factor y Win Rate de los activos del laboratorio.
    Incluye análisis del Elite Squad si está disponible.
    
    Args:
        df: DataFrame con resultados individuales
        metricas_elite: Diccionario opcional con métricas consolidadas del portafolio Elite
    """
    if df.empty:
        print("\n❌ No hay resultados para el mini resumen")
        return
    
    print("\n" + "=" * 100)
    print("📈 RESUMEN EJECUTIVO - ELITE SQUAD")
    print("=" * 100)
    print()
    
    # Filtrar solo activos válidos (sin errores)
    df_validos = df[df['error'].isna()].copy()
    
    if df_validos.empty:
        print("⚠️  No hay activos con resultados válidos para el resumen")
        print("=" * 100)
        return
    
    # Convertir a numérico
    df_validos['profit_factor'] = pd.to_numeric(df_validos['profit_factor'], errors='coerce')
    df_validos['win_rate'] = pd.to_numeric(df_validos['win_rate'], errors='coerce')
    df_validos['rendimiento_total'] = pd.to_numeric(df_validos['rendimiento_total'], errors='coerce')
    
    # Crear tabla resumida
    print(f"{'Ticker':<15} {'Profit Factor':<15} {'Win Rate %':<15} {'Rendimiento %':<15}")
    print("-" * 100)
    
    for _, row in df_validos.iterrows():
        ticker = row['ticker']
        pf = row['profit_factor']
        wr = row['win_rate']
        rend = row['rendimiento_total']
        
        pf_str = f"{pf:.2f}" if pd.notna(pf) else "N/A"
        wr_str = f"{wr:.2f}%" if pd.notna(wr) else "N/A"
        rend_str = f"{rend:.2f}%" if pd.notna(rend) else "N/A"
        
        print(f"{ticker:<15} {pf_str:<15} {wr_str:<15} {rend_str:<15}")
    
    print()
    print("-" * 100)
    
    # Estadísticas agregadas
    pf_validos = df_validos['profit_factor'].dropna()
    wr_validos = df_validos['win_rate'].dropna()
    rend_validos = df_validos['rendimiento_total'].dropna()
    
    if len(pf_validos) > 0:
        print(f"📊 Estadísticas Agregadas:")
        print(f"   • Profit Factor promedio: {pf_validos.mean():.2f}")
        print(f"   • Profit Factor máximo: {pf_validos.max():.2f}")
        print(f"   • Profit Factor mínimo: {pf_validos.min():.2f}")
        
        # Contar activos con PF > 2.0
        activos_objetivo = len(pf_validos[pf_validos > 2.0])
        print(f"   • Activos con PF > 2.0: {activos_objetivo}/{len(pf_validos)}")
    
    if len(wr_validos) > 0:
        print(f"   • Win Rate promedio: {wr_validos.mean():.2f}%")
        print(f"   • Win Rate máximo: {wr_validos.max():.2f}%")
        print(f"   • Win Rate mínimo: {wr_validos.min():.2f}%")
    
    if len(rend_validos) > 0:
        print(f"   • Rendimiento promedio: {rend_validos.mean():.2f}%")
        print(f"   • Rendimiento máximo: {rend_validos.max():.2f}%")
        print(f"   • Rendimiento mínimo: {rend_validos.min():.2f}%")
    
    print("=" * 100)
    
    # Mostrar análisis del Elite Squad si está disponible
    if metricas_elite:
        print("\n" + "=" * 100)
        print("🎯 SIMULACIÓN DE ASIGNACIÓN DE CAPITAL - ELITE SQUAD (TIER 1)")
        print("=" * 100)
        print()
        print(f"📋 Elite Squad: {', '.join(ELITE_TICKERS)}")
        print()
        
        rend_prom = metricas_elite.get('rendimiento_promedio')
        wr_prom = metricas_elite.get('win_rate_promedio')
        pf_prom = metricas_elite.get('profit_factor_promedio')
        dd_prom = metricas_elite.get('max_drawdown_promedio')
        total_trades = metricas_elite.get('total_trades_consolidado', 0)
        activos_exitosos = metricas_elite.get('activos_exitosos', 0)
        activos_totales = metricas_elite.get('activos_totales', 0)
        
        print("📊 MÉTRICAS CONSOLIDADAS DEL PORTAFOLIO ELITE:")
        print(f"   🎯 Rendimiento Promedio (Equitativo): {rend_prom:.2f}%" if rend_prom is not None else "   🎯 Rendimiento Promedio: N/A")
        print(f"   📊 Win Rate Promedio: {wr_prom:.2f}%" if wr_prom is not None else "   📊 Win Rate Promedio: N/A")
        print(f"   💰 Profit Factor Promedio: {pf_prom:.2f}" if pf_prom is not None else "   💰 Profit Factor Promedio: N/A")
        print(f"   📉 Max Drawdown Promedio: {dd_prom:.2f}%" if dd_prom is not None else "   📉 Max Drawdown Promedio: N/A")
        print(f"   🔢 Total de Trades Consolidado: {total_trades}")
        print(f"   ✅ Activos Exitosos: {activos_exitosos}/{activos_totales}")
        print()
        print("💡 NOTA: Asignación equitativa (20% por activo) en el Top 5 Elite.")
        print("=" * 100)


def main():
    """Función principal."""
    parser = argparse.ArgumentParser(
        description='Simulador Financiero de Asignación de Capital - Elite Squad (BZ Alpha)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python audit_lab.py                                    # Simula el Elite Squad completo (Top 5)
  python audit_lab.py --asset ftm_usd                    # Simula solo FTM-USD
  python audit_lab.py --assets ftm_usd,rndr_usd,sol_usd  # Simula múltiples activos específicos
  python audit_lab.py --assets ftm_usd,rndr_usd          # Simula solo FTM y RNDR
  
NOTA: Por defecto, este script simula el Elite Squad completo (FTM-USD, RNDR-USD, DOGE-USD, SOL-USD, BNB-USD)
        """
    )
    parser.add_argument(
        '--asset', 
        type=str, 
        help='Activo específico del Elite Squad a simular (ej: ftm_usd). Formato: nombre_archivo sin extensión.'
    )
    parser.add_argument(
        '--assets', 
        type=str, 
        help='Lista de activos del Elite Squad separados por comas (ej: ftm_usd,rndr_usd,sol_usd). Formato: nombres_archivo sin extensión.'
    )
    args = parser.parse_args()
    
    # Determinar qué activos simular
    assets_to_simulate = DEFAULT_ASSETS.copy()  # Por defecto: Elite Squad completo
    
    if args.assets:
        # Si se proporciona --assets, usar esa lista (separada por comas)
        assets_to_simulate = [asset.strip() for asset in args.assets.split(',')]
        logger.info(f"[ELITE-SIM] Usando activos proporcionados por --assets: {assets_to_simulate}")
    elif args.asset:
        # Si se proporciona --asset, usar solo ese activo
        assets_to_simulate = [args.asset]
        logger.info(f"[ELITE-SIM] Usando activo proporcionado por --asset: {args.asset}")
    else:
        logger.info(f"[ELITE-SIM] Usando Elite Squad completo por defecto: {assets_to_simulate}")
    
    start_time = datetime.now()
    
    print("=" * 100)
    print("BZ ALPHA - SIMULADOR FINANCIERO DE ASIGNACIÓN DE CAPITAL")
    print("ELITE SQUAD (TOP 5) - CONCENTRACIÓN DE CAPITAL TIER 1")
    print("=" * 100)
    print(f"Inicio: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Elite Squad: {', '.join(ELITE_TICKERS)}")
    print(f"Activos a simular: {', '.join(assets_to_simulate)}")
    print()
    
    logger.info("=" * 80)
    logger.info("INICIO DE SIMULACIÓN FINANCIERA - ELITE SQUAD")
    logger.info("=" * 80)
    
    try:
        # Ejecutar simulación del Elite Squad
        df = simular_elite_squad(assets=assets_to_simulate)
        
        if df.empty:
            logger.error("[ELITE-SIM] ❌ No se generaron resultados")
            print("\n❌ No se generaron resultados")
            return 1
        
        # Calcular métricas consolidadas del Elite Squad
        metricas_elite = calcular_metricas_portafolio_elite(df)
        
        # Guardar resumen (incluyendo métricas Elite)
        csv_path = guardar_resumen(df, metricas_elite)
        
        # Imprimir tabla completa
        imprimir_tabla(df)
        
        # Imprimir resumen ejecutivo con análisis Elite
        imprimir_mini_resumen(df, metricas_elite)
        
        # Tiempo total
        end_time = datetime.now()
        duration = end_time - start_time
        print(f"\n⏱️  Tiempo total de simulación: {duration}")
        logger.info(f"Tiempo total de ejecución: {duration}")
        
        print(f"\n✅ Simulación completada. Reporte guardado en: {csv_path}")
        
        return 0
        
    except KeyboardInterrupt:
        logger.warning("[ELITE-SIM] ⚠️  Proceso interrumpido por el usuario (Ctrl+C)")
        print("\n⚠️  Proceso interrumpido por el usuario")
        return 130
        
    except Exception as e:
        logger.critical(f"[ELITE-SIM] ❌ Error crítico: {str(e)}", exc_info=True)
        print(f"\n❌ Error crítico: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

