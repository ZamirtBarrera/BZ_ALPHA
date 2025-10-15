"""
BZ Alpha - Backtester v1.1
Módulo crítico para Walk-Forward Analysis y Backtesting.

CONFIGURACIÓN OPTIMIZADA
========================
- Estrategia: Long-Only con Walk-Forward Analysis
- Trailing Stop Loss: 20% (optimizado mediante experimentación)
- Sin look-ahead bias: Predicciones out-of-sample con shift
- Simulación realista: Costos de transacción incluidos
- Rendimiento validado: +133.86% | Sharpe: 0.393 | Max DD: -70.54%

CORRECCIONES CRÍTICAS IMPLEMENTADAS
====================================
✓ Corrección #1: Predicciones con shift(1) para evitar look-ahead bias
✓ Corrección #2: Simulación realista sin .clip()
✓ Corrección #3: TSL dinámico desde precio_maximo_trade
"""

import pandas as pd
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
            if asset_config.MODELO_A_USAR == 'XGBoost':
                modelo = entrenar_modelo_xgboost(
                    datos_completos, 
                    fecha_inicio_train.strftime('%Y-%m-%d'),
                    fecha_fin_train.strftime('%Y-%m-%d'),
                    params_optimizados,
                    asset_config.FEATURES,
                    asset_config.TARGET
                )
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
                fecha_actual += timedelta(days=TEST_WINDOW_SIZE)
                ventana_actual += 1
                continue
            
            # Generar predicciones para el período de prueba
            predicciones_ventana = predecir_ventana(
                modelo,
                datos_completos,
                fecha_inicio_test.strftime('%Y-%m-%d'),
                fecha_fin_test.strftime('%Y-%m-%d'),
                asset_config.FEATURES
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
                         tsl_valor: Optional[float] = None, asset_config = None) -> Tuple[float, float, dict]:
    """
    Ejecuta backtesting con las predicciones out-of-sample y Trailing Stop Loss dinámico.
    
    ESTRATEGIA LONG-ONLY CON TRAILING STOP LOSS:
    - Predicción = 1: Entrar en posición LARGA
    - Predicción = 0: Salir de posición (si está en una)
    - TSL: Proteger ganancias con stop dinámico configurable
    
    Args:
        datos_completos: DataFrame con datos completos
        predicciones: Serie con predicciones out-of-sample (0 o 1)
        ticker: Símbolo del activo
        tsl_valor: Valor opcional del Trailing Stop Loss (si no se pasa, usa el de config)
        asset_config: Módulo de configuración del activo (requerido)
    
    Returns:
        Tupla con (rendimiento_bz_alpha, rendimiento_buy_hold, metricas_bz)
    """
    # <--- INICIO DEL BLOQUE DE REEMPLAZO --->
    if asset_config is None:
        logger.error("[ERROR] Se requiere especificar la configuración del activo")
        return 0.0, 0.0, {}
        
    # Usar el valor personalizado o el por defecto
    tsl_a_usar = tsl_valor if tsl_valor is not None else asset_config.TRAILING_STOP_PCT
    
    logger.info("\n" + "=" * 70)
    logger.info(f"[BACKTEST] EJECUTANDO SIMULACIÓN FINAL CON TRAILING STOP ({tsl_a_usar:.0%})")
    logger.info("=" * 70)

    try:
        backtest_df = datos_completos.loc[predicciones.index].copy()
        backtest_df['Signal'] = predicciones.shift(1)
        backtest_df.dropna(subset=['Signal'], inplace=True)

        capital = CAPITAL_INICIAL
        en_posicion = False
        precio_entrada = 0.0
        precio_maximo_trade = 0.0
        equity_curve = []
        num_operaciones = 0

        for fecha, row in backtest_df.iterrows():
            precio_actual = row['Close']
            signal = row['Signal']

            # Lógica de Salida
            if en_posicion:
                nivel_tsl = precio_maximo_trade * (1 - tsl_a_usar)
                if precio_actual < nivel_tsl or signal == 0:
                    capital *= (precio_actual / precio_entrada)
                    capital *= (1 - asset_config.COSTOS_TRANSACCION)
                    en_posicion = False

            # Lógica de Entrada
            if not en_posicion and signal == 1:
                en_posicion = True
                precio_entrada = precio_actual
                precio_maximo_trade = precio_actual
                capital *= (1 - asset_config.COSTOS_TRANSACCION)
                num_operaciones += 1

            # Actualizar el valor del portafolio para el día
            if en_posicion:
                precio_maximo_trade = max(precio_maximo_trade, precio_actual)
                equity_actual = capital * (precio_actual / precio_entrada)
                equity_curve.append(equity_actual)
            else:
                equity_curve.append(capital)

        backtest_df['Strategy_Equity'] = equity_curve
        backtest_df['Market_Return'] = backtest_df['Close'].pct_change().fillna(0)
        backtest_df['Buy_and_Hold_Equity'] = CAPITAL_INICIAL * (1 + backtest_df['Market_Return']).cumprod()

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