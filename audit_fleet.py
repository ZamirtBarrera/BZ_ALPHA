"""
BZ Alpha - Auditor de Flota de Modelos
Script maestro para auditar el rendimiento de todos los modelos entrenados.

Ejecuta backtesting para cada activo y genera un reporte consolidado.
"""

# FIX: Configurar backend de Matplotlib ANTES de cualquier importación que lo use
import matplotlib
matplotlib.use('Agg')  # <--- FIX: Fuerza modo sin interfaz gráfica para evitar errores de hilos

import os
import sys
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

# Importar configuración central
from src.config.settings import (
    ACTIVE_TICKERS,
    TIER_1_ASSETS,
    TIER_2_ASSETS,
    TIER_3_ASSETS,
    TIER_ALLOCATION
)

# Configurar logger
logger = setup_logging()

# Directorios donde buscar configuraciones
ASSETS_DIRS = [
    'src/config/assets',  # Nuevo directorio (preferido)
    'config/assets',      # Directorio existente (fallback)
]


def find_assets_directory() -> Optional[Path]:
    """Busca el directorio de activos."""
    for dir_path in ASSETS_DIRS:
        path = Path(dir_path)
        if path.exists() and path.is_dir():
            logger.info(f"[AUDIT] ✅ Directorio encontrado: {dir_path}")
            return path
    logger.error(f"[AUDIT] ❌ No se encontró ningún directorio de activos")
    return None


def scan_asset_files(assets_dir: Path) -> List[str]:
    """Escanea el directorio de activos y extrae los nombres."""
    asset_files = []
    
    # --- BZ ALPHA: VOLATILITY EDITION ---
    # Lista esperada de activos para validación (dinámica desde settings.py)
    # Convertir tickers al formato de nombres de archivo (minúsculas, guiones a guiones bajos)
    def ticker_to_filename(ticker: str) -> str:
        """Convierte un ticker (ej: 'BTC-USD', 'MSTR') al formato de nombre de archivo (ej: 'btc_usd', 'mstr')."""
        return ticker.lower().replace('-', '_')
    
    # Usar ACTIVE_TICKERS (lista maestra dinámica) en lugar de listas hardcodeadas
    ACTIVOS_ESPERADOS = [
        ticker_to_filename(ticker) for ticker in ACTIVE_TICKERS
    ]
    
    for file_path in assets_dir.glob('*.py'):
        filename = file_path.stem
        if filename == '__init__':
            continue
        asset_files.append(filename)
    asset_files.sort()
    
    # Validación: verificar que los activos esperados estén presentes
    faltantes = set(ACTIVOS_ESPERADOS) - set(asset_files)
    if faltantes:
        logger.warning(f"[AUDIT] ⚠️ Activos esperados no encontrados: {sorted(faltantes)}")
    
    extras = set(asset_files) - set(ACTIVOS_ESPERADOS)
    if extras:
        logger.info(f"[AUDIT] ℹ️ Activos adicionales encontrados: {sorted(extras)}")
    
    logger.info(f"[AUDIT] 📁 Archivos de configuración encontrados: {len(asset_files)}")
    logger.info(f"[AUDIT] 📋 Activos detectados: {', '.join(sorted(asset_files))}")
    
    return asset_files


def cargar_configuracion_activo(asset_name: str):
    """Carga la configuración de un activo con fallback."""
    rutas_busqueda = [
        f"src.config.assets.{asset_name}",
        f"config.assets.{asset_name}"
    ]
    
    for ruta in rutas_busqueda:
        try:
            asset_config = importlib.import_module(ruta)
            logger.debug(f"[AUDIT] Configuración cargada desde: {ruta}")
            return asset_config
        except ModuleNotFoundError:
            continue
    
    logger.error(f"[AUDIT] ❌ No se encontró configuración para: {asset_name}")
    return None


def ejecutar_backtest_activo(asset_name: str) -> Optional[Dict]:
    """
    Ejecuta backtesting para un activo específico.
    
    Returns:
        Diccionario con métricas o None si falla
    """
    logger.info(f"\n[AUDIT] {'='*80}")
    logger.info(f"[AUDIT] Procesando: {asset_name}")
    logger.info(f"[AUDIT] {'='*80}")
    
    try:
        # 1. Cargar configuración
        asset_config = cargar_configuracion_activo(asset_name)
        if asset_config is None:
            return None
        
        ticker = asset_config.TICKER
        logger.info(f"[AUDIT] Ticker: {ticker}")
        
        # 2. Buscar y cargar modelo
        ruta_modelo = encontrar_modelo_mas_reciente(asset_name)
        if ruta_modelo is None:
            logger.warning(f"[AUDIT] ⚠️ No se encontró modelo para {asset_name}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Modelo no encontrado'
            }
        
        modelo_info = cargar_modelo_con_metadata(ruta_modelo)
        if modelo_info is None:
            logger.warning(f"[AUDIT] ⚠️ Error cargando modelo para {asset_name}")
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
        
        logger.info(f"[AUDIT] Modelo cargado: {len(features)} features")
        
        # 3. Descargar datos
        logger.info(f"[AUDIT] Descargando datos para {ticker}...")
        datos = descargar_datos(ticker, asset_config.FECHA_INICIO, asset_config.FECHA_FIN)
        if datos is None or datos.empty:
            logger.warning(f"[AUDIT] ⚠️ No se pudieron obtener datos para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Error descargando datos'
            }
        
        logger.info(f"[AUDIT] Datos descargados: {len(datos)} registros")
        
        # 4. Calcular features
        logger.info(f"[AUDIT] Calculando características técnicas...")
        datos_con_features = crear_caracteristicas(datos, asset_config.TARGET)
        if datos_con_features is None or datos_con_features.empty:
            logger.warning(f"[AUDIT] ⚠️ Error calculando features para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'Error calculando features'
            }
        
        logger.info(f"[AUDIT] Features calculadas: {len(datos_con_features)} registros")
        
        # 5. Generar predicciones para todo el período
        logger.info(f"[AUDIT] Generando predicciones...")
        fecha_inicio = datos_con_features.index[0].strftime('%Y-%m-%d')
        fecha_fin = datos_con_features.index[-1].strftime('%Y-%m-%d')
        
        predicciones = predecir_ventana(
            modelo,
            datos_con_features,
            fecha_inicio,
            fecha_fin,
            features
        )
        
        if predicciones is None or len(predicciones) == 0:
            logger.warning(f"[AUDIT] ⚠️ No se generaron predicciones para {ticker}")
            return {
                'asset_name': asset_name,
                'ticker': ticker,
                'rendimiento_total': None,
                'win_rate': None,
                'profit_factor': None,
                'max_drawdown': None,
                'error': 'No se generaron predicciones'
            }
        
        logger.info(f"[AUDIT] Predicciones generadas: {len(predicciones)}")
        
        # 6. Ejecutar backtesting
        logger.info(f"[AUDIT] Ejecutando backtesting...")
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
                logger.warning(f"[AUDIT] Error leyendo CSV: {str(e)}")
        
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
        
        logger.info(f"[AUDIT] ✅ Completado: {asset_name}")
        logger.info(f"[AUDIT]   Rendimiento: {rendimiento_bz:.2f}%")
        logger.info(f"[AUDIT]   Win Rate: {win_rate:.2f}%" if win_rate is not None else "[AUDIT]   Win Rate: N/A")
        logger.info(f"[AUDIT]   Profit Factor: {profit_factor:.2f}" if profit_factor is not None else "[AUDIT]   Profit Factor: N/A")
        logger.info(f"[AUDIT]   Max Drawdown: {max_drawdown:.2f}%" if max_drawdown is not None else "[AUDIT]   Max Drawdown: N/A")
        
        return resultado
        
    except Exception as e:
        logger.error(f"[AUDIT] ❌ Error procesando {asset_name}: {str(e)}", exc_info=True)
        return {
            'asset_name': asset_name,
            'ticker': asset_name.upper().replace('_', '-'),
            'rendimiento_total': None,
            'win_rate': None,
            'profit_factor': None,
            'max_drawdown': None,
            'error': str(e)[:100]  # Limitar longitud del error
        }


def audit_fleet() -> pd.DataFrame:
    """
    Ejecuta auditoría para todos los activos.
    
    Returns:
        DataFrame con los resultados
    """
    # Buscar directorio de activos
    assets_dir = find_assets_directory()
    if assets_dir is None:
        logger.error("[AUDIT] ❌ No se puede continuar sin directorio de activos")
        return pd.DataFrame()
    
    # Escanear archivos
    asset_files = scan_asset_files(assets_dir)
    
    if not asset_files:
        logger.warning("[AUDIT] ⚠️ No se encontraron archivos de configuración")
        return pd.DataFrame()
    
    logger.info(f"[AUDIT] 📊 Total de activos a auditar: {len(asset_files)}")
    logger.info("=" * 80)
    
    resultados = []
    
    # Procesar cada activo
    for i, asset_name in enumerate(asset_files, 1):
        logger.info(f"\n[AUDIT] [{i}/{len(asset_files)}] Procesando: {asset_name}")
        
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
    csv_path = 'reports/FLEET_PERFORMANCE_SUMMARY.csv'
    
    # Asegurar que todas las columnas necesarias estén presentes
    columnas_requeridas = ['asset_name', 'ticker', 'rendimiento_total', 'win_rate', 'profit_factor', 'max_drawdown', 'error']
    for col in columnas_requeridas:
        if col not in df.columns:
            df[col] = None
    
    # Reordenar columnas
    df = df[columnas_requeridas]
    
    df.to_csv(csv_path, index=False)
    logger.info(f"[AUDIT] ✅ Resumen guardado en: {csv_path}")
    return csv_path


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


def calcular_simulacion_portafolio(df: pd.DataFrame, capital_inicial: float = 10000.0) -> Dict:
    """
    Calcula la simulación financiera del portafolio usando la lógica de ponderación por Tiers.
    
    Args:
        df: DataFrame con los resultados de backtesting
        capital_inicial: Capital inicial para la simulación (default: $10,000)
    
    Returns:
        Diccionario con los resultados de la simulación
    """
    # Convertir rendimiento a numérico
    df['rendimiento_total'] = pd.to_numeric(df['rendimiento_total'], errors='coerce')
    
    # Agrupar por Tier
    resultados_por_tier = {
        'TIER_1': [],
        'TIER_2': [],
        'TIER_3': []
    }
    
    for _, row in df.iterrows():
        ticker = row['ticker']
        tier = determinar_tier_ticker(ticker)
        if tier and pd.notna(row['rendimiento_total']):
            resultados_por_tier[tier].append({
                'ticker': ticker,
                'rendimiento': row['rendimiento_total']
            })
    
    # Obtener cantidad total de activos por Tier (de configuración)
    cantidad_activos_por_tier = {
        'TIER_1': len(TIER_1_ASSETS),
        'TIER_2': len(TIER_2_ASSETS),
        'TIER_3': len(TIER_3_ASSETS)
    }
    
    # Calcular capital final por Tier
    capital_final_por_tier = {}
    rendimiento_promedio_por_tier = {}
    
    for tier, activos in resultados_por_tier.items():
        # Obtener cantidad total de activos en este Tier (de configuración)
        total_activos_tier = cantidad_activos_por_tier.get(tier, 1)
        
        if not activos:
            capital_final_por_tier[tier] = 0.0
            rendimiento_promedio_por_tier[tier] = 0.0
            continue
        
        # Calcular rendimiento promedio del Tier (solo de los que tienen resultados)
        rendimientos = [a['rendimiento'] for a in activos]
        rendimiento_promedio = sum(rendimientos) / len(rendimientos)
        rendimiento_promedio_por_tier[tier] = rendimiento_promedio
        
        # Calcular capital asignado al Tier (con buffer 95%)
        allocation_pct = TIER_ALLOCATION.get(tier, 0.0)
        capital_tier = capital_inicial * allocation_pct * 0.95  # Buffer de seguridad
        
        # Dividir entre cantidad TOTAL de activos en el Tier (de configuración)
        capital_por_activo = capital_tier / total_activos_tier
        
        # Calcular capital final: cada activo con resultados genera su rendimiento
        # Los activos sin resultados mantienen su capital inicial (sin ganancia ni pérdida)
        capital_final_tier = 0.0
        
        # Activos con resultados
        for activo in activos:
            capital_final_activo = capital_por_activo * (1 + activo['rendimiento'] / 100)
            capital_final_tier += capital_final_activo
        
        # Activos sin resultados (mantienen capital inicial)
        activos_sin_resultados = total_activos_tier - len(activos)
        capital_final_tier += capital_por_activo * activos_sin_resultados
        
        capital_final_por_tier[tier] = capital_final_tier
    
    # Capital total final
    capital_total_final = sum(capital_final_por_tier.values())
    roi_total = ((capital_total_final - capital_inicial) / capital_inicial) * 100
    
    return {
        'capital_inicial': capital_inicial,
        'capital_final_por_tier': capital_final_por_tier,
        'rendimiento_promedio_por_tier': rendimiento_promedio_por_tier,
        'capital_total_final': capital_total_final,
        'roi_total': roi_total
    }


def imprimir_tabla(df: pd.DataFrame):
    """Imprime la tabla agrupada por Tiers con simulación financiera."""
    if df.empty:
        print("\n❌ No hay resultados para mostrar")
        return
    
    # Convertir rendimiento a numérico
    df['rendimiento_total'] = pd.to_numeric(df['rendimiento_total'], errors='coerce')
    
    # Agregar columna de Tier
    df['tier'] = df['ticker'].apply(determinar_tier_ticker)
    
    # Filtrar solo activos que están en algún Tier
    df_tiers = df[df['tier'].notna()].copy()
    
    print("\n" + "=" * 60)
    print("📊 REPORTE DE FLOTA - GESTIÓN PONDERADA (TIERS)")
    print("=" * 60)
    print()
    
    # Definir orden y etiquetas de Tiers
    tier_info = {
        'TIER_1': {'label': 'TIER 1 (Elite)', 'assets': TIER_1_ASSETS},
        'TIER_2': {'label': 'TIER 2 (Strong)', 'assets': TIER_2_ASSETS},
        'TIER_3': {'label': 'TIER 3 (Speculative)', 'assets': TIER_3_ASSETS}
    }
    
    # Imprimir cada Tier
    for tier_key, tier_data in tier_info.items():
        print(f"--- {tier_data['label']} ---")
        
        # Filtrar activos de este Tier
        df_tier = df_tiers[df_tiers['tier'] == tier_key].copy()
        
        if df_tier.empty:
            print("  (Sin resultados)")
            print()
            continue
        
        # Ordenar por rendimiento descendente
        df_tier = df_tier.sort_values('rendimiento_total', ascending=False, na_position='last')
        
        # Imprimir encabezado
        print(f"{'Activo':<12} | {'Rendimiento':<12} | {'PF':<8}")
        print("-" * 40)
        
        # Imprimir cada activo
        for _, row in df_tier.iterrows():
            ticker = row['ticker']
            rendimiento = row['rendimiento_total']
            profit_factor = row['profit_factor']
            
            # Formatear rendimiento
            if pd.notna(rendimiento):
                rendimiento_str = f"+{rendimiento:.1f}%" if rendimiento >= 0 else f"{rendimiento:.1f}%"
            else:
                rendimiento_str = "N/A"
            
            # Formatear profit factor
            if pd.notna(profit_factor):
                pf_str = f"{profit_factor:.2f}"
            else:
                pf_str = "N/A"
            
            print(f"{ticker:<12} | {rendimiento_str:<12} | {pf_str:<8}")
        
        print()
    
    # Calcular y mostrar simulación financiera
    print("=" * 60)
    print("💰 SIMULACIÓN DE PORTAFOLIO ($10k Inicial)")
    
    simulacion = calcular_simulacion_portafolio(df, capital_inicial=10000.0)
    
    for tier_key in ['TIER_1', 'TIER_2', 'TIER_3']:
        capital_final = simulacion['capital_final_por_tier'].get(tier_key, 0.0)
        rendimiento_prom = simulacion['rendimiento_promedio_por_tier'].get(tier_key, 0.0)
        tier_label = tier_info[tier_key]['label'].split('(')[0].strip()
        print(f"  Capital Final {tier_label}: ${capital_final:,.2f} (Rend. Prom: {rendimiento_prom:+.2f}%)")
    
    print("-" * 60)
    capital_total = simulacion['capital_total_final']
    roi_total = simulacion['roi_total']
    print(f"🚀 CAPITAL TOTAL: ${capital_total:,.2f}  (ROI: {roi_total:+.2f}%)")
    print("=" * 60)
    
    # Estadísticas adicionales
    rendimientos_validos = df['rendimiento_total'].dropna()
    if len(rendimientos_validos) > 0:
        print()
        print("=" * 60)
        print("📈 ESTADÍSTICAS RESUMEN")
        print("=" * 60)
        print(f"Total de activos procesados: {len(df)}")
        print(f"Activos con resultados válidos: {len(rendimientos_validos)}")
        print(f"Mejor rendimiento: {rendimientos_validos.max():.2f}%")
        print(f"Peor rendimiento: {rendimientos_validos.min():.2f}%")
        print(f"Rendimiento promedio: {rendimientos_validos.mean():.2f}%")
        print(f"Rendimiento mediano: {rendimientos_validos.median():.2f}%")
        print("=" * 60)


def main():
    """Función principal."""
    start_time = datetime.now()
    
    print("=" * 100)
    print("BZ ALPHA - AUDITOR DE FLOTA DE MODELOS")
    print("=" * 100)
    print(f"Inicio: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    logger.info("=" * 80)
    logger.info("INICIO DE AUDITORÍA DE FLOTA")
    logger.info("=" * 80)
    
    try:
        # Ejecutar auditoría
        df = audit_fleet()
        
        if df.empty:
            logger.error("[AUDIT] ❌ No se generaron resultados")
            print("\n❌ No se generaron resultados")
            return 1
        
        # Guardar resumen
        csv_path = guardar_resumen(df)
        
        # Imprimir tabla
        imprimir_tabla(df)
        
        # Tiempo total
        end_time = datetime.now()
        duration = end_time - start_time
        print(f"\n⏱️  Tiempo total: {duration}")
        logger.info(f"Tiempo total de ejecución: {duration}")
        
        return 0
        
    except KeyboardInterrupt:
        logger.warning("[AUDIT] ⚠️  Proceso interrumpido por el usuario (Ctrl+C)")
        print("\n⚠️  Proceso interrumpido por el usuario")
        return 130
        
    except Exception as e:
        logger.critical(f"[AUDIT] ❌ Error crítico: {str(e)}", exc_info=True)
        print(f"\n❌ Error crítico: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

