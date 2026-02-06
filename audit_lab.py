"""
BZ Alpha - Auditor de Laboratorio (Aislado)
Script para auditar el rendimiento de los modelos del laboratorio.

Ejecuta backtesting para los activos específicos del laboratorio y genera un reporte consolidado.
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
# CONFIGURACIÓN DE LABORATORIO
# ============================================================================

# Importar configuración central para obtener los nuevos activos
from src.config.settings import ACTIVE_TICKERS, CRYPTO_ARMY_15

# Convertir tickers al formato de nombres de archivo (minúsculas, guiones a guiones bajos)
def ticker_to_filename(ticker: str) -> str:
    """Convierte un ticker (ej: 'FTM-USD') al formato de nombre de archivo (ej: 'ftm_usd')."""
    return ticker.lower().replace('-', '_')

# Lista de activos del laboratorio por defecto (nuevos activos agregados)
# Derivar dinámicamente los nuevos activos desde ACTIVE_TICKERS
# Los nuevos activos son: FTM-USD, RNDR-USD, INJ-USD (agregados recientemente)
NEW_ASSETS_TICKERS = ['FTM-USD', 'RNDR-USD', 'INJ-USD']
# Validar que los nuevos activos estén en ACTIVE_TICKERS
for ticker in NEW_ASSETS_TICKERS:
    if ticker not in ACTIVE_TICKERS:
        import logging
        logging.warning(f"[LAB] Advertencia: {ticker} no está en ACTIVE_TICKERS")

LAB_ASSETS = [ticker_to_filename(ticker) for ticker in NEW_ASSETS_TICKERS]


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
    
    logger.error(f"[LAB-AUDIT] ❌ No se encontró configuración para: {asset_name}")
    return None


def ejecutar_backtest_activo(asset_name: str) -> Optional[Dict]:
    """
    Ejecuta backtesting para un activo específico.
    
    Returns:
        Diccionario con métricas o None si falla
    """
    logger.info(f"\n[LAB-AUDIT] {'='*80}")
    logger.info(f"[LAB-AUDIT] Procesando: {asset_name}")
    logger.info(f"[LAB-AUDIT] {'='*80}")
    
    try:
        # 1. Cargar configuración
        asset_config = cargar_configuracion_activo(asset_name)
        if asset_config is None:
            return None
        
        ticker = asset_config.TICKER
        logger.info(f"[LAB-AUDIT] Ticker: {ticker}")
        
        # 2. Buscar y cargar modelo usando el TICKER (no asset_name)
        # El modelo se guarda con el formato: bz_alpha_model_{TICKER}.joblib
        # Primero intentamos con el TICKER
        model_path = os.path.join('models', f'bz_alpha_model_{ticker}.joblib')
        logger.info(f"[DEBUG] Buscando modelo en: {model_path}")
        
        ruta_modelo = None
        
        # Verificar si existe con TICKER
        if os.path.exists(model_path):
            ruta_modelo = model_path
            logger.info(f"[DEBUG] Modelo encontrado con TICKER: {ruta_modelo}")
        else:
            # Si no existe con TICKER, intentamos con asset_name como fallback
            logger.info(f"[DEBUG] Modelo no encontrado con TICKER, intentando con asset_name...")
            ruta_modelo = encontrar_modelo_mas_reciente(asset_name)
            if ruta_modelo is not None:
                logger.info(f"[DEBUG] Modelo encontrado con asset_name: {ruta_modelo}")
        
        # Verificar que el modelo existe
        if ruta_modelo is None or not os.path.exists(ruta_modelo):
            logger.warning(f"[LAB-AUDIT] ⚠️ No se encontró modelo para {asset_name} (Ticker: {ticker})")
            logger.warning(f"[LAB-AUDIT] Buscado en: {model_path}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Modelo no encontrado'
            }
        
        logger.info(f"[LAB-AUDIT] Modelo encontrado: {ruta_modelo}")
        modelo_info = cargar_modelo_con_metadata(ruta_modelo)
        if modelo_info is None:
            logger.warning(f"[LAB-AUDIT] ⚠️ Error cargando modelo para {asset_name}")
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
            logger.info(f"[LAB-AUDIT] Usando umbral optimizado para Long: {umbral_long:.3f}")
        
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
        
        logger.info(f"[LAB-AUDIT] Modelo cargado: {len(features)} features")
        
        # 3. Descargar datos
        logger.info(f"[LAB-AUDIT] Descargando datos para {ticker}...")
        datos = descargar_datos(ticker, asset_config.FECHA_INICIO, asset_config.FECHA_FIN)
        if datos is None or datos.empty:
            logger.warning(f"[LAB-AUDIT] ⚠️ No se pudieron obtener datos para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Error descargando datos'
            }
        
        logger.info(f"[LAB-AUDIT] Datos descargados: {len(datos)} registros")
        
        # 4. Calcular features
        logger.info(f"[LAB-AUDIT] Calculando características técnicas...")
        datos_con_features = crear_caracteristicas(datos, asset_config.TARGET)
        if datos_con_features is None or datos_con_features.empty:
            logger.warning(f"[LAB-AUDIT] ⚠️ Error calculando features para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Error calculando features'
            }
        
        logger.info(f"[LAB-AUDIT] Features calculadas: {len(datos_con_features)} registros")
        
        # 5. Generar predicciones para todo el período
        logger.info(f"[LAB-AUDIT] Generando predicciones...")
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
            logger.warning(f"[LAB-AUDIT] ⚠️ No se generaron predicciones para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'No se generaron predicciones'
            }
        
        logger.info(f"[LAB-AUDIT] Predicciones generadas: {len(predicciones)}")
        
        # 6. Ejecutar backtesting
        logger.info(f"[LAB-AUDIT] Ejecutando backtesting...")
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
                logger.warning(f"[LAB-AUDIT] Error leyendo CSV: {str(e)}")
        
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
        
        logger.info(f"[LAB-AUDIT] ✅ Completado: {asset_name}")
        logger.info(f"[LAB-AUDIT]   Rendimiento: {rendimiento_bz:.2f}%")
        logger.info(f"[LAB-AUDIT]   Win Rate: {win_rate:.2f}%" if win_rate is not None else "[LAB-AUDIT]   Win Rate: N/A")
        logger.info(f"[LAB-AUDIT]   Profit Factor: {profit_factor:.2f}" if profit_factor is not None else "[LAB-AUDIT]   Profit Factor: N/A")
        logger.info(f"[LAB-AUDIT]   Max Drawdown: {max_drawdown:.2f}%" if max_drawdown is not None else "[LAB-AUDIT]   Max Drawdown: N/A")
        
        return resultado
        
    except Exception as e:
        logger.error(f"[LAB-AUDIT] ❌ Error procesando {asset_name}: {str(e)}", exc_info=True)
        return {
            'asset_name': asset_name,
            'ticker': asset_name.upper().replace('_', '-'),
            'rendimiento_total': None,
            'win_rate': None,
            'profit_factor': None,
            'max_drawdown': None,
            'error': str(e)[:100]  # Limitar longitud del error
        }


def audit_lab(assets: List[str] = None) -> pd.DataFrame:
    """
    Ejecuta auditoría para los activos del laboratorio definidos en LAB_ASSETS.
    
    Args:
        assets: Lista de activos a auditar (si es None, usa LAB_ASSETS)
    
    Returns:
        DataFrame con los resultados
    """
    if assets is None:
        assets = LAB_ASSETS
    
    logger.info(f"[LAB-AUDIT] 📊 Total de activos del laboratorio a auditar: {len(assets)}")
    logger.info(f"[LAB-AUDIT] 📋 Activos: {', '.join(assets)}")
    logger.info("=" * 80)
    
    resultados = []
    
    # Procesar cada activo del laboratorio
    for i, asset_name in enumerate(assets, 1):
        logger.info(f"\n[LAB-AUDIT] [{i}/{len(assets)}] Procesando: {asset_name}")
        
        resultado = ejecutar_backtest_activo(asset_name)
        if resultado:
            resultados.append(resultado)
        
        logger.info("-" * 80)
    
    # Crear DataFrame
    df = pd.DataFrame(resultados)
    
    return df


def guardar_resumen(df: pd.DataFrame) -> str:
    """Guarda el resumen en CSV."""
    os.makedirs('reports', exist_ok=True)
    csv_path = 'reports/LAB_PERFORMANCE_SUMMARY.csv'
    
    # Asegurar que todas las columnas necesarias estén presentes
    columnas_requeridas = ['asset_name', 'ticker', 'rendimiento_total', 'win_rate', 'profit_factor', 'max_drawdown', 'error']
    for col in columnas_requeridas:
        if col not in df.columns:
            df[col] = None
    
    # Reordenar columnas
    df = df[columnas_requeridas]
    
    df.to_csv(csv_path, index=False)
    logger.info(f"[LAB-AUDIT] ✅ Resumen guardado en: {csv_path}")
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
    print("📊 REPORTE CONSOLIDADO DE RENDIMIENTO - LABORATORIO")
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


def imprimir_mini_resumen(df: pd.DataFrame):
    """
    Imprime un mini resumen con Profit Factor y Win Rate de los activos del laboratorio.
    """
    if df.empty:
        print("\n❌ No hay resultados para el mini resumen")
        return
    
    print("\n" + "=" * 100)
    print("📈 MINI RESUMEN - LABORATORIO")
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


def main():
    """Función principal."""
    parser = argparse.ArgumentParser(
        description='Auditor de Laboratorio BZ Alpha',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python audit_lab.py                                    # Audita los nuevos activos por defecto (FTM, RNDR, INJ)
  python audit_lab.py --asset ftm_usd                    # Audita solo FTM-USD
  python audit_lab.py --assets ftm_usd,rndr_usd,inj_usd  # Audita múltiples activos específicos
  python audit_lab.py --assets ftm_usd,rndr_usd          # Audita solo FTM y RNDR
        """
    )
    parser.add_argument(
        '--asset', 
        type=str, 
        help='Activo específico a auditar (ej: ftm_usd). Formato: nombre_archivo sin extensión.'
    )
    parser.add_argument(
        '--assets', 
        type=str, 
        help='Lista de activos separados por comas (ej: ftm_usd,rndr_usd,inj_usd). Formato: nombres_archivo sin extensión.'
    )
    args = parser.parse_args()
    
    # Determinar qué activos auditar
    assets_to_audit = LAB_ASSETS.copy()  # Por defecto: nuevos activos
    
    if args.assets:
        # Si se proporciona --assets, usar esa lista (separada por comas)
        assets_to_audit = [asset.strip() for asset in args.assets.split(',')]
        logger.info(f"[LAB-AUDIT] Usando activos proporcionados por --assets: {assets_to_audit}")
    elif args.asset:
        # Si se proporciona --asset, usar solo ese activo
        assets_to_audit = [args.asset]
        logger.info(f"[LAB-AUDIT] Usando activo proporcionado por --asset: {args.asset}")
    else:
        logger.info(f"[LAB-AUDIT] Usando activos por defecto (nuevos activos): {assets_to_audit}")
    
    start_time = datetime.now()
    
    print("=" * 100)
    print("BZ ALPHA - AUDITOR DE LABORATORIO (AISLADO)")
    print("=" * 100)
    print(f"Inicio: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Activos del laboratorio: {', '.join(assets_to_audit)}")
    print()
    
    logger.info("=" * 80)
    logger.info("INICIO DE AUDITORÍA DE LABORATORIO")
    logger.info("=" * 80)
    
    try:
        # Ejecutar auditoría
        df = audit_lab(assets=assets_to_audit)
        
        if df.empty:
            logger.error("[LAB-AUDIT] ❌ No se generaron resultados")
            print("\n❌ No se generaron resultados")
            return 1
        
        # Guardar resumen
        csv_path = guardar_resumen(df)
        
        # Imprimir tabla completa
        imprimir_tabla(df)
        
        # Imprimir mini resumen (Profit Factor y Win Rate)
        imprimir_mini_resumen(df)
        
        # Tiempo total
        end_time = datetime.now()
        duration = end_time - start_time
        print(f"\n⏱️  Tiempo total: {duration}")
        logger.info(f"Tiempo total de ejecución: {duration}")
        
        return 0
        
    except KeyboardInterrupt:
        logger.warning("[LAB-AUDIT] ⚠️  Proceso interrumpido por el usuario (Ctrl+C)")
        print("\n⚠️  Proceso interrumpido por el usuario")
        return 130
        
    except Exception as e:
        logger.critical(f"[LAB-AUDIT] ❌ Error crítico: {str(e)}", exc_info=True)
        print(f"\n❌ Error crítico: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

