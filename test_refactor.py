"""
Test de Refactorización BZ Alpha v2.0
Script de prueba para validar la arquitectura multi-activo.

Este script simula una ejecución completa del backtest usando la nueva estructura
para identificar y depurar cualquier error que surja.
"""

import sys
import traceback
from datetime import datetime

# Configurar path
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 80)
print("🧪 TEST DE REFACTORIZACIÓN BZ ALPHA v2.0")
print("=" * 80)
print(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"Python: {sys.version}")
print("=" * 80)
print()

try:
    # ========================================================================
    # PASO 1: CONFIGURAR LOGGING
    # ========================================================================
    print("📝 [PASO 1] Configurando sistema de logging...")
    from src.core.logger_config import setup_logging
    logger = setup_logging()
    print("   ✅ Logger configurado exitosamente")
    print()
    
    # ========================================================================
    # PASO 2: IMPORTAR MÓDULOS CORE
    # ========================================================================
    print("📦 [PASO 2] Importando módulos core...")
    from src.core.data_manager import descargar_datos
    from src.core.notifications import enviar_notificacion_inicio
    print("   ✅ Módulos core importados exitosamente")
    print()
    
    # ========================================================================
    # PASO 3: CARGAR CONFIGURACIÓN DEL ACTIVO (BTC_USD)
    # ========================================================================
    print("⚙️  [PASO 3] Cargando configuración del activo btc_usd...")
    import importlib
    
    asset_name = 'btc_usd'
    asset_config = importlib.import_module(f'config.assets.{asset_name}')
    
    print(f"   ✅ Configuración cargada para: {asset_config.TICKER}")
    print(f"   📊 Características: {len(asset_config.FEATURES)} features")
    print(f"   🎯 Target: {asset_config.TARGET}")
    print(f"   🤖 Modelo: {asset_config.MODELO_A_USAR}")
    print()
    
    # ========================================================================
    # PASO 4: CARGAR ESTRATEGIA (BTC_SWING_V1)
    # ========================================================================
    print("🎯 [PASO 4] Cargando estrategia btc_swing_v1...")
    strategy_name = 'btc_swing_v1'
    
    feature_engineering = importlib.import_module(f'src.strategies.{strategy_name}.feature_engineering')
    model_trainer = importlib.import_module(f'src.strategies.{strategy_name}.model_trainer')
    backtester = importlib.import_module(f'src.strategies.{strategy_name}.backtester')
    
    print(f"   ✅ Módulos de estrategia importados exitosamente")
    print(f"   📈 feature_engineering: {feature_engineering.__name__}")
    print(f"   🤖 model_trainer: {model_trainer.__name__}")
    print(f"   📊 backtester: {backtester.__name__}")
    print()
    
    # ========================================================================
    # PASO 5: EJECUTAR MINI PIPELINE DE PRUEBA
    # ========================================================================
    print("🚀 [PASO 5] Ejecutando mini pipeline de prueba...")
    print("-" * 80)
    
    # 5.1: Cargar datos (intenta usar CSV local primero, luego descarga)
    print("\n[5.1] Cargando datos de prueba...")
    import pandas as pd
    
    # Intentar cargar desde CSV local primero
    csv_file = 'BTC-USD_data.csv'
    if os.path.exists(csv_file):
        print(f"   📁 Usando datos locales de {csv_file}")
        datos_raw = pd.read_csv(csv_file, index_col=0, parse_dates=True)
        # Tomar los últimos 400 días (necesitamos al menos 200 para SMA_200 + margen)
        from datetime import datetime, timedelta
        fecha_limite = datetime.now() - timedelta(days=400)
        datos_raw = datos_raw[datos_raw.index >= fecha_limite]
        print(f"   ✅ Datos cargados desde CSV: {len(datos_raw)} registros")
        print(f"   📅 Período: {datos_raw.index[0].date()} a {datos_raw.index[-1].date()}")
    else:
        print(f"   📥 CSV local no encontrado, descargando desde Yahoo Finance...")
        from datetime import datetime, timedelta
        fecha_fin = datetime.now().strftime('%Y-%m-%d')
        fecha_inicio = (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')
        
        datos_raw = descargar_datos(asset_config.TICKER, fecha_inicio, fecha_fin)
        if datos_raw is None or datos_raw.empty:
            raise Exception("No se pudieron descargar los datos. Intenta ejecutar más tarde o coloca un archivo BTC-USD_data.csv en la raíz del proyecto.")
        
        print(f"   ✅ Datos descargados: {len(datos_raw)} registros")
    
    # 5.2: Crear características
    print("\n[5.2] Creando características técnicas...")
    datos_completos = feature_engineering.crear_caracteristicas(
        datos_raw, 
        target_column=asset_config.TARGET
    )
    
    if datos_completos is None or datos_completos.empty:
        raise Exception("No se pudieron crear las características")
    
    print(f"   ✅ Características creadas: {len(datos_completos)} registros")
    print(f"   📊 Columnas disponibles: {list(datos_completos.columns)}")
    
    # Verificar que tenemos todas las features requeridas
    features_faltantes = [f for f in asset_config.FEATURES if f not in datos_completos.columns]
    if features_faltantes:
        raise Exception(f"Features faltantes: {features_faltantes}")
    
    print(f"   ✅ Todas las features requeridas están presentes")
    
    # Verificar que tenemos el target
    if asset_config.TARGET not in datos_completos.columns:
        raise Exception(f"Target '{asset_config.TARGET}' no encontrado")
    
    print(f"   ✅ Target '{asset_config.TARGET}' está presente")
    
    # 5.3: Entrenar un modelo de prueba simple
    print("\n[5.3] Entrenando modelo de prueba (mini ventana)...")
    
    # Usar una ventana de al menos 60 registros para cumplir con el mínimo de 50
    num_registros_train = min(80, len(datos_completos) - 20)  # Dejar al menos 20 para test
    fecha_inicio_train = datos_completos.index[0].strftime('%Y-%m-%d')
    fecha_fin_train = datos_completos.index[num_registros_train].strftime('%Y-%m-%d')
    
    print(f"   🔧 Período de entrenamiento: {fecha_inicio_train} a {fecha_fin_train}")
    print(f"   📊 Registros de entrenamiento: ~{num_registros_train} días")
    
    modelo_test = model_trainer.entrenar_modelo_ventana(
        datos_completos,
        fecha_inicio_train,
        fecha_fin_train,
        params_optimizados=None,  # Usar parámetros por defecto
        features=asset_config.FEATURES,
        target=asset_config.TARGET
    )
    
    if modelo_test is None:
        raise Exception("No se pudo entrenar el modelo de prueba")
    
    print(f"   ✅ Modelo de prueba entrenado exitosamente")
    
    # 5.4: Hacer predicciones de prueba
    print("\n[5.4] Generando predicciones de prueba...")
    
    fecha_inicio_test = datos_completos.index[num_registros_train + 1].strftime('%Y-%m-%d')
    fecha_fin_test = datos_completos.index[-1].strftime('%Y-%m-%d')
    
    print(f"   🔧 Período de prueba: {fecha_inicio_test} a {fecha_fin_test}")
    print(f"   📊 Registros de prueba: ~{len(datos_completos) - num_registros_train - 1} días")
    
    predicciones_test = model_trainer.predecir_ventana(
        modelo_test,
        datos_completos,
        fecha_inicio_test,
        fecha_fin_test,
        features=asset_config.FEATURES
    )
    
    if predicciones_test is None or predicciones_test.empty:
        raise Exception("No se pudieron generar predicciones")
    
    print(f"   ✅ Predicciones generadas: {len(predicciones_test)} registros")
    print(f"   📊 Distribución de señales:")
    print(f"      - Señal COMPRAR (1): {(predicciones_test == 1).sum()}")
    print(f"      - Señal NO COMPRAR (0): {(predicciones_test == 0).sum()}")
    
    # 5.5: Ejecutar backtesting simple
    print("\n[5.5] Ejecutando backtesting de prueba...")
    
    rendimiento_bz, rendimiento_bh, metricas_bz = backtester.ejecutar_backtesting(
        datos_completos=datos_completos,
        predicciones=predicciones_test,
        ticker=asset_config.TICKER,
        tsl_valor=0.10,  # TSL de prueba: 10%
        asset_config=asset_config
    )
    
    print(f"   ✅ Backtesting completado")
    print(f"   📈 Rendimiento BZ Alpha: {rendimiento_bz:.2f}%")
    print(f"   📊 Rendimiento Buy & Hold: {rendimiento_bh:.2f}%")
    print(f"   🎯 Sharpe Ratio: {metricas_bz.get('sharpe_ratio', 0):.3f}")
    
    # ========================================================================
    # PASO 6: RESUMEN FINAL
    # ========================================================================
    print("\n" + "=" * 80)
    print("✅ TEST COMPLETADO EXITOSAMENTE")
    print("=" * 80)
    print()
    print("📊 RESUMEN DEL TEST:")
    print(f"   ✅ Configuración cargada: {asset_name}")
    print(f"   ✅ Estrategia cargada: {strategy_name}")
    print(f"   ✅ Datos descargados: {len(datos_raw)} registros")
    print(f"   ✅ Features creadas: {len(asset_config.FEATURES)} características")
    print(f"   ✅ Modelo entrenado correctamente")
    print(f"   ✅ Predicciones generadas: {len(predicciones_test)}")
    print(f"   ✅ Backtesting ejecutado exitosamente")
    print()
    print("🎉 La refactorización está funcionando correctamente!")
    print("🚀 El sistema está listo para ejecutar backtests completos.")
    print()
    print("Para ejecutar un backtest completo, usa:")
    print("   python main.py --asset btc_usd --mode backtest")
    print()
    
except Exception as e:
    # ========================================================================
    # MANEJO DE ERRORES
    # ========================================================================
    print("\n" + "=" * 80)
    print("❌ ERROR DETECTADO EN EL TEST")
    print("=" * 80)
    print()
    print(f"🔍 Tipo de error: {type(e).__name__}")
    print(f"📝 Mensaje: {str(e)}")
    print()
    print("📋 TRACEBACK COMPLETO:")
    print("-" * 80)
    traceback.print_exc()
    print("-" * 80)
    print()
    print("💡 DIAGNÓSTICO:")
    print("   El error ocurrió durante la ejecución del test.")
    print("   Revisa el traceback anterior para identificar la línea exacta del problema.")
    print()
    sys.exit(1)

