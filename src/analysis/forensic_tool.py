"""
BZ Alpha - Herramienta de Análisis Forense
Análisis profundo de operaciones para identificar patrones de pérdidas.

Este script analiza el historial de trades para encontrar:
- Patrones temporales (días de la semana, duración)
- Rachas perdedoras
- Operaciones problemáticas
- Oportunidades de mejora
"""

import sys
import os
# Añadir el directorio raíz al path
sys.path.append(os.getcwd())

import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
from typing import Optional
import glob

from src.core.logger_config import setup_logging

# Configurar logger
logger = setup_logging()


def encontrar_csv_mas_reciente(directorio: str = 'reports') -> Optional[str]:
    """
    Encuentra el archivo CSV más reciente en el directorio especificado.
    
    Args:
        directorio: Directorio donde buscar los CSVs
        
    Returns:
        Ruta al CSV más reciente o None si no se encuentra ninguno
    """
    try:
        # Buscar todos los archivos CSV que coincidan con el patrón
        patron = os.path.join(directorio, 'trade_log*.csv')
        archivos = glob.glob(patron)
        
        if not archivos:
            logger.warning(f"[FORENSIC] No se encontraron archivos CSV en {directorio}/")
            return None
        
        # Ordenar por fecha de modificación (más reciente primero)
        archivos.sort(key=os.path.getmtime, reverse=True)
        archivo_mas_reciente = archivos[0]
        
        logger.info(f"[FORENSIC] Archivo CSV encontrado: {archivo_mas_reciente}")
        logger.info(f"[FORENSIC] Última modificación: {datetime.fromtimestamp(os.path.getmtime(archivo_mas_reciente))}")
        
        return archivo_mas_reciente
        
    except Exception as e:
        logger.error(f"[FORENSIC] Error buscando CSV: {str(e)}")
        return None


def cargar_datos(csv_path: str) -> Optional[pd.DataFrame]:
    """
    Carga y limpia los datos del CSV de trades.
    
    Args:
        csv_path: Ruta al archivo CSV
        
    Returns:
        DataFrame limpio con los datos o None si hay error
    """
    try:
        logger.info(f"[FORENSIC] Cargando datos desde: {csv_path}")
        
        # Cargar CSV
        df = pd.read_csv(csv_path)
        
        logger.info(f"[FORENSIC] Total de registros cargados: {len(df)}")
        
        # Limpieza de datos
        # Convertir fechas a datetime
        df['entry_date'] = pd.to_datetime(df['entry_date'])
        df['exit_date'] = pd.to_datetime(df['exit_date'])
        
        # Asegurar que los números sean float
        columnas_numericas = ['holding_period', 'entry_price', 'exit_price', 'return_pct']
        for col in columnas_numericas:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # Eliminar filas con valores nulos críticos
        filas_antes = len(df)
        df = df.dropna(subset=['entry_date', 'exit_date', 'return_pct'])
        filas_despues = len(df)
        
        if filas_antes != filas_despues:
            logger.warning(f"[FORENSIC] Se eliminaron {filas_antes - filas_despues} filas con datos incompletos")
        
        logger.info(f"[FORENSIC] Datos válidos: {len(df)} operaciones")
        logger.info(f"[FORENSIC] Período: {df['entry_date'].min().date()} a {df['exit_date'].max().date()}")
        
        return df
        
    except Exception as e:
        logger.error(f"[FORENSIC] Error cargando datos: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def analizar_rendimiento_por_dia_semana(df: pd.DataFrame) -> None:
    """
    Analiza el rendimiento agrupado por día de la semana.
    
    Args:
        df: DataFrame con los trades
    """
    try:
        logger.info("\n" + "=" * 70)
        logger.info("📅 ANÁLISIS POR DÍA DE LA SEMANA")
        logger.info("=" * 70)
        
        # Extraer día de la semana de la fecha de entrada
        df['dia_semana'] = df['entry_date'].dt.day_name()
        df['dia_semana_num'] = df['entry_date'].dt.dayofweek
        
        # Ordenar por día de la semana (Lunes=0, Domingo=6)
        orden_dias = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        df['dia_semana'] = pd.Categorical(df['dia_semana'], categories=orden_dias, ordered=True)
        
        # Calcular Win Rate por día (sintaxis moderna para evitar warnings)
        # Selecciona la columna explícitamente ANTES de aplicar la lambda
        # Nota: win_rate se calcula directamente en el loop para evitar warnings de pandas
        
        # Mostrar resultados
        logger.info("\n📊 ESTADÍSTICAS POR DÍA:")
        logger.info("-" * 70)
        
        for dia in orden_dias:
            if dia in df['dia_semana'].cat.categories:
                datos_dia = df[df['dia_semana'] == dia]
                total_trades = len(datos_dia)
                ganadores = len(datos_dia[datos_dia['return_pct'] > 0])
                win_rate = (ganadores / total_trades * 100) if total_trades > 0 else 0
                pnl_promedio = datos_dia['return_pct'].mean()
                pnl_total = datos_dia['return_pct'].sum()
                
                # Emoji indicador
                if pnl_promedio > 0:
                    emoji = "✅"
                elif pnl_promedio < -2:
                    emoji = "🔴"
                else:
                    emoji = "⚠️"
                
                logger.info(f"{emoji} {dia:12s} | Trades: {total_trades:3d} | Win Rate: {win_rate:5.1f}% | "
                          f"P&L Promedio: {pnl_promedio:+7.2f}% | P&L Total: {pnl_total:+8.2f}%")
        
        # Identificar días problemáticos
        pnl_por_dia = df.groupby('dia_semana', observed=True)['return_pct'].mean()
        peor_dia = pnl_por_dia.idxmin()
        mejor_dia = pnl_por_dia.idxmax()
        
        logger.info("\n🎯 INSIGHTS:")
        logger.info(f"   • Mejor día: {mejor_dia} (P&L promedio: {pnl_por_dia[mejor_dia]:+.2f}%)")
        logger.info(f"   • Peor día:  {peor_dia} (P&L promedio: {pnl_por_dia[peor_dia]:+.2f}%)")
        
        if pnl_por_dia[peor_dia] < -1:
            logger.warning(f"   ⚠️ ADVERTENCIA: {peor_dia} muestra pérdidas sistemáticas. Considerar filtrar operaciones este día.")
        
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"[FORENSIC] Error en análisis por día: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())


def analizar_rendimiento_por_duracion(df: pd.DataFrame) -> None:
    """
    Analiza el rendimiento agrupado por duración de la operación.
    
    Args:
        df: DataFrame con los trades
    """
    try:
        logger.info("\n" + "=" * 70)
        logger.info("⏱️  ANÁLISIS POR DURACIÓN DE OPERACIÓN")
        logger.info("=" * 70)
        
        # Crear categorías de duración
        def categorizar_duracion(dias):
            if dias <= 3:
                return "1-3 días (Corto)"
            elif dias <= 7:
                return "4-7 días (Medio)"
            else:
                return ">7 días (Largo)"
        
        df['categoria_duracion'] = df['holding_period'].apply(categorizar_duracion)
        
        # Ordenar categorías
        orden_categorias = ["1-3 días (Corto)", "4-7 días (Medio)", ">7 días (Largo)"]
        df['categoria_duracion'] = pd.Categorical(df['categoria_duracion'], categories=orden_categorias, ordered=True)
        
        # Agrupar por categoría
        logger.info("\n📊 ESTADÍSTICAS POR DURACIÓN:")
        logger.info("-" * 70)
        
        for categoria in orden_categorias:
            datos_cat = df[df['categoria_duracion'] == categoria]
            if len(datos_cat) > 0:
                total_trades = len(datos_cat)
                ganadores = len(datos_cat[datos_cat['return_pct'] > 0])
                win_rate = (ganadores / total_trades * 100) if total_trades > 0 else 0
                pnl_promedio = datos_cat['return_pct'].mean()
                pnl_total = datos_cat['return_pct'].sum()
                duracion_promedio = datos_cat['holding_period'].mean()
                
                # Emoji indicador
                if pnl_promedio > 0:
                    emoji = "✅"
                elif pnl_promedio < -2:
                    emoji = "🔴"
                else:
                    emoji = "⚠️"
                
                logger.info(f"{emoji} {categoria:20s} | Trades: {total_trades:3d} | Win Rate: {win_rate:5.1f}% | "
                          f"P&L Promedio: {pnl_promedio:+7.2f}% | P&L Total: {pnl_total:+8.2f}% | "
                          f"Duración Prom: {duracion_promedio:.1f} días")
        
        # Análisis de correlación duración vs rendimiento
        correlacion = df['holding_period'].corr(df['return_pct'])
        
        logger.info("\n🎯 INSIGHTS:")
        logger.info(f"   • Correlación Duración vs Rendimiento: {correlacion:.3f}")
        if correlacion < -0.2:
            logger.warning(f"   ⚠️ ADVERTENCIA: Correlación negativa fuerte. Las operaciones largas tienden a perder dinero.")
        elif correlacion > 0.2:
            logger.info(f"   ✅ Las operaciones más largas tienden a ser más rentables.")
        else:
            logger.info(f"   ℹ️  No hay correlación clara entre duración y rendimiento.")
        
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"[FORENSIC] Error en análisis por duración: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())


def analizar_rachas(df: pd.DataFrame) -> None:
    """
    Analiza las rachas ganadoras y perdedoras.
    
    Args:
        df: DataFrame con los trades
    """
    try:
        logger.info("\n" + "=" * 70)
        logger.info("🔥 ANÁLISIS DE RACHAS")
        logger.info("=" * 70)
        
        # Ordenar por fecha de entrada
        df_sorted = df.sort_values('entry_date').copy()
        
        # Identificar si cada trade es ganador o perdedor
        df_sorted['es_ganador'] = df_sorted['return_pct'] > 0
        
        # Calcular rachas
        rachas = []
        racha_actual = 1
        es_ganadora_actual = df_sorted.iloc[0]['es_ganador']
        fecha_inicio_racha = df_sorted.iloc[0]['entry_date']
        
        for idx in range(1, len(df_sorted)):
            es_ganador = df_sorted.iloc[idx]['es_ganador']
            
            if es_ganador == es_ganadora_actual:
                # Continuar la racha
                racha_actual += 1
            else:
                # Terminar racha anterior y empezar nueva
                rachas.append({
                    'tipo': 'Ganadora' if es_ganadora_actual else 'Perdedora',
                    'longitud': racha_actual,
                    'fecha_inicio': fecha_inicio_racha,
                    'fecha_fin': df_sorted.iloc[idx-1]['exit_date']
                })
                racha_actual = 1
                es_ganadora_actual = es_ganador
                fecha_inicio_racha = df_sorted.iloc[idx]['entry_date']
        
        # Agregar última racha
        rachas.append({
            'tipo': 'Ganadora' if es_ganadora_actual else 'Perdedora',
            'longitud': racha_actual,
            'fecha_inicio': fecha_inicio_racha,
            'fecha_fin': df_sorted.iloc[-1]['exit_date']
        })
        
        # Convertir a DataFrame
        df_rachas = pd.DataFrame(rachas)
        
        # Separar rachas ganadoras y perdedoras
        rachas_ganadoras = df_rachas[df_rachas['tipo'] == 'Ganadora']
        rachas_perdedoras = df_rachas[df_rachas['tipo'] == 'Perdedora']
        
        logger.info("\n📊 ESTADÍSTICAS DE RACHAS:")
        logger.info("-" * 70)
        
        if len(rachas_ganadoras) > 0:
            racha_ganadora_max = rachas_ganadoras.loc[rachas_ganadoras['longitud'].idxmax()]
            logger.info(f"✅ Racha Ganadora Más Larga: {racha_ganadora_max['longitud']} trades consecutivos")
            logger.info(f"   Período: {racha_ganadora_max['fecha_inicio'].date()} a {racha_ganadora_max['fecha_fin'].date()}")
            logger.info(f"   Promedio rachas ganadoras: {rachas_ganadoras['longitud'].mean():.1f} trades")
        
        if len(rachas_perdedoras) > 0:
            racha_perdedora_max = rachas_perdedoras.loc[rachas_perdedoras['longitud'].idxmax()]
            logger.info(f"\n🔴 Racha Perdedora Más Larga: {racha_perdedora_max['longitud']} trades consecutivos")
            logger.info(f"   Período: {racha_perdedora_max['fecha_inicio'].date()} a {racha_perdedora_max['fecha_fin'].date()}")
            logger.info(f"   Promedio rachas perdedoras: {rachas_perdedoras['longitud'].mean():.1f} trades")
            
            # Calcular pérdida total de la peor racha
            fecha_inicio = racha_perdedora_max['fecha_inicio']
            fecha_fin = racha_perdedora_max['fecha_fin']
            trades_racha = df_sorted[
                (df_sorted['entry_date'] >= fecha_inicio) & 
                (df_sorted['exit_date'] <= fecha_fin) &
                (df_sorted['es_ganador'] == False)
            ]
            perdida_total = trades_racha['return_pct'].sum()
            logger.info(f"   Pérdida Total: {perdida_total:.2f}%")
        
        logger.info(f"\n📈 Total de rachas: {len(df_rachas)}")
        logger.info(f"   • Rachas ganadoras: {len(rachas_ganadoras)}")
        logger.info(f"   • Rachas perdedoras: {len(rachas_perdedoras)}")
        
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"[FORENSIC] Error en análisis de rachas: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())


def mostrar_peores_operaciones(df: pd.DataFrame, top_n: int = 5) -> None:
    """
    Muestra las peores operaciones del historial.
    
    Args:
        df: DataFrame con los trades
        top_n: Número de peores operaciones a mostrar
    """
    try:
        logger.info("\n" + "=" * 70)
        logger.info(f"💥 TOP {top_n} PEORES OPERACIONES")
        logger.info("=" * 70)
        
        # Ordenar por return_pct (ascendente = peores primero)
        peores = df.nsmallest(top_n, 'return_pct')
        
        logger.info("\n📉 DESASTRES IDENTIFICADOS:")
        logger.info("-" * 70)
        
        for idx, (_, trade) in enumerate(peores.iterrows(), 1):
            logger.info(f"\n{idx}. Pérdida: {trade['return_pct']:.2f}%")
            logger.info(f"   📅 Entrada:  {trade['entry_date'].date()} @ ${trade['entry_price']:.2f}")
            logger.info(f"   📅 Salida:   {trade['exit_date'].date()} @ ${trade['exit_price']:.2f}")
            logger.info(f"   ⏱️  Duración: {trade['holding_period']:.0f} días")
            logger.info(f"   🎯 Razón:    {trade.get('exit_reason', 'N/A')}")
            
            # Día de la semana
            dia_semana = trade['entry_date'].strftime('%A')
            logger.info(f"   📆 Día:      {dia_semana}")
        
        # Análisis de patrones comunes
        logger.info("\n🎯 PATRONES COMUNES EN PÉRDIDAS:")
        logger.info("-" * 70)
        
        # Día de la semana más común en pérdidas
        peores['dia_semana'] = peores['entry_date'].dt.day_name()
        dia_mas_comun = peores['dia_semana'].mode()[0] if len(peores['dia_semana'].mode()) > 0 else "N/A"
        logger.info(f"   • Día de la semana más común: {dia_mas_comun}")
        
        # Duración promedio
        duracion_promedio = peores['holding_period'].mean()
        logger.info(f"   • Duración promedio: {duracion_promedio:.1f} días")
        
        # Razón de salida más común
        if 'exit_reason' in peores.columns:
            razon_mas_comun = peores['exit_reason'].mode()[0] if len(peores['exit_reason'].mode()) > 0 else "N/A"
            logger.info(f"   • Razón de salida más común: {razon_mas_comun}")
        
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"[FORENSIC] Error mostrando peores operaciones: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())


def generar_visualizacion(df: pd.DataFrame, output_path: str = 'charts/forensic_analysis.png') -> None:
    """
    Genera visualización de la curva de capital y días de mayores pérdidas.
    
    Args:
        df: DataFrame con los trades
        output_path: Ruta donde guardar el gráfico
    """
    try:
        logger.info(f"\n[FORENSIC] Generando visualización: {output_path}")
        
        # Crear directorio si no existe
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # Ordenar por fecha de entrada
        df_sorted = df.sort_values('entry_date').copy()
        
        # Calcular curva de capital acumulada (asumiendo capital inicial de $10,000)
        CAPITAL_INICIAL = 10000
        df_sorted['capital_acumulado'] = CAPITAL_INICIAL * (1 + df_sorted['return_pct'] / 100).cumprod()
        
        # Identificar días de mayores pérdidas (top 10)
        top_perdidas = df_sorted.nsmallest(10, 'return_pct')
        
        # Crear figura con subplots
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 10))
        
        # Gráfico 1: Curva de capital acumulada
        ax1.plot(df_sorted['exit_date'], df_sorted['capital_acumulado'], 
                linewidth=2, color='#2E86AB', label='Capital Acumulado')
        ax1.axhline(y=CAPITAL_INICIAL, color='gray', linestyle='--', alpha=0.5, label='Capital Inicial ($10,000)')
        
        # Marcar días de mayores pérdidas
        ax1.scatter(top_perdidas['exit_date'], 
                   df_sorted.loc[top_perdidas.index, 'capital_acumulado'],
                   color='red', s=100, marker='X', zorder=5, 
                   label='Top 10 Pérdidas', alpha=0.8)
        
        ax1.set_title('Curva de Capital Acumulada con Días de Mayores Pérdidas', fontsize=14, fontweight='bold')
        ax1.set_xlabel('Fecha')
        ax1.set_ylabel('Capital ($)')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # Gráfico 2: Distribución de retornos
        ax2.hist(df_sorted['return_pct'], bins=50, color='#A23B72', alpha=0.7, edgecolor='black')
        ax2.axvline(x=0, color='red', linestyle='--', linewidth=2, label='Break Even')
        ax2.axvline(x=df_sorted['return_pct'].mean(), color='green', linestyle='--', 
                   linewidth=2, label=f'Media: {df_sorted["return_pct"].mean():.2f}%')
        
        ax2.set_title('Distribución de Retornos por Operación', fontsize=14, fontweight='bold')
        ax2.set_xlabel('Retorno (%)')
        ax2.set_ylabel('Frecuencia')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(output_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info(f"[FORENSIC] ✅ Visualización guardada: {output_path}")
        
    except Exception as e:
        logger.error(f"[FORENSIC] Error generando visualización: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())


def ejecutar_analisis_forense() -> None:
    """
    Función principal que ejecuta todo el análisis forense.
    """
    try:
        logger.info("\n" + "=" * 70)
        logger.info("🔍 INICIANDO ANÁLISIS FORENSE - BZ ALPHA")
        logger.info("=" * 70)
        logger.info("Objetivo: Identificar patrones de pérdidas para mejorar la estrategia")
        logger.info("=" * 70)
        
        # Paso 1: Encontrar CSV más reciente
        csv_path = encontrar_csv_mas_reciente()
        if csv_path is None:
            logger.error("[FORENSIC] No se pudo encontrar archivo CSV. Abortando análisis.")
            return
        
        # Paso 2: Cargar y limpiar datos
        df = cargar_datos(csv_path)
        if df is None or len(df) == 0:
            logger.error("[FORENSIC] No se pudieron cargar datos válidos. Abortando análisis.")
            return
        
        # Paso 3: Ejecutar análisis
        analizar_rendimiento_por_dia_semana(df)
        analizar_rendimiento_por_duracion(df)
        analizar_rachas(df)
        mostrar_peores_operaciones(df, top_n=5)
        
        # Paso 4: Generar visualización
        generar_visualizacion(df)
        
        # Resumen final
        logger.info("\n" + "=" * 70)
        logger.info("✅ ANÁLISIS FORENSE COMPLETADO")
        logger.info("=" * 70)
        logger.info("Revisa los insights arriba para identificar oportunidades de mejora.")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"[FORENSIC] Error en análisis forense: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())


if __name__ == "__main__":
    # Ejecutar análisis forense
    ejecutar_analisis_forense()

