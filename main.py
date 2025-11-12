"""
BZ Alpha - Pipeline Principal
Sistema de trading algorítmico con Walk-Forward Analysis.

Este es el orquestador principal que ejecuta todo el pipeline de BZ Alpha
de manera modular y profesional siguiendo el plano de construcción.

VERSIÓN MULTI-ACTIVO: Este script puede trabajar con diferentes activos
cargando dinámicamente su configuración.
"""

import pandas as pd
import argparse
import importlib
import sys
import traceback

# Importar sistema de logging
from src.core.logger_config import setup_logging

# Importar sistema de notificaciones
from src.core.notifications import (
    enviar_notificacion_inicio,
    enviar_notificacion_exito,
    enviar_notificacion_error
)

# Importar módulos del pipeline core
from src.core.data_manager import descargar_datos
from src.core.broker_connection import AlpacaConnection

# Inicializar logger global
logger = setup_logging()


def cargar_configuracion_activo(asset_name: str):
    """
    Carga dinámicamente la configuración de un activo.
    
    Args:
        asset_name: Nombre del activo (ej: 'btc_usd', 'eth_usd')
    
    Returns:
        Módulo de configuración del activo
    """
    try:
        logger.info(f"[CONFIG] Cargando configuración para activo: {asset_name}")
        # Importar dinámicamente el módulo de configuración
        asset_config = importlib.import_module(f'config.assets.{asset_name}')
        logger.info(f"[CONFIG] ✅ Configuración cargada exitosamente")
        return asset_config
    except ModuleNotFoundError:
        logger.error(f"[CONFIG] ❌ No se encontró configuración para el activo: {asset_name}")
        logger.error(f"[CONFIG] Verifique que existe el archivo: config/assets/{asset_name}.py")
        sys.exit(1)
    except Exception as e:
        logger.error(f"[CONFIG] ❌ Error cargando configuración: {str(e)}")
        sys.exit(1)


def cargar_estrategia(strategy_name: str):
    """
    Carga dinámicamente los módulos de una estrategia.
    
    Args:
        strategy_name: Nombre de la estrategia (ej: 'btc_swing_v1')
    
    Returns:
        Tupla con (feature_engineering, model_trainer, backtester)
    """
    try:
        logger.info(f"[STRATEGY] Cargando estrategia: {strategy_name}")
        
        # Importar módulos de la estrategia
        feature_engineering = importlib.import_module(f'src.strategies.{strategy_name}.feature_engineering')
        model_trainer = importlib.import_module(f'src.strategies.{strategy_name}.model_trainer')
        backtester = importlib.import_module(f'src.strategies.{strategy_name}.backtester')
        
        logger.info(f"[STRATEGY] ✅ Estrategia cargada exitosamente")
        return feature_engineering, model_trainer, backtester
        
    except ModuleNotFoundError as e:
        logger.error(f"[STRATEGY] ❌ No se encontró la estrategia: {strategy_name}")
        logger.error(f"[STRATEGY] Error: {str(e)}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"[STRATEGY] ❌ Error cargando estrategia: {str(e)}")
        sys.exit(1)


def ejecutar_pipeline_backtest(asset_name: str = 'btc_usd', strategy_name: str = 'btc_swing_v1') -> None:
    """
    Ejecuta el pipeline completo de backtesting de BZ Alpha.
    
    Args:
        asset_name: Nombre del activo a analizar
        strategy_name: Nombre de la estrategia a utilizar
    """
    global traceback
    logger.info("*** BZ ALPHA - SISTEMA DE TRADING ALGORÍTMICO ***")
    logger.info("=" * 60)
    
    # Cargar configuración del activo
    asset_config = cargar_configuracion_activo(asset_name)
    
    # Cargar estrategia
    feature_engineering, model_trainer, backtester = cargar_estrategia(strategy_name)
    
    logger.info("[CONFIG] Configuración BZ Alpha:")
    logger.info(f"   * Activo: {asset_config.TICKER}")
    logger.info(f"   * Estrategia: {strategy_name}")
    logger.info(f"   * Período: {asset_config.FECHA_INICIO} a {asset_config.FECHA_FIN}")
    logger.info("   * Sistema: Walk-Forward Analysis con correcciones críticas")
    
    # ========================================================================
    # NOTIFICACIÓN: INICIO DE EJECUCIÓN
    # ========================================================================
    enviar_notificacion_inicio(asset_config.TICKER, asset_config.FECHA_INICIO, asset_config.FECHA_FIN)
    
    try:
        # ====================================================================
        # PASO 1: DESCARGA DE DATOS
        # ====================================================================
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 1] DESCARGA DE DATOS HISTÓRICOS")
        logger.info("=" * 60)
        
        datos_raw = descargar_datos(asset_config.TICKER, asset_config.FECHA_INICIO, asset_config.FECHA_FIN)
        if datos_raw is None or datos_raw.empty:
            logger.error("[FAIL] No se pudieron obtener los datos.")
            return
        
        logger.info(f"[SUCCESS] Datos descargados: {len(datos_raw)} registros")
        
        # ====================================================================
        # PASO 2: CREACIÓN DE CARACTERÍSTICAS TÉCNICAS
        # ====================================================================
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 2] CREACIÓN DE CARACTERÍSTICAS TÉCNICAS")
        logger.info("=" * 60)
        
        datos_completos = feature_engineering.crear_caracteristicas(datos_raw, target_column=asset_config.TARGET)
        if datos_completos is None or datos_completos.empty:
            logger.error("[FAIL] No se pudieron crear las características.")
            return
        
        logger.info(f"[SUCCESS] Dataset preparado: {len(datos_completos)} registros")
        
        # ====================================================================
        # PASO 2.5: OPTIMIZACIÓN MULTI-OBJETIVO DE HIPERPARÁMETROS CON OPTUNA
        # ====================================================================
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 2.5] OPTIMIZACIÓN MULTI-OBJETIVO CON OPTUNA (v3.5)")
        logger.info("=" * 60)
        
        # Inicializar best_params con None (será poblado por la optimización)
        best_params = None
        
        # Importar optimizador multi-objetivo de Optuna
        logger.info("[OPTIM] Importando módulo de optimización con Optuna...")
        try:
            from src.strategies.btc_swing_v1 import hyperparameter_optimizer
            logger.info("[OPTIM] ✅ Módulo importado correctamente")
        except ImportError as e:
            logger.error(f"\n[ERROR] ❌ Error importando módulo de optimización: {str(e)}")
            logger.error("[ERROR] Verifique que el archivo hyperparameter_optimizer.py existe y es válido")
            logger.warning("[WARNING] Continuando con hiperparámetros por defecto (sin optimización)")
            best_params = None
        else:
            # Crear subconjunto de datos para optimización (primeros 3 años)
            fecha_inicio_optim = datos_completos.index[0]
            fecha_fin_optim = fecha_inicio_optim + pd.DateOffset(years=3)
            
            # Asegurar que no excedemos los datos disponibles
            if fecha_fin_optim > datos_completos.index[-1]:
                fecha_fin_optim = datos_completos.index[-1]
            
            datos_optimizacion = datos_completos.loc[fecha_inicio_optim:fecha_fin_optim].copy()
            
            logger.info("[OPTIM] Conjunto de datos para optimización multi-objetivo:")
            logger.info(f"        - Fecha inicio: {datos_optimizacion.index[0].date()}")
            logger.info(f"        - Fecha fin: {datos_optimizacion.index[-1].date()}")
            logger.info(f"        - Total registros: {len(datos_optimizacion)}")
            logger.info(f"        - Características (features): {len(asset_config.FEATURES)}")
            logger.info("[OPTIM] Objetivos: Maximizar Sharpe Ratio (60%) + Rendimiento Total (40%)")
            
            # Ejecutar optimización multi-objetivo con Optuna
            logger.info("\n[OPTIM] 🚀 Iniciando proceso de optimización...")
            logger.info("[OPTIM] Búsqueda EXHAUSTIVA con 100 trials configurada")
            logger.info("[OPTIM] Esto puede tomar varios minutos. Por favor, espere...")
            
            try:
                # PASO 2.5: OPTIMIZACIÓN MULTI-OBJETIVO CON OPTUNA (v3.5)
                logger.info("\n" + "=" * 60)
                logger.info("[STEP 2.5] OPTIMIZACIÓN MULTI-OBJETIVO CON OPTUNA (v3.5)")
                logger.info("=" * 60)

                best_params = hyperparameter_optimizer.optimize_hyperparameters(
                    datos=datos_optimizacion,
                    features=asset_config.FEATURES,
                    target=asset_config.TARGET,
                    n_trials=100
                )

                # --- Verificación Crítica Post-Optuna ---
                if best_params is None:
                    logger.critical("[CRITICAL] La optimización con Optuna falló o devolvió None.")
                    logger.critical("[CRITICAL] Revisar logs de Optuna en hyperparameter_optimizer.py para detalles.")
                    logger.warning("[WARNING] Continuando el pipeline con hiperparámetros por defecto.")
                    print("\n--- DEBUG OPTUNA FALLÓ ---")
                    print("best_params es: None")
                    print("--- FIN DEBUG ---\n")
                else:
                    logger.info("[OPTIM] ✅ Parámetros optimizados encontrados por Optuna:")
                    print("\n--- DEBUG OPTUNA RESULTADO ---")
                    for param, value in best_params.items():
                        logger.info(f"[OPTIM]    - {param}: {value}")
                        print(f"DEBUG Optuna: {param}: {value}")
                    print("--- FIN DEBUG ---\n")

            except Exception as e:
                logger.error(f"[ERROR] Ocurrió un error inesperado durante la optimización con Optuna: {e}")
                logger.error("[ERROR] Traceback completo de la optimización:")
                traceback.print_exc()
                logger.warning("[WARNING] La optimización falló. Se continuará con los hiperparámetros por defecto.")
                best_params = None # Aseguramos que sea None si el bloque entero falla
        
        # Información sobre hiperparámetros a usar
        if best_params is not None:
            logger.info("\n[INFO] ℹ️ Se usarán hiperparámetros OPTIMIZADOS por Optuna para el entrenamiento final.")
        else:
            logger.warning("\n[WARNING] ⚠️ Se usarán hiperparámetros POR DEFECTO para el entrenamiento final (optimización omitida o falló).")
        
        # ====================================================================
        # PASO 3: WALK-FORWARD ANALYSIS CON HIPERPARÁMETROS
        # ====================================================================
        logger.info("\n" + "=" * 60)
        if best_params is not None:
            logger.info("[STEP 3] WALK-FORWARD ANALYSIS CON HIPERPARÁMETROS OPTIMIZADOS (MULTI-OBJETIVO)")
        else:
            logger.info("[STEP 3] WALK-FORWARD ANALYSIS CON HIPERPARÁMETROS POR DEFECTO")
        logger.info("=" * 60)
        
        predicciones_consolidadas = backtester.ejecutar_walk_forward_analysis(
            datos_completos, 
            best_params,
            asset_config
        )
        
        if predicciones_consolidadas is None or predicciones_consolidadas.empty:
            logger.error("[FAIL] Walk-Forward Analysis falló.")
            return
        
        logger.info(f"[SUCCESS] Predicciones out-of-sample generadas: {len(predicciones_consolidadas)}")
        
        # ====================================================================
        # PASO 3.5: ANÁLISIS DE IMPORTANCIA DE CARACTERÍSTICAS
        # ====================================================================
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 3.5] ANÁLISIS DE IMPORTANCIA DE CARACTERÍSTICAS")
        logger.info("=" * 60)
        
        # Entrenar un modelo representativo en los primeros 3 años para análisis
        fecha_inicio_analisis = datos_completos.index[0]
        fecha_fin_analisis = fecha_inicio_analisis + pd.DateOffset(years=3)
        
        logger.info("[IMPORTANCE] Entrenando modelo representativo para análisis...")
        logger.info(f"[IMPORTANCE] Período: {fecha_inicio_analisis.date()} a {fecha_fin_analisis.date()}")
        
        modelo_analisis = model_trainer.entrenar_modelo_ventana(
            datos_completos,
            fecha_inicio_analisis.strftime('%Y-%m-%d'),
            fecha_fin_analisis.strftime('%Y-%m-%d'),
            best_params,
            asset_config.FEATURES,
            asset_config.TARGET
        )
        
        if modelo_analisis is not None:
            # Analizar importancia de características
            df_importancia = model_trainer.analizar_importancia_features(modelo_analisis, asset_config.FEATURES)
            
            logger.info("\n[IMPORTANCE] === IMPORTANCIA DE CARACTERÍSTICAS ===")
            logger.info("[IMPORTANCE] Ranking de características (más importante → menos):\n")
            
            for idx, row in df_importancia.iterrows():
                barra = "█" * int(row['Importancia'] * 100)
                logger.info(f"  {idx+1}. {row['Característica']:20s} | {row['Importancia']:.4f} | {barra}")
            
            logger.info("\n[IMPORTANCE] === RESUMEN ===")
            top_3 = df_importancia.head(3)['Característica'].tolist()
            bottom_3 = df_importancia.tail(3)['Característica'].tolist()
            logger.info(f"[IMPORTANCE] Top 3 más importantes: {', '.join(top_3)}")
            logger.info(f"[IMPORTANCE] Bottom 3 menos importantes: {', '.join(bottom_3)}")
            
            # Identificar features con muy baja importancia
            umbral_bajo = 0.05
            features_bajas = df_importancia[df_importancia['Importancia'] < umbral_bajo]
            if not features_bajas.empty:
                logger.info(f"\n[IMPORTANCE] ⚠️ Features con importancia < {umbral_bajo}:")
                for _, row in features_bajas.iterrows():
                    logger.info(f"             - {row['Característica']}: {row['Importancia']:.4f}")
                logger.info("[IMPORTANCE] Estas features podrían eliminarse para simplificar el modelo.")
        else:
            logger.warning("[WARNING] No se pudo entrenar modelo para análisis de importancia")
        
        # ====================================================================
        # PASO 4: OPTIMIZACIÓN DE TRAILING STOP LOSS
        # ====================================================================
        logger.info("\n" + "=" * 60)
        logger.info("[STEP 4] OPTIMIZACIÓN DE TRAILING STOP LOSS")
        logger.info("=" * 60)
        
        # Lista de valores TSL a probar
        tsl_a_probar = [0.05, 0.10, 0.15, 0.20]
        resultados_tsl = []
        
        logger.info(f"[TSL OPTIM] Probando {len(tsl_a_probar)} valores diferentes de TSL...")
        logger.info(f"[TSL OPTIM] Valores a probar: {[f'{tsl:.0%}' for tsl in tsl_a_probar]}")
        
        # Bucle para probar cada valor de TSL
        for idx, tsl in enumerate(tsl_a_probar, 1):
            logger.info("\n" + "=" * 60)
            logger.info(f"[TSL OPTIM] PRUEBA {idx}/{len(tsl_a_probar)}: TSL = {tsl:.0%}")
            logger.info("=" * 60)
            
            # Ejecutar backtesting con el valor de TSL actual
            rendimiento_bz_alpha, rendimiento_buy_hold, metricas_bz = backtester.ejecutar_backtesting(
                datos_completos=datos_completos,
                predicciones=predicciones_consolidadas,
                ticker=asset_config.TICKER,
                tsl_valor=tsl,
                asset_config=asset_config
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
            
            logger.info(f"[TSL OPTIM] TSL {tsl:.0%} completado: Rendimiento = {rendimiento_bz_alpha:.2f}%")
        
        # ====================================================================
        # PASO 5: ANÁLISIS COMPARATIVO Y RECOMENDACIÓN
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("*** ANÁLISIS COMPARATIVO DE TRAILING STOP LOSS ***")
        logger.info("=" * 80)
        
        # Crear DataFrame con resultados
        df_resultados = pd.DataFrame(resultados_tsl)
        
        # Mostrar tabla comparativa
        logger.info("\n📊 TABLA COMPARATIVA DE RESULTADOS:\n")
        logger.info("\n" + df_resultados.to_string(index=False))
        
        # Encontrar el mejor valor según diferentes métricas
        mejor_rendimiento = df_resultados.loc[df_resultados['Rendimiento_Total'].idxmax()]
        mejor_sharpe = df_resultados.loc[df_resultados['Sharpe_Ratio'].idxmax()]
        menor_drawdown = df_resultados.loc[df_resultados['Max_Drawdown'].idxmax()]  # Máximo porque es negativo
        
        logger.info("\n" + "=" * 80)
        logger.info("🏆 ANÁLISIS DE RESULTADOS:")
        logger.info("=" * 80)
        
        logger.info("\n1. MEJOR RENDIMIENTO TOTAL:")
        logger.info(f"   TSL: {mejor_rendimiento['TSL']}")
        logger.info(f"   Rendimiento: {mejor_rendimiento['Rendimiento_Total']:.2f}%")
        logger.info(f"   Sharpe Ratio: {mejor_rendimiento['Sharpe_Ratio']:.3f}")
        logger.info(f"   Max Drawdown: {mejor_rendimiento['Max_Drawdown']:.2f}%")
        
        logger.info("\n2. MEJOR SHARPE RATIO (Mejor relación riesgo/retorno):")
        logger.info(f"   TSL: {mejor_sharpe['TSL']}")
        logger.info(f"   Rendimiento: {mejor_sharpe['Rendimiento_Total']:.2f}%")
        logger.info(f"   Sharpe Ratio: {mejor_sharpe['Sharpe_Ratio']:.3f}")
        logger.info(f"   Max Drawdown: {mejor_sharpe['Max_Drawdown']:.2f}%")
        
        logger.info("\n3. MENOR DRAWDOWN (Menor pérdida máxima):")
        logger.info(f"   TSL: {menor_drawdown['TSL']}")
        logger.info(f"   Rendimiento: {menor_drawdown['Rendimiento_Total']:.2f}%")
        logger.info(f"   Sharpe Ratio: {menor_drawdown['Sharpe_Ratio']:.3f}")
        logger.info(f"   Max Drawdown: {menor_drawdown['Max_Drawdown']:.2f}%")
        
        # ====================================================================
        # RECOMENDACIÓN PROFESIONAL
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("💡 RECOMENDACIÓN PROFESIONAL:")
        logger.info("=" * 80)
        
        # Calcular un score compuesto (ponderado)
        # 40% Rendimiento, 40% Sharpe, 20% Drawdown
        df_resultados['Score_Compuesto'] = (
            0.40 * (df_resultados['Rendimiento_Total'] / df_resultados['Rendimiento_Total'].max()) +
            0.40 * (df_resultados['Sharpe_Ratio'] / df_resultados['Sharpe_Ratio'].max()) +
            0.20 * (df_resultados['Max_Drawdown'] / df_resultados['Max_Drawdown'].max())
        )
        
        mejor_compuesto = df_resultados.loc[df_resultados['Score_Compuesto'].idxmax()]
        
        logger.info("\nBasado en un análisis multifactorial (40% Rendimiento, 40% Sharpe, 20% Drawdown):")
        logger.info(f"\n🎯 VALOR TSL ÓPTIMO RECOMENDADO: {mejor_compuesto['TSL']}")
        logger.info("\n   Justificación:")
        logger.info(f"   • Rendimiento Total: {mejor_compuesto['Rendimiento_Total']:.2f}%")
        logger.info(f"   • Sharpe Ratio: {mejor_compuesto['Sharpe_Ratio']:.3f}")
        logger.info(f"   • Max Drawdown: {mejor_compuesto['Max_Drawdown']:.2f}%")
        logger.info(f"   • Volatilidad Anualizada: {mejor_compuesto['Volatilidad']:.2f}%")
        logger.info(f"   • Score Compuesto: {mejor_compuesto['Score_Compuesto']:.4f}")
        
        # Análisis adicional
        valor_baseline = 0.10
        resultado_baseline = df_resultados[df_resultados['TSL_decimal'] == valor_baseline].iloc[0]
        mejora_vs_baseline = mejor_compuesto['Rendimiento_Total'] - resultado_baseline['Rendimiento_Total']
        
        logger.info("\n📈 COMPARACIÓN vs BASELINE (TSL 10%):")
        logger.info(f"   • Baseline (TSL 10%): {resultado_baseline['Rendimiento_Total']:.2f}%")
        logger.info(f"   • Óptimo (TSL {mejor_compuesto['TSL']}): {mejor_compuesto['Rendimiento_Total']:.2f}%")
        logger.info(f"   • Mejora: {mejora_vs_baseline:+.2f}pp")
        
        if mejora_vs_baseline > 0:
            logger.info("   • [SUCCESS] El TSL óptimo mejora el rendimiento baseline")
        else:
            logger.info("   • [INFO] El baseline ya es competitivo")
        
        # ====================================================================
        # PASO 6: ENTRENAR Y GUARDAR MODELO FINAL PARA PRODUCCIÓN
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[STEP 6] ENTRENAMIENTO DE MODELO FINAL PARA PRODUCCIÓN")
        logger.info("=" * 80)
        
        logger.info("[MODEL] Entrenando modelo final con TODOS los datos disponibles...")
        logger.info(f"[MODEL] Tipo de modelo: {asset_config.MODELO_A_USAR}")
        
        # Entrenar modelo final con todos los datos disponibles
        fecha_inicio_final = datos_completos.index[0]
        fecha_fin_final = datos_completos.index[-1]
        
        logger.info(f"[MODEL] Período de entrenamiento: {fecha_inicio_final.date()} a {fecha_fin_final.date()}")
        logger.info(f"[MODEL] Total de registros: {len(datos_completos)}")
        
        # Importar también entrenar_modelo_xgboost si es necesario
        if asset_config.MODELO_A_USAR == 'XGBoost':
            print(f"\n--- DEBUG ANTES DE ENTRENAR ---")
            print(f"La variable 'best_params' que se pasará a entrenar_modelo_xgboost es:")
            print(best_params)
            print("--- FIN DEBUG ---\n")
            
            modelo_final = model_trainer.entrenar_modelo_xgboost(
                datos=datos_completos,
                fecha_inicio_train=fecha_inicio_final.strftime('%Y-%m-%d'),
                fecha_fin_train=fecha_fin_final.strftime('%Y-%m-%d'),
                params_optimizados=best_params,
                features=asset_config.FEATURES,
                target=asset_config.TARGET
            )
        else:  # RandomForest
            modelo_final = model_trainer.entrenar_modelo_ventana(
                datos_completos,
                fecha_inicio_final.strftime('%Y-%m-%d'),
                fecha_fin_final.strftime('%Y-%m-%d'),
                best_params,
                asset_config.FEATURES,
                asset_config.TARGET
            )
        
        if modelo_final is None:
            logger.error("[ERROR] No se pudo entrenar el modelo final")
        else:
            logger.info("[MODEL] ✅ Modelo final entrenado exitosamente")
            
            # Extraer hiperparámetros realmente utilizados del modelo entrenado
            # CRÍTICO: Guardar los hiperparámetros que REALMENTE se usaron, no solo best_params
            hiperparametros_usados = modelo_final.get_params()
            
            # Seleccionar los parámetros clave según el tipo de modelo
            if asset_config.MODELO_A_USAR == 'XGBoost':
                params_clave = ['n_estimators', 'max_depth', 'learning_rate', 'subsample', 
                               'colsample_bytree', 'min_child_weight', 'gamma', 'reg_alpha', 'reg_lambda']
            else:  # RandomForest
                params_clave = ['n_estimators', 'max_depth', 'min_samples_split', 'min_samples_leaf', 'max_features']
            
            hiperparametros_finales = {param: hiperparametros_usados.get(param) 
                                      for param in params_clave if param in hiperparametros_usados}
            
            logger.info("[METADATA] Hiperparámetros guardados en el modelo:")
            for param, value in hiperparametros_finales.items():
                logger.info(f"[METADATA]    - {param}: {value}")
            
            # Preparar metadata para guardar con el modelo
            from datetime import datetime
            metadata = {
                'fecha_entrenamiento': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'ticker': asset_config.TICKER,
                'asset_name': asset_name,
                'strategy_name': strategy_name,
                'modelo_tipo': asset_config.MODELO_A_USAR,
                'periodo_inicio': fecha_inicio_final.strftime('%Y-%m-%d'),
                'periodo_fin': fecha_fin_final.strftime('%Y-%m-%d'),
                'num_registros': len(datos_completos),
                'hiperparametros': hiperparametros_finales,  # Usar hiperparámetros REALES del modelo
                'best_params_optuna': best_params,  # Guardar también los de Optuna para referencia
                'mejor_rendimiento': float(mejor_rendimiento['Rendimiento_Total']),
                'mejor_sharpe': float(mejor_sharpe['Sharpe_Ratio']),
                'tsl_optimo': mejor_compuesto['TSL'],
                'num_features': len(asset_config.FEATURES)
            }
            
            # Guardar modelo en disco
            ruta_modelo = f'models/bz_alpha_model_{asset_name}.joblib'
            logger.info(f"[MODEL] Guardando modelo en: {ruta_modelo}")
            
            model_trainer.guardar_modelo(
                modelo_final, 
                ruta_modelo, 
                metadata,
                asset_config.FEATURES,
                asset_config.TARGET
            )
            
            # ====================================================================
            # VERIFICACIÓN: CARGAR EL MODELO GUARDADO
            # ====================================================================
            logger.info("\n" + "-" * 80)
            logger.info("[VERIFICATION] Verificando integridad del modelo guardado...")
            logger.info("-" * 80)
            
            modelo_cargado = model_trainer.cargar_modelo(ruta_modelo, asset_config.FEATURES)
            
            if modelo_cargado is not None:
                logger.info("[VERIFICATION] ✅ Modelo cargado y verificado correctamente")
                logger.info("[VERIFICATION] El modelo está listo para ser usado en producción")
                
                # Verificar que el modelo cargado puede hacer predicciones
                try:
                    # Tomar una muestra pequeña para probar
                    muestra_test = datos_completos[asset_config.FEATURES].tail(5)
                    predicciones_test = modelo_cargado.predict(muestra_test)
                    logger.info(f"[VERIFICATION] Test de predicción exitoso: {len(predicciones_test)} predicciones generadas")
                except Exception as e:
                    logger.error(f"[VERIFICATION] Error en test de predicción: {str(e)}")
            else:
                logger.error("[VERIFICATION] ❌ Error al cargar el modelo guardado")
        
        # ====================================================================
        # RESUMEN FINAL
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("*** PIPELINE DE OPTIMIZACIÓN TSL COMPLETADO ***")
        logger.info("=" * 80)
        
        logger.info("\n[SUCCESS] Optimización completada exitosamente:")
        logger.info(f"   * [OK] Activo: {asset_config.TICKER}")
        logger.info(f"   * [OK] Estrategia: {strategy_name}")
        logger.info(f"   * [OK] {len(tsl_a_probar)} valores de TSL probados")
        logger.info(f"   * [OK] Mejor rendimiento encontrado: {mejor_rendimiento['Rendimiento_Total']:.2f}% (TSL {mejor_rendimiento['TSL']})")
        logger.info(f"   * [OK] Mejor Sharpe Ratio: {mejor_sharpe['Sharpe_Ratio']:.3f} (TSL {mejor_sharpe['TSL']})")
        logger.info(f"   * [OK] TSL óptimo recomendado: {mejor_compuesto['TSL']}")
        
        logger.info("\n[FILES] Archivos generados:")
        logger.info("   * Gráficos guardados en: charts/")
        logger.info(f"   * Modelo de producción: {ruta_modelo}")
        logger.info("\n[READY] ✅ Sistema BZ Alpha optimizado y listo para producción")
        
        # ====================================================================
        # NOTIFICACIÓN: FINALIZACIÓN EXITOSA
        # ====================================================================
        enviar_notificacion_exito(
            ticker=asset_config.TICKER,
            rendimiento=mejor_rendimiento['Rendimiento_Total'],
            sharpe=mejor_sharpe['Sharpe_Ratio'],
            tsl_optimo=mejor_compuesto['TSL']
        )
        
    except Exception as e:
        logger.critical(f"\n[CRITICAL] ERROR CRÍTICO EN EL PIPELINE: {str(e)}")
        logger.debug(f"[DEBUG] Tipo de error: {type(e).__name__}")
        logger.debug("[DEBUG] Traceback completo:")
        logger.error(traceback.format_exc())
        
        # ====================================================================
        # NOTIFICACIÓN: ERROR CRÍTICO
        # ====================================================================
        error_mensaje = f"{type(e).__name__}: {str(e)}"
        enviar_notificacion_error(asset_config.TICKER, error_mensaje)
        
        raise


def ejecutar_bot_en_vivo(asset_name: str = 'btc_usd', strategy_name: str = 'btc_swing_v1') -> None:
    """
    Ejecuta el bot en modo trading en vivo (paper trading).
    
    Args:
        asset_name: Nombre del activo a operar
        strategy_name: Nombre de la estrategia a utilizar
    """
    global traceback
    logger.info("=" * 80)
    logger.info("*** BZ ALPHA v1.2 - MODO TRADING EN VIVO (PAPER) ***")
    logger.info("=" * 80)
    
    # Cargar configuración del activo
    asset_config = cargar_configuracion_activo(asset_name)
    
    # Cargar estrategia
    feature_engineering, model_trainer, backtester = cargar_estrategia(strategy_name)
    
    # ========================================================================
    # NOTIFICACIÓN: INICIO DE EJECUCIÓN EN VIVO
    # ========================================================================
    from src.core.notifications import enviar_mensaje_telegram
    enviar_mensaje_telegram(
        f"🤖 *BZ Alpha v1.2 - Bot en Vivo*\n\n"
        f"📊 *Activo:* {asset_config.TICKER}\n"
        f"⚙️ *Estrategia:* {strategy_name}\n"
        f"⚙️ *Modo:* Paper Trading\n"
        f"🕐 *Hora:* {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        f"_Analizando mercado para generar señal de trading..._"
    )
    
    try:
        # ====================================================================
        # PASO 1: CARGAR MODELO PRE-ENTRENADO
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[PASO 1] CARGANDO MODELO PRE-ENTRENADO")
        logger.info("=" * 80)
        
        ruta_modelo = f'models/bz_alpha_model_{asset_name}.joblib'
        modelo = model_trainer.cargar_modelo(ruta_modelo, asset_config.FEATURES)
        
        if modelo is None:
            logger.error("[ERROR] No se pudo cargar el modelo")
            logger.error(f"[ERROR] Ejecute primero el pipeline de backtest con --asset {asset_name}")
            enviar_mensaje_telegram(
                f"🚨 *BZ Alpha - Error*\n\n"
                f"❌ No se pudo cargar el modelo para {asset_name}.\n"
                f"Ejecute primero el backtest para entrenar el modelo."
            )
            return
        
        logger.info("[SUCCESS] ✅ Modelo cargado correctamente")
        
        # ====================================================================
        # PASO 2: CONECTAR CON ALPACA (PAPER TRADING)
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[PASO 2] CONECTANDO CON ALPACA (PAPER TRADING)")
        logger.info("=" * 80)
        
        alpaca = AlpacaConnection(paper=True)
        
        if not alpaca.esta_conectado():
            logger.error("[ERROR] No se pudo conectar con Alpaca")
            logger.error("[ERROR] Verifique las credenciales APCA_API_KEY_ID y APCA_API_SECRET_KEY")
            enviar_mensaje_telegram(
                f"🚨 *BZ Alpha - Error de Conexión*\n\n"
                f"❌ No se pudo conectar con Alpaca.\n"
                f"Verifique sus credenciales."
            )
            return
        
        logger.info("[SUCCESS] ✅ Conectado con Alpaca")
        
        # ====================================================================
        # PASO 3: OBTENER INFORMACIÓN DE LA CUENTA Y VERIFICAR POSICIONES
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[PASO 3] INFORMACIÓN DE LA CUENTA Y ESTADO DE POSICIONES")
        logger.info("=" * 80)
        
        info_cuenta = alpaca.obtener_informacion_cuenta()
        if info_cuenta:
            logger.info(f"[CUENTA] Efectivo disponible: ${info_cuenta['cash']:,.2f}")
            logger.info(f"[CUENTA] Poder de compra: ${info_cuenta['buying_power']:,.2f}")
            logger.info(f"[CUENTA] Valor del portfolio: ${info_cuenta['portfolio_value']:,.2f}")
        else:
            logger.error("[ERROR] No se pudo obtener información de la cuenta")
            enviar_mensaje_telegram(
                f"🚨 *BZ Alpha - Error*\n\n"
                f"❌ No se pudo obtener información de la cuenta."
            )
            return
        
        # Verificar si tenemos una posición abierta en el ticker actual
        posiciones = alpaca.obtener_posiciones()
        ticker_sin_guion = asset_config.TICKER.replace('-', '')  # BTCUSD para Alpaca
        tenemos_posicion = False
        posicion_actual = None
        
        if posiciones:
            for pos in posiciones:
                if pos['symbol'] == ticker_sin_guion:
                    tenemos_posicion = True
                    posicion_actual = pos
                    logger.info(f"[POSICIÓN] ✅ Posición ABIERTA detectada en {asset_config.TICKER}")
                    logger.info(f"[POSICIÓN]    - Cantidad: {pos['qty']:.6f}")
                    logger.info(f"[POSICIÓN]    - Precio de entrada: ${pos['avg_entry_price']:,.2f}")
                    logger.info(f"[POSICIÓN]    - Valor actual: ${pos['market_value']:,.2f}")
                    logger.info(f"[POSICIÓN]    - P&L no realizado: ${pos['unrealized_pl']:,.2f} ({pos['unrealized_plpc']:.2%})")
                    break
        
        if not tenemos_posicion:
            logger.info(f"[POSICIÓN] 🔵 SIN POSICIÓN en {asset_config.TICKER}")
            logger.info(f"[POSICIÓN] Estamos completamente en efectivo")
        
        # ====================================================================
        # PASO 4: OBTENER PRECIO ACTUAL DEL MERCADO
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[PASO 4] OBTENIENDO DATOS DEL MERCADO")
        logger.info("=" * 80)
        
        precio_actual = alpaca.obtener_ultimo_precio(asset_config.TICKER)
        
        if precio_actual is None:
            logger.error(f"[ERROR] No se pudo obtener el precio de {asset_config.TICKER}")
            enviar_mensaje_telegram(
                f"🚨 *BZ Alpha - Error*\n\n"
                f"❌ No se pudo obtener el precio de {asset_config.TICKER}."
            )
            return
        
        logger.info(f"[MERCADO] Precio actual de {asset_config.TICKER}: ${precio_actual:,.2f}")
        
        # ====================================================================
        # PASO 5: OBTENER DATOS HISTÓRICOS RECIENTES
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[PASO 5] DESCARGANDO DATOS HISTÓRICOS RECIENTES")
        logger.info("=" * 80)
        
        # Para generar características, necesitamos datos históricos
        # Descargaremos los últimos 365 días para tener suficiente historia
        from datetime import datetime, timedelta
        fecha_fin = datetime.now().strftime('%Y-%m-%d')
        fecha_inicio = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
        
        logger.info(f"[DATA] Descargando {asset_config.TICKER} desde {fecha_inicio} hasta {fecha_fin}")
        
        datos_recientes = descargar_datos(asset_config.TICKER, fecha_inicio, fecha_fin)
        
        if datos_recientes is None or datos_recientes.empty:
            logger.error("[ERROR] No se pudieron obtener datos históricos")
            return
        
        logger.info(f"[DATA] ✅ {len(datos_recientes)} días de datos obtenidos")
        
        # ====================================================================
        # PASO 6: GENERAR CARACTERÍSTICAS TÉCNICAS
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[PASO 6] GENERANDO CARACTERÍSTICAS TÉCNICAS")
        logger.info("=" * 80)
        
        datos_con_features = feature_engineering.crear_caracteristicas(datos_recientes, target_column=asset_config.TARGET)
        
        if datos_con_features is None or datos_con_features.empty:
            logger.error("[ERROR] No se pudieron generar características")
            return
        
        # Obtener las características del último día disponible
        ultimas_features = datos_con_features[asset_config.FEATURES].iloc[-1:].copy()
        
        # Obtener SMA_20 para lógica de salida asimétrica v3.5
        sma_20_actual = datos_con_features['SMA_20'].iloc[-1] if 'SMA_20' in datos_con_features.columns else precio_actual
        
        logger.info("[FEATURES] ✅ Características generadas para el último día")
        logger.info(f"[FEATURES] Fecha de las features: {datos_con_features.index[-1].date()}")
        logger.info(f"[FEATURES] SMA_20 actual: ${sma_20_actual:.2f} (para lógica de salida asimétrica v3.5)")
        
        # Mostrar valores de las características
        logger.info("[FEATURES] Valores de las características:")
        for feature in asset_config.FEATURES:
            valor = ultimas_features[feature].values[0]
            logger.info(f"           - {feature}: {valor:.4f}")
        
        # ====================================================================
        # PASO 7: HACER PREDICCIÓN CON EL MODELO
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[PASO 7] GENERANDO PREDICCIÓN")
        logger.info("=" * 80)
        
        prediccion = modelo.predict(ultimas_features)[0]
        
        # Obtener probabilidades si el modelo lo soporta
        try:
            probabilidades = modelo.predict_proba(ultimas_features)[0]
            prob_vender = probabilidades[0]
            prob_comprar = probabilidades[1]
            logger.info(f"[PREDICCIÓN] Probabilidad de VENDER/MANTENER: {prob_vender:.2%}")
            logger.info(f"[PREDICCIÓN] Probabilidad de COMPRAR: {prob_comprar:.2%}")
        except:
            prob_comprar = None
        
        # ====================================================================
        # PASO 8: DECISIÓN FINAL Y EJECUCIÓN AUTOMÁTICA
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("[PASO 8] DECISIÓN FINAL Y EJECUCIÓN AUTOMÁTICA")
        logger.info("=" * 80)
        
        # Interpretar predicción del modelo
        if prediccion == 1:
            decision_final = "COMPRAR"
            logger.info(f"🟢 SEÑAL DEL MODELO: {decision_final}")
            logger.info(f"   El modelo predice movimiento ALCISTA para mañana")
        else:
            decision_final = "MANTENER EFECTIVO"
            logger.info(f"🔴 SEÑAL DEL MODELO: {decision_final}")
            logger.info(f"   El modelo NO predice movimiento alcista")
        
        logger.info(f"[ESTADO] Estado de la posición: {'ABIERTA' if tenemos_posicion else 'CERRADA'}")
        logger.info(f"[PRECIO] Precio actual: ${precio_actual:,.2f}")
        
        # ====================================================================
        # LÓGICA DE EJECUCIÓN: ÁRBOL DE DECISIONES
        # ====================================================================
        logger.info("\n" + "-" * 80)
        logger.info("[EJECUCIÓN] PROCESANDO ÁRBOL DE DECISIONES...")
        logger.info("-" * 80)
        
        orden_ejecutada = False
        accion_realizada = ""
        mensaje_notificacion = ""
        
        # CASO 1: SEÑAL DE COMPRAR + SIN POSICIÓN → EJECUTAR COMPRA
        if decision_final == "COMPRAR" and not tenemos_posicion:
            logger.info("[DECISIÓN] 🟢 EJECUTAR COMPRA (Señal COMPRAR + Sin posición)")
            logger.info("[DECISIÓN] Procediendo a abrir posición larga...")
            
            # ====================================================================
            # GUARDIÁN DE RIESGO v3.0: TAMAÑO DE POSICIÓN DINÁMICO BASADO EN ATR
            # ====================================================================
            logger.info("\n[RIESGO] 🛡️ Activando Guardián de Riesgo v3.0...")
            
            # Obtener el ATR más reciente
            atr_actual = datos_con_features['ATR_14'].iloc[-1]
            logger.info(f"[RIESGO] ATR actual (14 períodos): {atr_actual:.2f}")
            
            # Calcular cuantiles del ATR usando el último año de datos
            atr_cuantil_25 = datos_con_features['ATR_14'].quantile(0.25)
            atr_cuantil_75 = datos_con_features['ATR_14'].quantile(0.75)
            
            logger.info(f"[RIESGO] ATR Cuantil 25% (baja volatilidad): {atr_cuantil_25:.2f}")
            logger.info(f"[RIESGO] ATR Cuantil 75% (alta volatilidad): {atr_cuantil_75:.2f}")
            
            # Determinar el factor de riesgo basado en la volatilidad del mercado
            if atr_actual > atr_cuantil_75:
                # Alta volatilidad: Reducir exposición (5%)
                risk_factor = 0.05
                nivel_volatilidad = "ALTA"
                emoji_volatilidad = "🔴"
                logger.warning(f"[RIESGO] {emoji_volatilidad} Volatilidad {nivel_volatilidad} detectada (ATR > Cuantil 75)")
                logger.warning(f"[RIESGO] Reduciendo exposición al 5% para protección")
            elif atr_actual < atr_cuantil_25:
                # Baja volatilidad: Aumentar exposición (12%)
                risk_factor = 0.12
                nivel_volatilidad = "BAJA"
                emoji_volatilidad = "🟢"
                logger.info(f"[RIESGO] {emoji_volatilidad} Volatilidad {nivel_volatilidad} detectada (ATR < Cuantil 25)")
                logger.info(f"[RIESGO] Aumentando exposición al 12% para aprovechar estabilidad")
            else:
                # Volatilidad normal: Exposición estándar (10%)
                risk_factor = 0.10
                nivel_volatilidad = "NORMAL"
                emoji_volatilidad = "🟡"
                logger.info(f"[RIESGO] {emoji_volatilidad} Volatilidad {nivel_volatilidad} detectada")
                logger.info(f"[RIESGO] Usando exposición estándar del 10%")
            
            logger.info(f"[RIESGO] ✅ Factor de riesgo aplicado: {risk_factor:.0%}")
            
            # REGLA DE RIESGO DINÁMICO: Ajustar inversión según volatilidad
            monto_a_invertir = info_cuenta['cash'] * risk_factor
            cantidad_a_comprar = monto_a_invertir / precio_actual
            
            logger.info(f"\n[ORDEN] Efectivo disponible: ${info_cuenta['cash']:,.2f}")
            logger.info(f"[ORDEN] {emoji_volatilidad} Volatilidad del mercado: {nivel_volatilidad}")
            logger.info(f"[ORDEN] Monto a invertir ({risk_factor:.0%} del efectivo): ${monto_a_invertir:,.2f}")
            logger.info(f"[ORDEN] Cantidad a comprar: {cantidad_a_comprar:.6f} {asset_config.TICKER}")
            logger.info(f"[ORDEN] Precio estimado: ${precio_actual:,.2f}")
            
            # Enviar orden de compra
            resultado_orden = alpaca.enviar_orden_mercado(asset_config.TICKER, cantidad_a_comprar, 'buy')
            
            if resultado_orden:
                orden_ejecutada = True
                accion_realizada = "COMPRA EJECUTADA"
                logger.info("[ORDEN] ✅ ORDEN DE COMPRA EJECUTADA EXITOSAMENTE")
                logger.info(f"[ORDEN] ID de orden: {resultado_orden['order_id']}")
                logger.info(f"[ORDEN] Estado: {resultado_orden['status']}")
                logger.info(f"[ORDEN] Cantidad: {resultado_orden['qty']}")
                
                mensaje_notificacion = (
                    f"🟢 *ORDEN DE COMPRA EJECUTADA*\n\n"
                    f"📊 *Activo:* {asset_config.TICKER}\n"
                    f"💰 *Precio:* ${precio_actual:,.2f}\n"
                    f"📈 *Cantidad:* {cantidad_a_comprar:.6f}\n"
                    f"💵 *Valor:* ${monto_a_invertir:,.2f}\n"
                    f"🆔 *Orden ID:* {resultado_orden['order_id'][:8]}...\n\n"
                    f"🛡️ *Guardián de Riesgo v3.0*\n"
                    f"{emoji_volatilidad} *Volatilidad:* {nivel_volatilidad}\n"
                    f"📊 *ATR-14:* {atr_actual:.2f}\n"
                    f"⚖️ *Factor de Riesgo:* {risk_factor:.0%}\n\n"
                    f"✅ Posición LARGA abierta exitosamente.\n"
                    f"🕐 {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}"
                )
            else:
                logger.error("[ORDEN] ❌ ERROR al ejecutar orden de compra")
                accion_realizada = "ERROR EN COMPRA"
                mensaje_notificacion = (
                    f"🚨 *ERROR EN ORDEN DE COMPRA*\n\n"
                    f"❌ No se pudo ejecutar la orden de compra.\n"
                    f"📊 *Activo:* {asset_config.TICKER}\n\n"
                    f"Revisa los logs para más detalles."
                )
        
        # CASO 2: SEÑAL DE COMPRAR + CON POSICIÓN → MANTENER POSICIÓN
        elif decision_final == "COMPRAR" and tenemos_posicion:
            logger.info("[DECISIÓN] 🔵 MANTENER POSICIÓN (Señal COMPRAR + Ya tenemos posición)")
            logger.info("[DECISIÓN] Ya estamos posicionados en el mercado")
            logger.info(f"[POSICIÓN] Cantidad actual: {posicion_actual['qty']:.6f}")
            logger.info(f"[POSICIÓN] P&L no realizado: ${posicion_actual['unrealized_pl']:,.2f}")
            
            accion_realizada = "HOLD - MANTENEMOS POSICIÓN"
            mensaje_notificacion = (
                f"🔵 *HOLD: MANTENEMOS POSICIÓN ABIERTA*\n\n"
                f"📊 *Activo:* {asset_config.TICKER}\n"
                f"💰 *Precio actual:* ${precio_actual:,.2f}\n"
                f"📊 *Cantidad:* {posicion_actual['qty']:.6f}\n"
                f"💵 *Valor posición:* ${posicion_actual['market_value']:,.2f}\n"
                f"📈 *P&L:* ${posicion_actual['unrealized_pl']:,.2f} ({posicion_actual['unrealized_plpc']:.2%})\n\n"
                f"✅ La señal es COMPRAR y ya estamos en el mercado.\n"
                f"🔒 Mantenemos la posición abierta.\n"
                f"🕐 {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
        
        # CASO 3: SEÑAL DE MANTENER EFECTIVO + CON POSICIÓN → EVALUAR CIERRE CON LÓGICA ASIMÉTRICA v3.5
        elif decision_final == "MANTENER EFECTIVO" and tenemos_posicion:
            logger.info("[DECISIÓN] ⚠️ EVALUANDO CIERRE DE POSICIÓN (Señal MANTENER EFECTIVO + Tenemos posición)")
            logger.info("[DECISIÓN] 🔍 Aplicando lógica de salida ASIMÉTRICA v3.5...")
            logger.info(f"[POSICIÓN] Cantidad actual: {posicion_actual['qty']:.6f}")
            logger.info(f"[POSICIÓN] Precio de entrada: ${posicion_actual['avg_entry_price']:,.2f}")
            logger.info(f"[POSICIÓN] Precio actual: ${precio_actual:,.2f}")
            logger.info(f"[POSICIÓN] SMA_20 actual: ${sma_20_actual:.2f}")
            logger.info(f"[POSICIÓN] P&L estimado: ${posicion_actual['unrealized_pl']:,.2f}")
            
            # ====================================================================
            # LÓGICA DE SALIDA ASIMÉTRICA v3.5
            # Solo cerrar si: Señal 0 Y Precio < SMA_20
            # Objetivo: Ser más "paciente" con operaciones ganadoras
            # ====================================================================
            if precio_actual < sma_20_actual:
                logger.info("[SALIDA ASIMÉTRICA] ✅ Condición confirmada: Precio < SMA_20")
                logger.info("[SALIDA ASIMÉTRICA] 🔴 Procediendo a cerrar posición...")
                
                # Cerrar posición
                resultado_cierre = alpaca.cerrar_posicion(asset_config.TICKER)
                
                if resultado_cierre:
                    orden_ejecutada = True
                    accion_realizada = "VENTA EJECUTADA (Salida Asimétrica v3.5: Señal 0 + Cruce SMA20)"
                    logger.info("[ORDEN] ✅ POSICIÓN CERRADA EXITOSAMENTE")
                    
                    mensaje_notificacion = (
                        f"🔴 *ORDEN DE VENTA EJECUTADA*\n"
                        f"*(Lógica Asimétrica v3.5)*\n\n"
                        f"📊 *Activo:* {asset_config.TICKER}\n"
                        f"💰 *Precio:* ${precio_actual:,.2f}\n"
                        f"📊 *SMA_20:* ${sma_20_actual:.2f}\n"
                        f"📉 *Cantidad cerrada:* {posicion_actual['qty']:.6f}\n"
                        f"💵 *Precio entrada:* ${posicion_actual['avg_entry_price']:,.2f}\n"
                        f"📈 *P&L realizado:* ${posicion_actual['unrealized_pl']:,.2f} ({posicion_actual['unrealized_plpc']:.2%})\n\n"
                        f"✅ *Condición:* Señal 0 + Precio < SMA_20\n"
                        f"💵 Posición cerrada, volvemos a efectivo.\n"
                        f"🕐 {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}"
                    )
                else:
                    logger.error("[ORDEN] ❌ ERROR al cerrar posición")
                    accion_realizada = "ERROR EN CIERRE"
                    mensaje_notificacion = (
                        f"🚨 *ERROR AL CERRAR POSICIÓN*\n\n"
                        f"❌ No se pudo cerrar la posición.\n"
                        f"📊 *Activo:* {asset_config.TICKER}\n\n"
                        f"Revisa los logs para más detalles."
                    )
            else:
                # Precio >= SMA_20: Mantenemos la posición aunque la señal sea 0
                logger.info("[SALIDA ASIMÉTRICA] ⚠️ Condición NO cumplida: Precio >= SMA_20")
                logger.info("[SALIDA ASIMÉTRICA] 💎 MANTENIENDO posición abierta (dejando correr ganancias)")
                logger.info(f"[SALIDA ASIMÉTRICA] Precio actual (${precio_actual:,.2f}) >= SMA_20 (${sma_20_actual:.2f})")
                
                accion_realizada = "HOLD - SALIDA ASIMÉTRICA (Señal 0 pero Precio > SMA_20)"
                mensaje_notificacion = (
                    f"💎 *HOLD: DEJANDO CORRER GANANCIAS*\n"
                    f"*(Lógica Asimétrica v3.5)*\n\n"
                    f"📊 *Activo:* {asset_config.TICKER}\n"
                    f"💰 *Precio:* ${precio_actual:,.2f}\n"
                    f"📊 *SMA_20:* ${sma_20_actual:.2f}\n"
                    f"📊 *Cantidad:* {posicion_actual['qty']:.6f}\n"
                    f"💵 *Valor posición:* ${posicion_actual['market_value']:,.2f}\n"
                    f"📈 *P&L:* ${posicion_actual['unrealized_pl']:,.2f} ({posicion_actual['unrealized_plpc']:.2%})\n\n"
                    f"⚠️ *Señal:* Modelo dice 0 (vender)\n"
                    f"✅ *Precio > SMA_20:* Mantenemos posición\n"
                    f"💎 Siendo pacientes con operaciones ganadoras\n"
                    f"🕐 {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}"
                )
        
        # CASO 4: SEÑAL DE MANTENER EFECTIVO + SIN POSICIÓN → MANTENER FUERA
        elif decision_final == "MANTENER EFECTIVO" and not tenemos_posicion:
            logger.info("[DECISIÓN] 🔵 MANTENER EFECTIVO (Señal MANTENER EFECTIVO + Sin posición)")
            logger.info("[DECISIÓN] Nos mantenemos fuera del mercado")
            logger.info(f"[CUENTA] Efectivo disponible: ${info_cuenta['cash']:,.2f}")
            
            accion_realizada = "FLAT - FUERA DEL MERCADO"
            mensaje_notificacion = (
                f"🔵 *FLAT: NOS MANTENEMOS FUERA DEL MERCADO*\n\n"
                f"📊 *Activo:* {asset_config.TICKER}\n"
                f"💰 *Precio actual:* ${precio_actual:,.2f}\n"
                f"💵 *Efectivo:* ${info_cuenta['cash']:,.2f}\n\n"
                f"⚪ La señal es NO COMPRAR y no tenemos posición.\n"
                f"💤 Esperamos mejores condiciones de mercado.\n"
                f"🕐 {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
        
        # ====================================================================
        # NOTIFICACIÓN: RESULTADO DE LA EJECUCIÓN
        # ====================================================================
        logger.info("\n" + "-" * 80)
        logger.info(f"[RESULTADO] Acción realizada: {accion_realizada}")
        if orden_ejecutada:
            logger.info(f"[RESULTADO] ✅ Orden ejecutada en el mercado")
        else:
            logger.info(f"[RESULTADO] ℹ️ No se ejecutó orden (mantener estado actual)")
        logger.info("-" * 80)
        
        # Enviar notificación por Telegram
        if mensaje_prob := (f"\n📊 *Confianza:* {prob_comprar:.1%}" if prob_comprar else ""):
            mensaje_notificacion = mensaje_notificacion.replace('\n\n', f'{mensaje_prob}\n\n', 1)
        
        enviar_mensaje_telegram(mensaje_notificacion)
        
        # ====================================================================
        # RESUMEN FINAL
        # ====================================================================
        logger.info("\n" + "=" * 80)
        logger.info("*** EJECUCIÓN DEL BOT COMPLETADA ***")
        logger.info("=" * 80)
        
        logger.info(f"[SUCCESS] ✅ Bot ejecutado exitosamente")
        logger.info(f"[SUCCESS] Activo: {asset_config.TICKER}")
        logger.info(f"[SUCCESS] Estrategia: {strategy_name}")
        logger.info(f"[SUCCESS] Señal del modelo: {decision_final}")
        logger.info(f"[SUCCESS] Acción realizada: {accion_realizada}")
        logger.info(f"[SUCCESS] Precio de referencia: ${precio_actual:,.2f}")
        
        # Determinar estado final de la posición
        if decision_final == "COMPRAR" and (tenemos_posicion or accion_realizada == "COMPRA EJECUTADA"):
            estado_final = "POSICIÓN ABIERTA"
        elif decision_final == "MANTENER EFECTIVO" and not tenemos_posicion and accion_realizada != "COMPRA EJECUTADA":
            estado_final = "SIN POSICIÓN"
        else:
            estado_final = "SIN POSICIÓN" if not tenemos_posicion else "POSICIÓN ABIERTA"
        
        logger.info(f"[SUCCESS] Estado final: {estado_final}")
        
        if orden_ejecutada:
            logger.info(f"[INFO] 🎯 El bot ejecutó una orden automáticamente en el mercado")
        else:
            logger.info(f"[INFO] 💤 El bot mantuvo el estado actual sin ejecutar órdenes")
        
        logger.info(f"[INFO] 🤖 Sistema operando en modo AUTOMÁTICO (Paper Trading)")
        logger.info(f"[INFO] 📅 Próxima ejecución según schedule configurado")
        
    except Exception as e:
        logger.critical(f"\n[CRITICAL] ERROR CRÍTICO EN BOT EN VIVO: {str(e)}")
        logger.error(traceback.format_exc())
        
        # Notificar error
        enviar_mensaje_telegram(
            f"🚨 *BZ Alpha - Error Crítico*\n\n"
            f"❌ Error en el bot en vivo\n"
            f"🔍 Error: {str(e)[:100]}\n\n"
            f"Revisa los logs para más detalles."
        )
        
        raise


def main() -> None:
    """
    Punto de entrada principal del sistema BZ Alpha.
    Parsea argumentos de línea de comando y ejecuta el pipeline correspondiente.
    """
    parser = argparse.ArgumentParser(
        description='BZ Alpha - Sistema de Trading Algorítmico Multi-Activo',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  # Ejecutar backtest para BTC con estrategia por defecto
  python main.py --asset btc_usd --mode backtest
  
  # Ejecutar bot en vivo para BTC
  python main.py --asset btc_usd --mode live
  
  # Ejecutar con activo y estrategia personalizada
  python main.py --asset eth_usd --strategy eth_swing_v1 --mode backtest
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
        '--mode',
        type=str,
        choices=['backtest', 'live'],
        default='backtest',
        help='Modo de ejecución: backtest (entrenar y optimizar) o live (trading en vivo)'
    )
    
    args = parser.parse_args()
    
    logger.info("=" * 80)
    logger.info("BZ ALPHA - SISTEMA DE TRADING ALGORÍTMICO")
    logger.info("=" * 80)
    logger.info(f"[ARGS] Activo: {args.asset}")
    logger.info(f"[ARGS] Estrategia: {args.strategy}")
    logger.info(f"[ARGS] Modo: {args.mode}")
    logger.info("=" * 80)
    
    # Ejecutar el modo correspondiente
    if args.mode == 'backtest':
        ejecutar_pipeline_backtest(asset_name=args.asset, strategy_name=args.strategy)
    else:  # live
        ejecutar_bot_en_vivo(asset_name=args.asset, strategy_name=args.strategy)


if __name__ == "__main__":
    # Ejecutar pipeline principal
    main()
