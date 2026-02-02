"""
BZ Alpha - Backtester v3.7 (ESTRATEGIA ADAPTATIVA: TSL DINÁMICO + FILTROS MEJORADOS)
Módulo crítico para Walk-Forward Analysis y Backtesting.

VERSIÓN 3.7: ESTRATEGIA ADAPTATIVA (NUEVO)
===========================================
- Estrategia: Long-Only con Walk-Forward Analysis
- Trailing Stop Loss: Dinámico basado en ATR (High - 3*ATR_14)
- Tamaño de Posición Dinámico: Basado en ATR
- SALIDA HÍBRIDA: Break-Even + Trailing Stop Dinámico
- Sin look-ahead bias: Predicciones out-of-sample con shift
- Simulación realista: Costos de transacción incluidos
- Operación 24/7: Sin restricción de días (domingos permitidos)
- Filtro de Sobrecompra: RSI > 75 bloquea entradas

LÓGICA DE SALIDA HÍBRIDA v3.7
==============================
Condición de ENTRADA: Señal = 1 + RSI <= 75 + ADX >= umbral + OBV >= OBV_SMA_20
Condición de SALIDA: TSL activado O (Señal = 0 Y Precio < SMA_20)

REGLAS DE SALIDA:
1. Trailing Stop Loss (TSL) Dinámico: High - (ATR_14 * 3.0)
   - Se adapta a la volatilidad del activo
   - Fallback: 10% fijo si ATR no está disponible
2. Break-Even: Si ROI > 5%, mover Stop Loss a Precio Entrada + 1%
   - El Stop Loss nunca baja: max(TSL_dinámico, Precio_Entrada * 1.01)
   - Solo un nivel de bloqueo (5%), el TSL dinámico maneja el resto

MEJORAS IMPLEMENTADAS v3.7
===========================
✓ Mejora #1: TSL Dinámico basado en ATR (High - 3*ATR_14)
   - Se adapta automáticamente a la volatilidad del activo
   - Mejor Profit Factor en activos volátiles
✓ Mejora #2: Eliminado filtro de domingo
   - Operación 24/7 permitida
   - Filtros ADX y OBV se encargan de la calidad de la tendencia
✓ Mejora #3: Filtro de Sobrecompra (RSI > 75)
   - Evita entradas tardías cuando el activo está muy extendido
   - Mejora el timing de entrada

CORRECCIONES CRÍTICAS IMPLEMENTADAS
====================================
✓ Corrección #1: Predicciones con shift(1) para evitar look-ahead bias
✓ Corrección #2: Simulación realista sin .clip()
✓ Corrección #3: TSL dinámico desde precio_maximo_trade
✓ Corrección #4: Tamaño de posición dinámico basado en volatilidad (ATR)
✓ Corrección #5: Contabilidad de venta corregida - SUMAR efectivo en vez de REEMPLAZAR
✓ Corrección #6: Análisis detallado de trades (v3.4)
✓ Corrección #7: Lógica de salida asimétrica (v3.5)
✓ Corrección #8: Estrategia híbrida Break-Even + TSL (v3.6)
✓ Mejora #1-3: TSL dinámico, sin filtro domingo, filtro RSI (v3.7)

GUARDIÁN DE RIESGO v3.0
========================
El backtester ajusta el tamaño de posición dinámicamente:
- ATR > Cuantil 75 (Alta volatilidad) → Risk Factor: 5%
- ATR < Cuantil 25 (Baja volatilidad) → Risk Factor: 12%
- ATR en rango normal → Risk Factor: 10%
"""

import pandas as pd
import matplotlib
matplotlib.use('Agg')  # <--- FIX: Fuerza modo sin interfaz gráfica para evitar errores de hilos
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from typing import Optional, Tuple
import os

from typing import Dict
from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()

# Constante para capital inicial
CAPITAL_INICIAL = 10000


def calcular_metricas_rendimiento(retornos: pd.Series) -> dict:
    """
    Calcula métricas de rendimiento a partir de una serie de retornos.
    """
    try:
        # Rendimiento acumulado
        rendimiento_acum = (1 + retornos).cumprod()
        rendimiento_total = (rendimiento_acum.iloc[-1] - 1) * 100
        
        # Métricas adicionales
        volatilidad = retornos.std() * (252 ** 0.5) * 100  # Anualizada
        sharpe_ratio = (retornos.mean() * 252) / (retornos.std() * (252 ** 0.5)) if retornos.std() > 0 else 0
        
        # Máximo drawdown
        peak = rendimiento_acum.expanding().max()
        drawdown = (rendimiento_acum - peak) / peak
        max_drawdown = drawdown.min() * 100
        
        return {
            'rendimiento_total': rendimiento_total,
            'rendimiento_acum': rendimiento_acum,
            'volatilidad': volatilidad,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown
        }
    except Exception as e:
        logger.error(f"[ERROR] Error calculando métricas: {str(e)}")
        return {
            'rendimiento_total': 0.0,
            'rendimiento_acum': pd.Series([1.0]),
            'volatilidad': 0.0,
            'sharpe_ratio': 0.0,
            'max_drawdown': 0.0
        }


def mostrar_reporte_backtesting(metricas_bz: dict, metricas_bh: dict) -> None:
    """
    Muestra el reporte de backtesting con métricas comparativas.
    """
    try:
        logger.info("\n" + "=" * 70)
        logger.info("REPORTE DE BACKTESTING - BZ ALPHA vs BUY & HOLD")
        logger.info("=" * 70)
        
        logger.info("\n📊 RENDIMIENTO TOTAL:")
        logger.info(f"   BZ Alpha Strategy: {metricas_bz['rendimiento_total']:.2f}%")
        logger.info(f"   Buy & Hold:        {metricas_bh['rendimiento_total']:.2f}%")
        
        diferencia = metricas_bz['rendimiento_total'] - metricas_bh['rendimiento_total']
        logger.info(f"   Diferencia:        {diferencia:+.2f}pp")
        
        logger.info("\n📈 MÉTRICAS DE RIESGO:")
        logger.info(f"   Volatilidad BZ Alpha: {metricas_bz['volatilidad']:.2f}%")
        logger.info(f"   Volatilidad Buy&Hold: {metricas_bh['volatilidad']:.2f}%")
        logger.info(f"   Sharpe BZ Alpha:      {metricas_bz['sharpe_ratio']:.3f}")
        logger.info(f"   Sharpe Buy&Hold:      {metricas_bh['sharpe_ratio']:.3f}")
        logger.info(f"   Max Drawdown BZ Alpha: {metricas_bz['max_drawdown']:.2f}%")
        logger.info(f"   Max Drawdown Buy&Hold: {metricas_bh['max_drawdown']:.2f}%")
        
        logger.info("\n🎯 EVALUACIÓN:")
        if diferencia > 0:
            logger.info(f"   ✅ BZ Alpha supera Buy & Hold por {diferencia:.2f}pp")
        else:
            logger.info(f"   ⚠️ Buy & Hold supera BZ Alpha por {abs(diferencia):.2f}pp")
        
        # ====================================================================
        # 💵 REPORTE FINANCIERO (Capital Inicial: $10,000)
        # ====================================================================
        logger.info("\n" + "=" * 70)
        logger.info("💵 REPORTE FINANCIERO (Capital Inicial: $10,000)")
        logger.info("=" * 70)
        
        # Calcular capital final para ambas estrategias
        capital_final_bz = CAPITAL_INICIAL * (1 + metricas_bz['rendimiento_total'] / 100)
        capital_final_bh = CAPITAL_INICIAL * (1 + metricas_bh['rendimiento_total'] / 100)
        
        # Calcular ganancia/pérdida neta
        ganancia_neta_bz = capital_final_bz - CAPITAL_INICIAL
        ganancia_neta_bh = capital_final_bh - CAPITAL_INICIAL
        
        # Calcular diferencia monetaria
        diferencia_monetaria = capital_final_bz - capital_final_bh
        
        logger.info("\n💰 CAPITAL FINAL:")
        logger.info(f"   BZ Alpha Strategy: ${capital_final_bz:,.2f}")
        logger.info(f"   Buy & Hold:        ${capital_final_bh:,.2f}")
        
        logger.info("\n💵 GANANCIA/PÉRDIDA NETA:")
        logger.info(f"   BZ Alpha Strategy: ${ganancia_neta_bz:+,.2f}")
        logger.info(f"   Buy & Hold:        ${ganancia_neta_bh:+,.2f}")
        
        logger.info("\n📊 DIFERENCIA MONETARIA:")
        if diferencia_monetaria > 0:
            logger.info(f"   ✅ BZ Alpha generó ${diferencia_monetaria:,.2f} más que Buy & Hold")
        elif diferencia_monetaria < 0:
            logger.info(f"   ⚠️ Buy & Hold generó ${abs(diferencia_monetaria):,.2f} más que BZ Alpha")
        else:
            logger.info(f"   ⚖️ Ambas estrategias generaron el mismo capital final")
            
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"[ERROR] Error mostrando reporte: {str(e)}")


def generar_grafico_backtesting(equity_bz: pd.Series, equity_bh: pd.Series, 
                               predicciones: pd.Series, ticker: str) -> None:
    """
    Genera gráfico de backtesting con curva de capital y señales.
    """
    try:
        # Crear directorio de gráficos si no existe
        os.makedirs('charts', exist_ok=True)
        
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(16, 12))
        
        # Gráfico 1: Curva de capital
        ax1.plot(equity_bz.index, equity_bz, label='BZ Alpha Strategy', color='#2E86AB', linewidth=2)
        ax1.plot(equity_bh.index, equity_bh, label='Buy & Hold', color='#A23B72', linewidth=2)
        ax1.set_title(f'Curva de Capital - {ticker}')
        ax1.set_ylabel('Capital ($)')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # Gráfico 2: Retornos acumulados
        retornos_bz = (equity_bz / CAPITAL_INICIAL - 1) * 100
        retornos_bh = (equity_bh / CAPITAL_INICIAL - 1) * 100
        
        ax2.plot(retornos_bz.index, retornos_bz, label='BZ Alpha (%)', color='#2E86AB', linewidth=2)
        ax2.plot(retornos_bh.index, retornos_bh, label='Buy & Hold (%)', color='#A23B72', linewidth=2)
        ax2.set_title('Retornos Acumulados (%)')
        ax2.set_ylabel('Retorno (%)')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        # Gráfico 3: Señales del modelo
        ax3.plot(predicciones.index, predicciones, label='Señales', color='orange', alpha=0.7)
        ax3.fill_between(predicciones.index, 0, predicciones, alpha=0.3, color='orange')
        ax3.set_title('Señales del Modelo (1=Compra, 0=Mantener)')
        ax3.set_ylabel('Señal')
        ax3.set_xlabel('Fecha')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        # Guardar gráfico
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'charts/backtest_final_{ticker}_{timestamp}.png'
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info(f"[CHART] Gráfico final guardado: {filename}")
        
    except Exception as e:
        logger.error(f"[ERROR] Error generando gráfico: {str(e)}")


def ejecutar_walk_forward_analysis(datos_completos: pd.DataFrame, 
                                   params_optimizados: Optional[Dict] = None,
                                   asset_config = None) -> Optional[pd.Series]:
    """
    Ejecuta Walk-Forward Analysis para generar predicciones out-of-sample.
    
    Args:
        datos_completos: DataFrame con todas las características y target
        params_optimizados: Diccionario con hiperparámetros optimizados (opcional)
        asset_config: Módulo de configuración del activo (requerido)
    
    Returns:
        Serie consolidada con todas las predicciones out-of-sample
    """
    if asset_config is None:
        logger.error("[ERROR] Se requiere especificar la configuración del activo")
        return None
        
    # Importar módulos de model_trainer
    from src.strategies.btc_swing_v1.model_trainer import entrenar_modelo_ventana, entrenar_modelo_xgboost, predecir_ventana
    
    try:
        logger.info("[WFA] Iniciando Walk-Forward Analysis...")
        logger.info(f"[WFA] Modelo seleccionado: {asset_config.MODELO_A_USAR}")
        
        # Lista para almacenar todas las predicciones
        todas_predicciones = []
        
        # Obtener fechas disponibles
        fechas = datos_completos.index
        fecha_inicio = fechas[0]
        fecha_fin = fechas[-1]
        
        logger.info(f"[WFA] Período total: {fecha_inicio.date()} a {fecha_fin.date()}")
        logger.info(f"[WFA] Ventana entrenamiento: {asset_config.TRAIN_WINDOW_SIZE} días")
        logger.info(f"[WFA] Ventana prueba: {asset_config.TEST_WINDOW_SIZE} días")
        
        # Calcular fecha de inicio para Walk-Forward (necesitamos datos suficientes para entrenar)
        fecha_inicio_wfa = fecha_inicio + timedelta(days=asset_config.TRAIN_WINDOW_SIZE)
        
        ventana_actual = 1
        fecha_actual = fecha_inicio_wfa
        
        while fecha_actual <= fecha_fin - timedelta(days=asset_config.TEST_WINDOW_SIZE):
            logger.info(f"\n[WFA] === VENTANA {ventana_actual} ===")
            
            # Definir período de entrenamiento
            fecha_fin_train = fecha_actual
            fecha_inicio_train = fecha_fin_train - timedelta(days=asset_config.TRAIN_WINDOW_SIZE)
            
            # Definir período de prueba
            fecha_inicio_test = fecha_actual + timedelta(days=1)
            fecha_fin_test = fecha_inicio_test + timedelta(days=asset_config.TEST_WINDOW_SIZE - 1)
            
            # Asegurar que no excedemos los datos disponibles
            if fecha_fin_test > fecha_fin:
                fecha_fin_test = fecha_fin
            
            logger.info(f"[WFA] Entrenamiento: {fecha_inicio_train.date()} a {fecha_fin_train.date()}")
            logger.info(f"[WFA] Prueba: {fecha_inicio_test.date()} a {fecha_fin_test.date()}")
            
            # Entrenar modelo para esta ventana según configuración
            umbral_long = 0.5  # Default
            if asset_config.MODELO_A_USAR == 'XGBoost':
                # Preparar conjunto de validación (últimos 30 días del entrenamiento)
                fecha_inicio_val = fecha_fin_train - timedelta(days=30)
                resultado = entrenar_modelo_xgboost(
                    datos_completos, 
                    fecha_inicio_train.strftime('%Y-%m-%d'),
                    fecha_fin_train.strftime('%Y-%m-%d'),
                    params_optimizados,
                    asset_config.FEATURES,
                    asset_config.TARGET,
                    use_asymmetric_loss=True,
                    fecha_inicio_val=fecha_inicio_val.strftime('%Y-%m-%d'),
                    fecha_fin_val=fecha_fin_train.strftime('%Y-%m-%d')
                )
                if resultado is not None:
                    modelo, umbral_long, _ = resultado  # Ignorar features seleccionadas en backtest
                else:
                    modelo = None
            else:  # RandomForest
                modelo = entrenar_modelo_ventana(
                    datos_completos, 
                    fecha_inicio_train.strftime('%Y-%m-%d'),
                    fecha_fin_train.strftime('%Y-%m-%d'),
                    params_optimizados,
                    asset_config.FEATURES,
                    asset_config.TARGET
                )
            
            if modelo is None:
                logger.error(f"[WFA] Error entrenando modelo en ventana {ventana_actual}")
                fecha_actual += timedelta(days=asset_config.TEST_WINDOW_SIZE)
                ventana_actual += 1
                continue
            
            # Generar predicciones para el período de prueba
            predicciones_ventana = predecir_ventana(
                modelo,
                datos_completos,
                fecha_inicio_test.strftime('%Y-%m-%d'),
                fecha_fin_test.strftime('%Y-%m-%d'),
                asset_config.FEATURES,
                umbral_long=umbral_long if asset_config.MODELO_A_USAR == 'XGBoost' else 0.5
            )
            
            if predicciones_ventana is not None and len(predicciones_ventana) > 0:
                todas_predicciones.append(predicciones_ventana)
                logger.info(f"[WFA] Predicciones generadas: {len(predicciones_ventana)}")
            else:
                logger.warning(f"[WFA] No se generaron predicciones para ventana {ventana_actual}")
            
            # Avanzar a la siguiente ventana
            fecha_actual += timedelta(days=asset_config.TEST_WINDOW_SIZE)
            ventana_actual += 1
        
        # Consolidar todas las predicciones
        if not todas_predicciones:
            logger.error("[WFA] No se generaron predicciones")
            return None
        
        predicciones_consolidadas = pd.concat(todas_predicciones)
        predicciones_consolidadas = predicciones_consolidadas.sort_index()
        
        logger.info("\n[WFA] Walk-Forward Analysis completado")
        logger.info(f"[WFA] Total predicciones out-of-sample: {len(predicciones_consolidadas)}")
        logger.info(f"[WFA] Período predicciones: {predicciones_consolidadas.index[0].date()} a {predicciones_consolidadas.index[-1].date()}")
        
        return predicciones_consolidadas
        
    except Exception as e:
        logger.error(f"[ERROR] Error en Walk-Forward Analysis: {str(e)}")
        return None
        

def ejecutar_backtesting(datos_completos: pd.DataFrame, predicciones: pd.Series, ticker: str, 
                         tsl_valor: Optional[float] = None, asset_config = None,
                         params_optimizados: Optional[Dict] = None) -> Tuple[float, float, dict]:
    """
    Ejecuta backtesting con las predicciones out-of-sample y Trailing Stop Loss dinámico.
    
    ESTRATEGIA LONG-ONLY CON TRAILING STOP LOSS:
    - Predicción = 1: Entrar en posición LARGA
    - Predicción = 0: Salir de posición (si está en una)
    - TSL: Proteger ganancias con stop dinámico configurable
    - Filtro ADX: Solo operar cuando la fuerza de tendencia es suficiente
    
    Args:
        datos_completos: DataFrame con datos completos
        predicciones: Serie con predicciones out-of-sample (0 o 1)
        ticker: Símbolo del activo
        tsl_valor: Valor opcional del Trailing Stop Loss (si no se pasa, usa el de config)
        asset_config: Módulo de configuración del activo (requerido)
        params_optimizados: Diccionario con hiperparámetros optimizados (incluye adx_threshold)
    
    Returns:
        Tupla con (rendimiento_bz_alpha, rendimiento_buy_hold, metricas_bz)
    """
    # <--- INICIO DEL BLOQUE DE REEMPLAZO --->
    if asset_config is None:
        logger.error("[ERROR] Se requiere especificar la configuración del activo")
        return 0.0, 0.0, {}
    
    # Guarda de seguridad: asegurar que params_optimizados sea un diccionario iterable
    if params_optimizados is None:
        params_optimizados = {}
        
    # Usar el valor personalizado o el por defecto
    tsl_a_usar = tsl_valor if tsl_valor is not None else asset_config.TRAILING_STOP_PCT
    
    logger.info("\n" + "=" * 70)
    logger.info(f"[BACKTEST] EJECUTANDO SIMULACIÓN FINAL CON TRAILING STOP ({tsl_a_usar:.0%})")
    logger.info("=" * 70)

    try:
        backtest_df = datos_completos.loc[predicciones.index].copy()
        backtest_df['Signal'] = predicciones.shift(1)
        backtest_df.dropna(subset=['Signal'], inplace=True)
        
        logger.info(f"[CONFIGURACIÓN] Capital inicial: ${CAPITAL_INICIAL:,.2f}")
        logger.info(f"[CONFIGURACIÓN] Trailing Stop Loss: {tsl_a_usar:.0%}")
        logger.info(f"[CONFIGURACIÓN] Comisión por transacción: {asset_config.COSTOS_TRANSACCION:.2%}")
        logger.info(f"[CONFIGURACIÓN] Período de backtest: {backtest_df.index[0].date()} a {backtest_df.index[-1].date()}")
        logger.info(f"[CONFIGURACIÓN] Total de días a simular: {len(backtest_df)}")
        
        # Verificar que ATR_14 esté disponible
        if 'ATR_14' not in backtest_df.columns:
            logger.warning("[BACKTEST] ATR_14 no encontrado. Usando tamaño de posición fijo (10%)")
            usar_riesgo_dinamico = False
        else:
            logger.info("[BACKTEST] 🛡️ Guardián de Riesgo v3.0 activado en backtesting")
            usar_riesgo_dinamico = True
        
        # Verificar que ADX_14 esté disponible para filtro de tendencia
        if 'ADX_14' not in backtest_df.columns:
            logger.warning("[BACKTEST] ⚠️ ADX_14 no encontrado. El filtro de fuerza de tendencia no se aplicará.")
            usar_filtro_adx = False
            adx_threshold = 20  # Valor por defecto (no se usará si el filtro está desactivado)
        else:
            # Obtener umbral ADX de params_optimizados usando .get() con valor por defecto (más robusto)
            adx_threshold = params_optimizados.get('adx_threshold', 20)
            if 'adx_threshold' in params_optimizados:
                logger.info(f"[BACKTEST] 📊 Filtro de Fuerza de Tendencia (ADX) activado - Umbral dinámico: {adx_threshold}")
            else:
                logger.info(f"[BACKTEST] 📊 Filtro de Fuerza de Tendencia (ADX) activado - Umbral por defecto: {adx_threshold}")
            usar_filtro_adx = True
        
        # Verificar que OBV y OBV_SMA_20 estén disponibles para filtro de volumen
        if 'OBV' not in backtest_df.columns or 'OBV_SMA_20' not in backtest_df.columns:
            logger.warning("[BACKTEST] ⚠️ OBV u OBV_SMA_20 no encontrados. El filtro de volumen no se aplicará.")
            usar_filtro_volumen = False
        else:
            logger.info(f"[BACKTEST] 📊 Filtro de Volumen (OBV) activado - Confirmación de volumen requerida")
            usar_filtro_volumen = True
        
        # Análisis preliminar de señales
        total_señales_compra = (backtest_df['Signal'] == 1).sum()
        total_señales_venta = (backtest_df['Signal'] == 0).sum()
        logger.info(f"[SEÑALES] Total señales de compra (1): {total_señales_compra}")
        logger.info(f"[SEÑALES] Total señales de mantener (0): {total_señales_venta}")
        logger.info(f"[SEÑALES] Ratio compra/total: {total_señales_compra/len(backtest_df)*100:.1f}%")
        
        logger.info("\n" + "=" * 70)
        logger.info("[DEBUG] INICIANDO SIMULACIÓN DETALLADA")
        logger.info("=" * 70 + "\n")

        capital_total = CAPITAL_INICIAL  # Capital total disponible
        efectivo = CAPITAL_INICIAL  # Efectivo disponible
        cantidad_activo = 0.0  # Cantidad de activo en posición
        precio_entrada = 0.0
        precio_maximo_trade = 0.0
        equity_curve = []
        num_operaciones = 0
        
        # Variables para tracking de riesgo dinámico
        risk_factors_usados = []
        volatilidades_detectadas = []
        
        # ====================================================================
        # NUEVO: REGISTRO DE OPERACIONES PARA ANÁLISIS DE TRADES
        # ====================================================================
        trades_log = []  # Lista para registrar cada operación cerrada
        fecha_entrada = None  # Fecha de entrada del trade actual

        for idx, (fecha, row) in enumerate(backtest_df.iterrows()):
            precio_actual = row['Close']
            signal = row['Signal']
            
            en_posicion = (cantidad_activo > 0)
            
            # ====================================================================
            # LOG DEBUG: INICIO DE ITERACIÓN
            # ====================================================================
            logger.debug(f"\n{'='*80}")
            logger.debug(f"[ITERACIÓN {idx}] Fecha: {fecha.date()} | Precio: ${precio_actual:.2f} | Señal: {signal}")
            logger.debug(f"[ESTADO PREVIO] En Posición: {en_posicion} | Efectivo: ${efectivo:.2f} | Cantidad Activo: {cantidad_activo:.8f}")
            logger.debug(f"[ESTADO PREVIO] Capital Total: ${capital_total:.2f} | Num Ops: {num_operaciones}")

            # ====================================================================
            # LÓGICA DE SALIDA (Trailing Stop Loss o Señal de Venta)
            # ====================================================================
            if en_posicion:
                # Calcular TSL estándar basado en ATR (dinámico) o fallback fijo
                # MEJORA 1: TSL Dinámico basado en ATR (se adapta a la volatilidad del activo)
                if usar_riesgo_dinamico and 'ATR_14' in row and not pd.isna(row.get('ATR_14')):
                    # Usar ATR_14 * atr_multiplier (optimizado) para calcular el trailing stop dinámico
                    atr_valor = row['ATR_14']
                    atr_multiplier = params_optimizados.get('atr_multiplier', 3.0)  # Valor por defecto: 3.0
                    nivel_tsl_estandar = precio_maximo_trade - (atr_valor * atr_multiplier)
                    logger.debug(f"[TSL DINÁMICO] ATR_14: {atr_valor:.2f} | Multiplicador: {atr_multiplier:.2f} | TSL: ${nivel_tsl_estandar:.2f} (High - {atr_multiplier:.2f}*ATR)")
                else:
                    # Fallback: usar porcentaje fijo del 10% si ATR no está disponible
                    nivel_tsl_estandar = precio_maximo_trade * (1 - 0.10)
                    logger.debug(f"[TSL FALLBACK] ATR no disponible, usando 10% fijo: ${nivel_tsl_estandar:.2f}")
                
                # ====================================================================
                # REGLA DE BLOQUEO BREAK-EVEN (Híbrida: Break-Even + TSL Estándar)
                # ====================================================================
                # Calcular ROI del trade
                roi_actual = (precio_actual - precio_entrada) / precio_entrada
                
                # Si ROI > 5%, activar Break-Even al +1% del precio de entrada
                nivel_tsl = nivel_tsl_estandar  # Inicializar con TSL estándar
                break_even_activo = False
                
                if roi_actual > 0.05:  # ROI > 5%
                    break_even_stop = precio_entrada * 1.01  # Precio entrada + 1%
                    # El stop loss nunca debe bajar: usar el máximo entre TSL estándar y Break-Even
                    nivel_tsl = max(nivel_tsl_estandar, break_even_stop)
                    break_even_activo = True
                    
                    logger.debug(f"[PROFIT PROTECT] 🛡️ Trade asegurado al +1% (ROI actual > 5%)")
                    logger.debug(f"   → ROI actual: {roi_actual*100:.2f}% | Precio entrada: ${precio_entrada:.2f}")
                    logger.debug(f"   → Break-Even Stop: ${break_even_stop:.2f} | TSL estándar: ${nivel_tsl_estandar:.2f}")
                    logger.debug(f"   → Stop Loss final: ${nivel_tsl:.2f} (max de ambos)")
                
                # Obtener SMA_20 para lógica de salida asimétrica
                sma_20 = row.get('SMA_20', precio_actual)  # Fallback al precio actual si no existe
                
                logger.debug(f"[EVALUANDO SALIDA] Precio Máximo Trade: ${precio_maximo_trade:.2f} | Nivel TSL: ${nivel_tsl:.2f}")
                logger.debug(f"[EVALUANDO SALIDA] ROI actual: {roi_actual*100:.2f}% | Break-Even activo: {break_even_activo}")
                logger.debug(f"[EVALUANDO SALIDA] SMA_20: ${sma_20:.2f} | Precio actual: ${precio_actual:.2f}")
                logger.debug(f"[EVALUANDO SALIDA] Condiciones: precio_actual < nivel_tsl = {precio_actual < nivel_tsl} | signal == 0 = {signal == 0} | precio_actual < SMA_20 = {precio_actual < sma_20}")
                
                # ====================================================================
                # LÓGICA DE SALIDA ASIMÉTRICA v3.5
                # Condición: TSL activado O (Señal 0 Y Precio < SMA_20)
                # Objetivo: Salidas más estrictas = dejar correr las ganancias
                # ====================================================================
                if precio_actual < nivel_tsl or (signal == 0 and precio_actual < sma_20):
                    logger.debug(f"🔴 [INTENTO DE VENTA] en_posicion={en_posicion}, señal={signal}, precio_actual=${precio_actual:.2f}, stop_loss_price=${nivel_tsl:.2f}")
                    
                    # Guardar valores antes de la venta para el log
                    cantidad_antes = cantidad_activo
                    efectivo_antes = efectivo
                    
                    # VENDER: Convertir activo a efectivo y SUMARLO al efectivo existente
                    valor_venta = cantidad_activo * precio_actual
                    efectivo = efectivo + (valor_venta * (1 - asset_config.COSTOS_TRANSACCION))
                    cantidad_activo = 0.0
                    
                    # Determinar razón de salida según la lógica asimétrica v3.5
                    if precio_actual < nivel_tsl:
                        razon_salida = "TSL activado"
                        exit_reason = "TSL"
                    elif signal == 0 and precio_actual < sma_20:
                        razon_salida = "Señal 0 + Cruce SMA20"
                        exit_reason = "Signal+SMA20"
                    else:
                        razon_salida = "Condición de salida"
                        exit_reason = "Other"
                    
                    logger.debug(f"✅ [VENTA EJECUTADA] Razón: {razon_salida}")
                    logger.debug(f"   → Vendido: {cantidad_antes:.8f} unidades a ${precio_actual:.2f}")
                    logger.debug(f"   → Valor bruto de venta: ${valor_venta:.2f}")
                    logger.debug(f"   → Comisión: ${valor_venta * asset_config.COSTOS_TRANSACCION:.2f}")
                    logger.debug(f"   → Valor neto añadido al efectivo: ${valor_venta * (1 - asset_config.COSTOS_TRANSACCION):.2f}")
                    logger.debug(f"   → Efectivo antes: ${efectivo_antes:.2f} | Efectivo después: ${efectivo:.2f}")
                    logger.debug(f"[ESTADO POST-VENTA] Efectivo=${efectivo:.2f}, Cantidad Activo={cantidad_activo:.8f}, Capital Total=${efectivo:.2f}")
                    
                    # ====================================================================
                    # REGISTRAR OPERACIÓN CERRADA EN TRADES_LOG
                    # ====================================================================
                    if fecha_entrada is not None:
                        holding_period = (fecha - fecha_entrada).days
                        return_pct = ((precio_actual - precio_entrada) / precio_entrada) * 100
                        
                        trade_record = {
                            'entry_date': fecha_entrada,
                            'exit_date': fecha,
                            'holding_period': holding_period,
                            'entry_price': precio_entrada,
                            'exit_price': precio_actual,
                            'return_pct': return_pct,
                            'exit_reason': exit_reason
                        }
                        trades_log.append(trade_record)
                        
                        logger.debug(f"📊 [TRADE REGISTRADO] Entrada: {fecha_entrada.date()} | Salida: {fecha.date()} | Días: {holding_period} | Retorno: {return_pct:.2f}% | Razón: {exit_reason}")
                        
                        # Resetear fecha_entrada
                        fecha_entrada = None
                else:
                    logger.debug(f"⚪ [MANTENER POSICIÓN] Todas las condiciones de salida son False. Manteniendo posición.")

            # ====================================================================
            # LÓGICA DE ENTRADA: Señal de Compra (con Filtros: RSI, ADX y Volumen)
            # MEJORA 2: Eliminado filtro de domingo - operamos 24/7
            # ====================================================================
            if signal == 1 and not en_posicion:
                # ====================================================================
                # MEJORA 3: FILTRO DE SOBRECOMPRA (RSI): Evitar comprar si RSI > rsi_max_buy (optimizado)
                # ====================================================================
                rsi_filtrado = False
                rsi_max_buy = params_optimizados.get('rsi_max_buy', 75)  # Valor por defecto: 75
                
                try:
                    rsi_valor = row.get('RSI', None)
                    
                    if rsi_valor is None or pd.isna(rsi_valor):
                        # Si no hay valor de RSI, asumir condición válida (no filtrar)
                        logger.debug(f"[FILTER] RSI no disponible en esta fecha. Asumiendo condición válida.")
                        rsi_filtrado = False
                    elif rsi_valor > rsi_max_buy:
                        # Sobrecompra: filtrar la operación
                        logger.debug(f"[FILTER] 🚫 Señal de compra ignorada por RSI alto (RSI={rsi_valor:.2f} > {rsi_max_buy})")
                        rsi_filtrado = True
                    else:
                        # RSI <= rsi_max_buy: condición válida, continuar con la compra
                        logger.debug(f"[FILTER] ✅ RSI válido (RSI={rsi_valor:.2f} <= {rsi_max_buy})")
                        rsi_filtrado = False
                except Exception as e:
                    # Manejo de errores: si algo falla, asumir condición válida
                    logger.warning(f"[FILTER] ⚠️ Error al evaluar RSI: {str(e)}. Asumiendo condición válida.")
                    rsi_filtrado = False
                
                # Si el filtro RSI no bloqueó la operación, verificar siguiente filtro
                if not rsi_filtrado:
                    # ====================================================================
                    # FILTRO DE ADX: Solo operar con tendencia fuerte (ADX >= umbral dinámico)
                    # ====================================================================
                    adx_filtrado = False
                    
                    if usar_filtro_adx:
                        try:
                            # Buscar columna ADX (probablemente ADX_14)
                            adx_valor = row.get('ADX_14', None)
                            
                            if adx_valor is None or pd.isna(adx_valor):
                                # Si no hay valor de ADX, asumir tendencia válida (no filtrar)
                                logger.debug(f"[FILTER] ADX no disponible en esta fecha. Asumiendo tendencia válida.")
                                adx_filtrado = False
                            elif adx_valor < adx_threshold:
                                # Tendencia débil: filtrar la operación
                                logger.info(f"🚫 Señal de compra filtrada por ADX bajo ({adx_valor:.2f} < {adx_threshold})")
                                adx_filtrado = True
                            else:
                                # Tendencia fuerte: ADX >= umbral, continuar con la compra
                                logger.debug(f"[FILTER] ✅ Tendencia fuerte confirmada (ADX={adx_valor:.2f} >= {adx_threshold})")
                                adx_filtrado = False
                        except Exception as e:
                            # Manejo de errores: si algo falla, asumir tendencia válida
                            logger.warning(f"[FILTER] ⚠️ Error al evaluar ADX: {str(e)}. Asumiendo tendencia válida.")
                            adx_filtrado = False
                    else:
                        # Si no hay filtro ADX activado, no filtrar
                        adx_filtrado = False
                    
                    # Si el filtro ADX no bloqueó la operación, verificar filtro de volumen
                    if not adx_filtrado:
                        # ====================================================================
                        # FILTRO DE VOLUMEN: Solo operar cuando OBV >= OBV_SMA_20 (volumen fuerte)
                        # ====================================================================
                        volumen_filtrado = False
                        
                        if usar_filtro_volumen:
                            try:
                                # Obtener valores de OBV y OBV_SMA_20
                                obv_valor = row.get('OBV', None)
                                obv_sma_20_valor = row.get('OBV_SMA_20', None)
                                
                                if obv_valor is None or pd.isna(obv_valor) or obv_sma_20_valor is None or pd.isna(obv_sma_20_valor):
                                    # Si no hay valores disponibles, asumir volumen válido (no filtrar)
                                    logger.debug(f"[FILTER] OBV u OBV_SMA_20 no disponibles en esta fecha. Asumiendo volumen válido.")
                                    volumen_filtrado = False
                                elif obv_valor < obv_sma_20_valor:
                                    # Volumen débil: filtrar la operación
                                    logger.debug(f"[FILTER] 📉 Señal de compra ignorada por Volumen débil (OBV < SMA20).")
                                    volumen_filtrado = True
                                else:
                                    # Volumen fuerte: OBV >= OBV_SMA_20, continuar con la compra
                                    logger.debug(f"[FILTER] ✅ Volumen confirmado")
                                    volumen_filtrado = False
                            except Exception as e:
                                # Manejo de errores: si algo falla, asumir volumen válido
                                logger.warning(f"[FILTER] ⚠️ Error al evaluar volumen: {str(e)}. Asumiendo volumen válido.")
                                volumen_filtrado = False
                        else:
                            # Si no hay filtro de volumen activado, no filtrar
                            volumen_filtrado = False
                        
                        # Si el filtro de volumen no bloqueó la operación, proceder con la compra
                        if not volumen_filtrado:
                            # RSI válido, tendencia fuerte y volumen confirmado: proceder con la lógica de compra completa
                            # ====================================================================
                            # 1. CÁLCULO DE RIESGO (Dinámico o Fijo)
                            # ====================================================================
                            logger.debug(f"🟢 [INTENTO DE COMPRA] en_posicion={en_posicion}, señal={signal}")
                            logger.debug(f"[EVALUANDO COMPRA] Efectivo disponible: ${efectivo:.2f}")
                            
                            # Calcular risk_factor basado en ATR (si está disponible)
                            if usar_riesgo_dinamico:
                                # Obtener ATR actual
                                atr_actual = row['ATR_14']
                                
                                # Calcular cuantiles usando SOLO datos históricos hasta esta fecha
                                # (Evitar lookahead bias: solo usar datos pasados)
                                datos_historicos = backtest_df.iloc[:idx + 1]  # Todos los datos hasta hoy (inclusive)
                                
                                logger.debug(f"[RIESGO DINÁMICO] ATR actual: {atr_actual:.2f} | Datos históricos disponibles: {len(datos_historicos)}")
                                
                                # Necesitamos al menos 252 días (1 año) para calcular cuantiles robustos
                                if len(datos_historicos) >= 252:
                                    # Usar el último año de datos históricos
                                    ventana_historica = datos_historicos.tail(252)
                                    atr_cuantil_25 = ventana_historica['ATR_14'].quantile(0.25)
                                    atr_cuantil_75 = ventana_historica['ATR_14'].quantile(0.75)
                                else:
                                    # Si no hay suficientes datos, usar todos los disponibles
                                    atr_cuantil_25 = datos_historicos['ATR_14'].quantile(0.25)
                                    atr_cuantil_75 = datos_historicos['ATR_14'].quantile(0.75)
                                
                                logger.debug(f"[RIESGO DINÁMICO] Cuantil 25: {atr_cuantil_25:.2f} | Cuantil 75: {atr_cuantil_75:.2f}")
                                
                                # Determinar el factor de riesgo según régimen de volatilidad
                                if atr_actual > atr_cuantil_75:
                                    # ALTA VOLATILIDAD: Reducir exposición
                                    risk_factor = 0.05
                                    nivel_volatilidad = "ALTA"
                                elif atr_actual < atr_cuantil_25:
                                    # BAJA VOLATILIDAD: Aumentar exposición
                                    risk_factor = 0.12
                                    nivel_volatilidad = "BAJA"
                                else:
                                    # VOLATILIDAD NORMAL: Exposición estándar
                                    risk_factor = 0.10
                                    nivel_volatilidad = "NORMAL"
                                
                                logger.debug(f"[RIESGO DINÁMICO] Régimen: {nivel_volatilidad} → Risk Factor: {risk_factor:.0%}")
                                
                                risk_factors_usados.append(risk_factor)
                                volatilidades_detectadas.append(nivel_volatilidad)
                            else:
                                # Sin riesgo dinámico: usar tamaño fijo del 10%
                                risk_factor = 0.10
                                nivel_volatilidad = "FIJO"
                                logger.debug(f"[RIESGO FIJO] Risk Factor: {risk_factor:.0%}")
                            
                            # ====================================================================
                            # 2. EJECUCIÓN DE LA ORDEN DE COMPRA
                            # ====================================================================
                            efectivo_antes = efectivo
                            monto_a_invertir = efectivo * risk_factor
                            efectivo_post_comision = monto_a_invertir * (1 - asset_config.COSTOS_TRANSACCION)
                            cantidad_activo = efectivo_post_comision / precio_actual
                            efectivo = efectivo - monto_a_invertir  # Reducir efectivo disponible
                            
                            # ====================================================================
                            # 3. ACTUALIZACIÓN DE VARIABLES DE ESTADO
                            # ====================================================================
                            precio_entrada = precio_actual
                            precio_maximo_trade = precio_actual
                            num_operaciones += 1
                            
                            # Registrar fecha de entrada para el trade
                            fecha_entrada = fecha
                            
                            logger.debug(f"✅ [COMPRA EJECUTADA] Operación #{num_operaciones}")
                            logger.debug(f"   → Fecha entrada: {fecha_entrada.date()}")
                            logger.debug(f"   → Volatilidad: {nivel_volatilidad} | Risk Factor: {risk_factor:.0%}")
                            logger.debug(f"   → Monto invertido: ${monto_a_invertir:.2f} ({risk_factor:.0%} de ${efectivo_antes:.2f})")
                            logger.debug(f"   → Comisión: ${monto_a_invertir * asset_config.COSTOS_TRANSACCION:.2f}")
                            logger.debug(f"   → Cantidad comprada: {cantidad_activo:.8f} unidades a ${precio_actual:.2f}")
                            logger.debug(f"   → Precio entrada: ${precio_entrada:.2f}")
                            logger.debug(f"[ESTADO POST-COMPRA] Efectivo=${efectivo:.2f}, Cantidad Activo={cantidad_activo:.8f}, Capital Total=${efectivo + (cantidad_activo * precio_actual):.2f}")
            else:
                # No se cumplieron las condiciones de compra
                if signal == 0:
                    logger.debug(f"⚪ [SIN ACCIÓN] Señal es 0 (no comprar) y no estamos en posición. Mantenemos efectivo.")
                else:
                    logger.debug(f"⚪ [SIN ACCIÓN] Razón desconocida. en_posicion={en_posicion}, signal={signal}")

            # ====================================================================
            # ACTUALIZAR VALOR DEL PORTAFOLIO
            # ====================================================================
            # Recalcular en_posicion después de compra/venta
            en_posicion = (cantidad_activo > 0)
            
            if en_posicion:
                # Actualizar precio máximo alcanzado en este trade
                precio_maximo_trade = max(precio_maximo_trade, precio_actual)
                # Valor total = efectivo + valor del activo
                capital_total = efectivo + (cantidad_activo * precio_actual)
                logger.debug(f"[ACTUALIZACIÓN] En posición: Precio máx trade actualizado a ${precio_maximo_trade:.2f}")
            else:
                # Fuera del mercado: capital = efectivo
                capital_total = efectivo
                logger.debug(f"[ACTUALIZACIÓN] Fuera del mercado: Capital = Efectivo")
            
            equity_curve.append(capital_total)
            
            # ====================================================================
            # LOG DEBUG: FIN DE ITERACIÓN
            # ====================================================================
            logger.debug(f"[ESTADO FINAL] En Posición: {en_posicion} | Capital Total: ${capital_total:.2f}")
            logger.debug(f"[EQUITY CURVE] Valor añadido a equity curve: ${capital_total:.2f}")
            
            # Advertencia si el efectivo es negativo (bug crítico)
            if efectivo < 0:
                logger.error(f"🚨 [ERROR CRÍTICO] EFECTIVO NEGATIVO: ${efectivo:.2f}")
            
            # Advertencia si el capital se está agotando
            if capital_total < CAPITAL_INICIAL * 0.10:
                logger.warning(f"⚠️ [ADVERTENCIA] Capital bajo: ${capital_total:.2f} ({capital_total/CAPITAL_INICIAL*100:.1f}% del inicial)")
            
            logger.debug(f"{'='*80}\n")

        backtest_df['Strategy_Equity'] = equity_curve
        backtest_df['Market_Return'] = backtest_df['Close'].pct_change().fillna(0)
        backtest_df['Buy_and_Hold_Equity'] = CAPITAL_INICIAL * (1 + backtest_df['Market_Return']).cumprod()
        
        # ====================================================================
        # NUEVO: REPORTE DE ANÁLISIS DE TRADES
        # ====================================================================
        if trades_log:
            logger.info("\n" + "=" * 70)
            logger.info("📊 REPORTE DE ANÁLISIS DE TRADES v3.4")
            logger.info("=" * 70)
            
            # Convertir lista de trades a DataFrame
            trades_df = pd.DataFrame(trades_log)
            
            # Guardar CSV en reports/ con nombre dinámico basado en ticker
            os.makedirs('reports', exist_ok=True)
            # Sanitizar ticker para nombre de archivo (reemplazar caracteres especiales)
            ticker_sanitizado = ticker.replace('/', '-').replace(' ', '_')
            csv_filename = f'reports/trade_log_{ticker_sanitizado}.csv'
            trades_df.to_csv(csv_filename, index=False)
            logger.info(f"[TRADES] Registro guardado en: {csv_filename}")
            
            # Separar operaciones ganadoras y perdedoras
            winning_trades = trades_df[trades_df['return_pct'] > 0]
            losing_trades = trades_df[trades_df['return_pct'] <= 0]
            
            total_trades = len(trades_df)
            num_winning = len(winning_trades)
            num_losing = len(losing_trades)
            
            # Calcular métricas clave
            win_rate = (num_winning / total_trades * 100) if total_trades > 0 else 0
            avg_win = winning_trades['return_pct'].mean() if num_winning > 0 else 0
            avg_loss = losing_trades['return_pct'].mean() if num_losing > 0 else 0
            
            # Profit Factor: Ganancia Total / Pérdida Total (en valor absoluto)
            total_gains = winning_trades['return_pct'].sum() if num_winning > 0 else 0
            total_losses = abs(losing_trades['return_pct'].sum()) if num_losing > 0 else 0
            profit_factor = (total_gains / total_losses) if total_losses > 0 else float('inf')
            
            # Duración promedio de las operaciones
            avg_holding_period = trades_df['holding_period'].mean()
            
            # Desglose por razón de cierre
            tsl_exits = len(trades_df[trades_df['exit_reason'] == 'TSL'])
            signal_exits = len(trades_df[trades_df['exit_reason'] == 'Signal'])
            
            # Mostrar reporte
            logger.info(f"\n[TRADES] Total de Operaciones Cerradas: {total_trades}")
            logger.info(f"[TRADES] Operaciones Ganadoras: {num_winning} ({num_winning/total_trades*100:.1f}%)")
            logger.info(f"[TRADES] Operaciones Perdedoras: {num_losing} ({num_losing/total_trades*100:.1f}%)")
            logger.info(f"\n[MÉTRICAS]")
            logger.info(f"  • Tasa de Acierto (Win Rate):        {win_rate:.2f}%")
            logger.info(f"  • Beneficio Promedio por Ganadora:   {avg_win:+.2f}%")
            logger.info(f"  • Pérdida Promedio por Perdedora:    {avg_loss:.2f}%")
            logger.info(f"  • Profit Factor:                     {profit_factor:.2f}")
            logger.info(f"  • Duración Promedio de Operaciones:  {avg_holding_period:.1f} días")
            logger.info(f"\n[CIERRES]")
            logger.info(f"  • Cerradas por TSL:                  {tsl_exits} ({tsl_exits/total_trades*100:.1f}%)")
            logger.info(f"  • Cerradas por Señal:                {signal_exits} ({signal_exits/total_trades*100:.1f}%)")
            
            # Mostrar mejor y peor operación
            best_trade = trades_df.loc[trades_df['return_pct'].idxmax()]
            worst_trade = trades_df.loc[trades_df['return_pct'].idxmin()]
            
            logger.info(f"\n[EXTREMOS]")
            logger.info(f"  • Mejor Operación:  {best_trade['return_pct']:+.2f}% ({best_trade['entry_date'].date()} → {best_trade['exit_date'].date()})")
            logger.info(f"  • Peor Operación:   {worst_trade['return_pct']:+.2f}% ({worst_trade['entry_date'].date()} → {worst_trade['exit_date'].date()})")
            
            logger.info("=" * 70)
        else:
            logger.warning("\n[TRADES] No se registraron operaciones cerradas durante el backtest")
        
        # ====================================================================
        # REPORTE DE GUARDIÁN DE RIESGO v3.0
        # ====================================================================
        if usar_riesgo_dinamico and len(risk_factors_usados) > 0:
            logger.info("\n" + "=" * 70)
            logger.info("🛡️ REPORTE DEL GUARDIÁN DE RIESGO v3.0")
            logger.info("=" * 70)
            
            # Contar distribución de regímenes de volatilidad
            from collections import Counter
            distribucion_volatilidad = Counter(volatilidades_detectadas)
            
            logger.info(f"\n[RIESGO] Total de operaciones: {num_operaciones}")
            logger.info(f"[RIESGO] Distribución de regímenes de volatilidad:")
            logger.info(f"         • Volatilidad ALTA (5%):    {distribucion_volatilidad.get('ALTA', 0):3d} operaciones ({distribucion_volatilidad.get('ALTA', 0)/num_operaciones*100:5.1f}%)")
            logger.info(f"         • Volatilidad NORMAL (10%): {distribucion_volatilidad.get('NORMAL', 0):3d} operaciones ({distribucion_volatilidad.get('NORMAL', 0)/num_operaciones*100:5.1f}%)")
            logger.info(f"         • Volatilidad BAJA (12%):   {distribucion_volatilidad.get('BAJA', 0):3d} operaciones ({distribucion_volatilidad.get('BAJA', 0)/num_operaciones*100:5.1f}%)")
            
            # Calcular risk factor promedio
            risk_factor_promedio = sum(risk_factors_usados) / len(risk_factors_usados)
            logger.info(f"\n[RIESGO] Factor de riesgo promedio: {risk_factor_promedio:.2%}")
            logger.info(f"[RIESGO] Factor de riesgo mínimo: {min(risk_factors_usados):.0%}")
            logger.info(f"[RIESGO] Factor de riesgo máximo: {max(risk_factors_usados):.0%}")
            
            logger.info("\n[RIESGO] ✅ Sistema de riesgo dinámico operó correctamente")
            logger.info("=" * 70)

        metricas_bz = calcular_metricas_rendimiento(backtest_df['Strategy_Equity'].pct_change().fillna(0))
        metricas_bh = calcular_metricas_rendimiento(backtest_df['Market_Return'])

        mostrar_reporte_backtesting(metricas_bz, metricas_bh)
        generar_grafico_backtesting(
            metricas_bz['rendimiento_acum'], 
            metricas_bh['rendimiento_acum'], 
            predicciones, 
            ticker
        )

        return metricas_bz['rendimiento_total'], metricas_bh['rendimiento_total'], metricas_bz

    except Exception as e:
        logger.error(f"[ERROR] Error durante backtesting: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return 0.0, 0.0, {}
    # <--- FIN DEL BLOQUE DE REEMPLAZO --->


def crear_grafico_backtest(datos: pd.DataFrame, capital_bz: list, capital_bh: list, 
                          predicciones: pd.Series, ticker: str) -> None:
    """
    Crea gráfico de resultados del backtesting con estrategia Long-Only.
    """
    try:
        # Crear directorio de gráficos si no existe
        os.makedirs('charts', exist_ok=True)
        
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(16, 12))
        
        # Gráfico 1: Precio del activo con señales
        ax1.plot(datos.index, datos['Close'], label=f'Precio {ticker}', color='black', alpha=0.7)
        
        # Marcar señales de compra
        señales_compra = datos.index[predicciones == 1]
        if len(señales_compra) > 0:
            ax1.scatter(señales_compra, datos.loc[señales_compra, 'Close'], 
                       color='green', marker='^', s=50, label='Señales Compra', alpha=0.7)
        
        ax1.set_title(f'Precio de {ticker} con Señales de Trading')
        ax1.set_ylabel('Precio ($)')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # Gráfico 2: Evolución del capital
        ax2.plot(datos.index, capital_bz, label='BZ Alpha Strategy', color='#2E86AB', linewidth=2)
        ax2.plot(datos.index, capital_bh, label='Buy & Hold', color='#A23B72', linewidth=2)
        ax2.set_title('Evolución del Capital')
        ax2.set_ylabel('Capital ($)')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        # Gráfico 3: Predicciones a lo largo del tiempo
        ax3.plot(datos.index, predicciones, label='Predicciones', color='orange', alpha=0.7)
        ax3.fill_between(datos.index, 0, predicciones, alpha=0.3, color='orange')
        ax3.set_title('Predicciones del Modelo (1=Compra, 0=Mantener)')
        ax3.set_ylabel('Predicción')
        ax3.set_xlabel('Fecha')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        # Guardar gráfico
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'charts/walkforward_{ticker}_{timestamp}.png'
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info(f"[CHART] Gráfico guardado: {filename}")
        
    except Exception as e:
        logger.error(f"[ERROR] Error creando gráfico: {str(e)}")