"""
BZ Alpha - Pipeline Principal
Sistema de trading algorítmico con Walk-Forward Analysis.

Este es el orquestador principal que ejecuta todo el pipeline de BZ Alpha
de manera modular y profesional siguiendo el plano de construcción.

VERSIÓN OPTIMIZACIÓN TSL: Este script prueba múltiples valores de Trailing Stop Loss
para encontrar el valor óptimo del parámetro.
"""

from datetime import datetime
import pandas as pd

# Importar configuraciones
from src.config import TICKER, FECHA_INICIO, FECHA_FIN

# Importar módulos del pipeline
from src.data_manager import descargar_datos
from src.feature_engineering import crear_caracteristicas
from src.model_trainer import optimizar_hiperparametros, analizar_importancia_features, entrenar_modelo_ventana
from src.backtester import ejecutar_walk_forward_analysis, ejecutar_backtesting
from src.config import FEATURES


def ejecutar_pipeline_backtest() -> None:
    """
    Ejecuta el pipeline completo de backtesting de BZ Alpha.
    
    Orquesta la ejecución completa del sistema de trading algorítmico:
    1. Descarga y validación de datos
    2. Creación de características técnicas
    3. Walk-Forward Analysis
    4. Backtesting y evaluación
    
    Esta función contiene toda la lógica de backtesting y optimización.
    Para ejecutar el bot en vivo, se creará una función separada: ejecutar_bot_en_vivo()
    """
    print("*** BZ ALPHA - SISTEMA DE TRADING ALGORÍTMICO ***")
    print("=" * 60)
    
    print(f"[CONFIG] Configuración BZ Alpha:")
    print(f"   * Activo: {TICKER}")
    print(f"   * Período: {FECHA_INICIO} a {FECHA_FIN}")
    print(f"   * Sistema: Walk-Forward Analysis con correcciones críticas")
    
    try:
        # ====================================================================
        # PASO 1: DESCARGA DE DATOS
        # ====================================================================
        print("\n" + "=" * 60)
        print("[STEP 1] DESCARGA DE DATOS HISTÓRICOS")
        print("=" * 60)
        
        datos_raw = descargar_datos(TICKER, FECHA_INICIO, FECHA_FIN)
        if datos_raw is None or datos_raw.empty:
            print("[FAIL] No se pudieron obtener los datos.")
            return
        
        print(f"[SUCCESS] Datos descargados: {len(datos_raw)} registros")
        
        # ====================================================================
        # PASO 2: CREACIÓN DE CARACTERÍSTICAS TÉCNICAS
        # ====================================================================
        print("\n" + "=" * 60)
        print("[STEP 2] CREACIÓN DE CARACTERÍSTICAS TÉCNICAS")
        print("=" * 60)
        
        datos_completos = crear_caracteristicas(datos_raw)
        if datos_completos is None or datos_completos.empty:
            print("[FAIL] No se pudieron crear las características.")
            return
        
        print(f"[SUCCESS] Dataset preparado: {len(datos_completos)} registros")
        
        # ====================================================================
        # PASO 2.5: OPTIMIZACIÓN DE HIPERPARÁMETROS
        # ====================================================================
        print("\n" + "=" * 60)
        print("[STEP 2.5] OPTIMIZACIÓN DE HIPERPARÁMETROS")
        print("=" * 60)
        
        # Crear subconjunto de datos para optimización (primeros 3 años)
        fecha_inicio_optim = datos_completos.index[0]
        fecha_fin_optim = fecha_inicio_optim + pd.DateOffset(years=3)
        
        # Asegurar que no excedemos los datos disponibles
        if fecha_fin_optim > datos_completos.index[-1]:
            fecha_fin_optim = datos_completos.index[-1]
        
        datos_optimizacion = datos_completos.loc[fecha_inicio_optim:fecha_fin_optim].copy()
        
        print(f"[OPTIM] Conjunto de datos para optimización:")
        print(f"        - Fecha inicio: {datos_optimizacion.index[0].date()}")
        print(f"        - Fecha fin: {datos_optimizacion.index[-1].date()}")
        print(f"        - Total registros: {len(datos_optimizacion)}")
        
        # Definir grilla de parámetros para búsqueda
        param_grid = {
            'n_estimators': [50, 100, 200],
            'max_depth': [5, 10, 20, None],
            'min_samples_leaf': [5, 10, 20],
            'max_features': ['sqrt', 'log2']
        }
        
        # Ejecutar optimización
        best_params = optimizar_hiperparametros(datos_optimizacion, param_grid)
        
        print(f"\n[SUCCESS] Optimización completada")
        print(f"[INFO] Mejores parámetros a usar en Walk-Forward Analysis:")
        for param, value in best_params.items():
            print(f"       * {param}: {value}")
        
        # ====================================================================
        # PASO 3: WALK-FORWARD ANALYSIS CON HIPERPARÁMETROS OPTIMIZADOS
        # ====================================================================
        print("\n" + "=" * 60)
        print("[STEP 3] WALK-FORWARD ANALYSIS CON HIPERPARÁMETROS OPTIMIZADOS")
        print("=" * 60)
        
        predicciones_consolidadas = ejecutar_walk_forward_analysis(datos_completos, best_params)
        
        if predicciones_consolidadas is None or predicciones_consolidadas.empty:
            print("[FAIL] Walk-Forward Analysis falló.")
            return
        
        print(f"[SUCCESS] Predicciones out-of-sample generadas: {len(predicciones_consolidadas)}")
        
        # ====================================================================
        # PASO 3.5: ANÁLISIS DE IMPORTANCIA DE CARACTERÍSTICAS
        # ====================================================================
        print("\n" + "=" * 60)
        print("[STEP 3.5] ANÁLISIS DE IMPORTANCIA DE CARACTERÍSTICAS")
        print("=" * 60)
        
        # Entrenar un modelo representativo en los primeros 3 años para análisis
        fecha_inicio_analisis = datos_completos.index[0]
        fecha_fin_analisis = fecha_inicio_analisis + pd.DateOffset(years=3)
        
        print(f"[IMPORTANCE] Entrenando modelo representativo para análisis...")
        print(f"[IMPORTANCE] Período: {fecha_inicio_analisis.date()} a {fecha_fin_analisis.date()}")
        
        modelo_analisis = entrenar_modelo_ventana(
            datos_completos,
            fecha_inicio_analisis.strftime('%Y-%m-%d'),
            fecha_fin_analisis.strftime('%Y-%m-%d'),
            best_params
        )
        
        if modelo_analisis is not None:
            # Analizar importancia de características
            df_importancia = analizar_importancia_features(modelo_analisis, FEATURES)
            
            print(f"\n[IMPORTANCE] === IMPORTANCIA DE CARACTERÍSTICAS ===")
            print(f"[IMPORTANCE] Ranking de características (más importante → menos):\n")
            
            for idx, row in df_importancia.iterrows():
                barra = "█" * int(row['Importancia'] * 100)
                print(f"  {idx+1}. {row['Característica']:20s} | {row['Importancia']:.4f} | {barra}")
            
            print(f"\n[IMPORTANCE] === RESUMEN ===")
            top_3 = df_importancia.head(3)['Característica'].tolist()
            bottom_3 = df_importancia.tail(3)['Característica'].tolist()
            print(f"[IMPORTANCE] Top 3 más importantes: {', '.join(top_3)}")
            print(f"[IMPORTANCE] Bottom 3 menos importantes: {', '.join(bottom_3)}")
            
            # Identificar features con muy baja importancia
            umbral_bajo = 0.05
            features_bajas = df_importancia[df_importancia['Importancia'] < umbral_bajo]
            if not features_bajas.empty:
                print(f"\n[IMPORTANCE] ⚠️ Features con importancia < {umbral_bajo}:")
                for _, row in features_bajas.iterrows():
                    print(f"             - {row['Característica']}: {row['Importancia']:.4f}")
                print(f"[IMPORTANCE] Estas features podrían eliminarse para simplificar el modelo.")
        else:
            print("[WARNING] No se pudo entrenar modelo para análisis de importancia")
        
        # ====================================================================
        # PASO 4: OPTIMIZACIÓN DE TRAILING STOP LOSS
        # ====================================================================
        print("\n" + "=" * 60)
        print("[STEP 4] OPTIMIZACIÓN DE TRAILING STOP LOSS")
        print("=" * 60)
        
        # Lista de valores TSL a probar
        tsl_a_probar = [0.05, 0.10, 0.15, 0.20]
        resultados_tsl = []
        
        print(f"[TSL OPTIM] Probando {len(tsl_a_probar)} valores diferentes de TSL...")
        print(f"[TSL OPTIM] Valores a probar: {[f'{tsl:.0%}' for tsl in tsl_a_probar]}")
        
        # Bucle para probar cada valor de TSL
        for idx, tsl in enumerate(tsl_a_probar, 1):
            print("\n" + "=" * 60)
            print(f"[TSL OPTIM] PRUEBA {idx}/{len(tsl_a_probar)}: TSL = {tsl:.0%}")
            print("=" * 60)
            
            # Ejecutar backtesting con el valor de TSL actual
            rendimiento_bz_alpha, rendimiento_buy_hold, metricas_bz = ejecutar_backtesting(
                datos_completos=datos_completos,
                predicciones=predicciones_consolidadas,
                ticker=TICKER,
                tsl_valor=tsl
            )
            
            # Almacenar resultados
            resultados_tsl.append({
                'TSL': f'{tsl:.0%}',
                'TSL_decimal': tsl,
                'Rendimiento_Total': rendimiento_bz_alpha,
                'Sharpe_Ratio': metricas_bz.get('sharpe_ratio', 0.0),
                'Max_Drawdown': metricas_bz.get('max_drawdown', 0.0),
                'Volatilidad': metricas_bz.get('volatilidad', 0.0)
            })
            
            print(f"[TSL OPTIM] TSL {tsl:.0%} completado: Rendimiento = {rendimiento_bz_alpha:.2f}%")
        
        # ====================================================================
        # PASO 5: ANÁLISIS COMPARATIVO Y RECOMENDACIÓN
        # ====================================================================
        print("\n" + "=" * 80)
        print("*** ANÁLISIS COMPARATIVO DE TRAILING STOP LOSS ***")
        print("=" * 80)
        
        # Crear DataFrame con resultados
        df_resultados = pd.DataFrame(resultados_tsl)
        
        # Mostrar tabla comparativa
        print("\n📊 TABLA COMPARATIVA DE RESULTADOS:\n")
        print(df_resultados.to_string(index=False))
        
        # Encontrar el mejor valor según diferentes métricas
        mejor_rendimiento = df_resultados.loc[df_resultados['Rendimiento_Total'].idxmax()]
        mejor_sharpe = df_resultados.loc[df_resultados['Sharpe_Ratio'].idxmax()]
        menor_drawdown = df_resultados.loc[df_resultados['Max_Drawdown'].idxmax()]  # Máximo porque es negativo
        
        print("\n" + "=" * 80)
        print("🏆 ANÁLISIS DE RESULTADOS:")
        print("=" * 80)
        
        print(f"\n1. MEJOR RENDIMIENTO TOTAL:")
        print(f"   TSL: {mejor_rendimiento['TSL']}")
        print(f"   Rendimiento: {mejor_rendimiento['Rendimiento_Total']:.2f}%")
        print(f"   Sharpe Ratio: {mejor_rendimiento['Sharpe_Ratio']:.3f}")
        print(f"   Max Drawdown: {mejor_rendimiento['Max_Drawdown']:.2f}%")
        
        print(f"\n2. MEJOR SHARPE RATIO (Mejor relación riesgo/retorno):")
        print(f"   TSL: {mejor_sharpe['TSL']}")
        print(f"   Rendimiento: {mejor_sharpe['Rendimiento_Total']:.2f}%")
        print(f"   Sharpe Ratio: {mejor_sharpe['Sharpe_Ratio']:.3f}")
        print(f"   Max Drawdown: {mejor_sharpe['Max_Drawdown']:.2f}%")
        
        print(f"\n3. MENOR DRAWDOWN (Menor pérdida máxima):")
        print(f"   TSL: {menor_drawdown['TSL']}")
        print(f"   Rendimiento: {menor_drawdown['Rendimiento_Total']:.2f}%")
        print(f"   Sharpe Ratio: {menor_drawdown['Sharpe_Ratio']:.3f}")
        print(f"   Max Drawdown: {menor_drawdown['Max_Drawdown']:.2f}%")
        
        # ====================================================================
        # RECOMENDACIÓN PROFESIONAL
        # ====================================================================
        print("\n" + "=" * 80)
        print("💡 RECOMENDACIÓN PROFESIONAL:")
        print("=" * 80)
        
        # Calcular un score compuesto (ponderado)
        # 40% Rendimiento, 40% Sharpe, 20% Drawdown
        df_resultados['Score_Compuesto'] = (
            0.40 * (df_resultados['Rendimiento_Total'] / df_resultados['Rendimiento_Total'].max()) +
            0.40 * (df_resultados['Sharpe_Ratio'] / df_resultados['Sharpe_Ratio'].max()) +
            0.20 * (df_resultados['Max_Drawdown'] / df_resultados['Max_Drawdown'].max())
        )
        
        mejor_compuesto = df_resultados.loc[df_resultados['Score_Compuesto'].idxmax()]
        
        print(f"\nBasado en un análisis multifactorial (40% Rendimiento, 40% Sharpe, 20% Drawdown):")
        print(f"\n🎯 VALOR TSL ÓPTIMO RECOMENDADO: {mejor_compuesto['TSL']}")
        print(f"\n   Justificación:")
        print(f"   • Rendimiento Total: {mejor_compuesto['Rendimiento_Total']:.2f}%")
        print(f"   • Sharpe Ratio: {mejor_compuesto['Sharpe_Ratio']:.3f}")
        print(f"   • Max Drawdown: {mejor_compuesto['Max_Drawdown']:.2f}%")
        print(f"   • Volatilidad Anualizada: {mejor_compuesto['Volatilidad']:.2f}%")
        print(f"   • Score Compuesto: {mejor_compuesto['Score_Compuesto']:.4f}")
        
        # Análisis adicional
        valor_baseline = 0.10
        resultado_baseline = df_resultados[df_resultados['TSL_decimal'] == valor_baseline].iloc[0]
        mejora_vs_baseline = mejor_compuesto['Rendimiento_Total'] - resultado_baseline['Rendimiento_Total']
        
        print(f"\n📈 COMPARACIÓN vs BASELINE (TSL 10%):")
        print(f"   • Baseline (TSL 10%): {resultado_baseline['Rendimiento_Total']:.2f}%")
        print(f"   • Óptimo (TSL {mejor_compuesto['TSL']}): {mejor_compuesto['Rendimiento_Total']:.2f}%")
        print(f"   • Mejora: {mejora_vs_baseline:+.2f}pp")
        
        if mejora_vs_baseline > 0:
            print(f"   • [SUCCESS] El TSL óptimo mejora el rendimiento baseline")
        else:
            print(f"   • [INFO] El baseline ya es competitivo")
        
        # ====================================================================
        # RESUMEN FINAL
        # ====================================================================
        print("\n" + "=" * 80)
        print("*** PIPELINE DE OPTIMIZACIÓN TSL COMPLETADO ***")
        print("=" * 80)
        
        print(f"\n[SUCCESS] Optimización completada exitosamente:")
        print(f"   * [OK] {len(tsl_a_probar)} valores de TSL probados")
        print(f"   * [OK] Mejor rendimiento encontrado: {mejor_rendimiento['Rendimiento_Total']:.2f}% (TSL {mejor_rendimiento['TSL']})")
        print(f"   * [OK] Mejor Sharpe Ratio: {mejor_sharpe['Sharpe_Ratio']:.3f} (TSL {mejor_sharpe['TSL']})")
        print(f"   * [OK] TSL óptimo recomendado: {mejor_compuesto['TSL']}")
        
        print(f"\n[FILES] Gráficos guardados en: charts/")
        print(f"[READY] Sistema BZ Alpha optimizado y listo para producción")
        
    except Exception as e:
        print(f"\n[CRITICAL] ERROR CRÍTICO EN EL PIPELINE: {str(e)}")
        print(f"[DEBUG] Tipo de error: {type(e).__name__}")
        import traceback
        print(f"[DEBUG] Traceback completo:")
        traceback.print_exc()
        raise


def main() -> None:
    """
    Punto de entrada principal del sistema BZ Alpha.
    
    Esta función decide qué pipeline ejecutar:
    - Backtesting y optimización (por defecto)
    - Trading en vivo (futuro)
    """
    # Por ahora, ejecutamos el pipeline de backtesting
    # En el futuro, aquí se podrá seleccionar entre:
    # - ejecutar_pipeline_backtest()
    # - ejecutar_bot_en_vivo()
    ejecutar_pipeline_backtest()


if __name__ == "__main__":
    # Ejecutar pipeline principal
    main()