"""
BZ Alpha - Backtester
Módulo crítico para Walk-Forward Analysis y Backtesting.
Incluye correcciones críticas para Look-Ahead Bias y simulación realista.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from typing import Optional, Tuple
import os

from typing import Dict
from src.config import TRAIN_WINDOW_SIZE, TEST_WINDOW_SIZE, COSTOS_TRANSACCION, MODELO_A_USAR
from src.model_trainer import entrenar_modelo_ventana, entrenar_modelo_xgboost, predecir_ventana


def ejecutar_walk_forward_analysis(datos_completos: pd.DataFrame, 
                                   params_optimizados: Optional[Dict] = None) -> Optional[pd.Series]:
    """
    Ejecuta Walk-Forward Analysis para generar predicciones out-of-sample.
    
    Args:
        datos_completos: DataFrame con todas las características y target
        params_optimizados: Diccionario con hiperparámetros optimizados (opcional)
    
    Returns:
        Serie consolidada con todas las predicciones out-of-sample
    """
    try:
        print("[WFA] Iniciando Walk-Forward Analysis...")
        print(f"[WFA] Modelo seleccionado: {MODELO_A_USAR}")
        
        # Lista para almacenar todas las predicciones
        todas_predicciones = []
        
        # Obtener fechas disponibles
        fechas = datos_completos.index
        fecha_inicio = fechas[0]
        fecha_fin = fechas[-1]
        
        print(f"[WFA] Período total: {fecha_inicio.date()} a {fecha_fin.date()}")
        print(f"[WFA] Ventana entrenamiento: {TRAIN_WINDOW_SIZE} días")
        print(f"[WFA] Ventana prueba: {TEST_WINDOW_SIZE} días")
        
        # Calcular fecha de inicio para Walk-Forward (necesitamos datos suficientes para entrenar)
        fecha_inicio_wfa = fecha_inicio + timedelta(days=TRAIN_WINDOW_SIZE)
        
        ventana_actual = 1
        fecha_actual = fecha_inicio_wfa
        
        while fecha_actual <= fecha_fin - timedelta(days=TEST_WINDOW_SIZE):
            print(f"\n[WFA] === VENTANA {ventana_actual} ===")
            
            # Definir período de entrenamiento
            fecha_fin_train = fecha_actual
            fecha_inicio_train = fecha_fin_train - timedelta(days=TRAIN_WINDOW_SIZE)
            
            # Definir período de prueba
            fecha_inicio_test = fecha_actual + timedelta(days=1)
            fecha_fin_test = fecha_inicio_test + timedelta(days=TEST_WINDOW_SIZE - 1)
            
            # Asegurar que no excedemos los datos disponibles
            if fecha_fin_test > fecha_fin:
                fecha_fin_test = fecha_fin
            
            print(f"[WFA] Entrenamiento: {fecha_inicio_train.date()} a {fecha_fin_train.date()}")
            print(f"[WFA] Prueba: {fecha_inicio_test.date()} a {fecha_fin_test.date()}")
            
            # Entrenar modelo para esta ventana según configuración
            if MODELO_A_USAR == 'XGBoost':
                modelo = entrenar_modelo_xgboost(
                    datos_completos, 
                    fecha_inicio_train.strftime('%Y-%m-%d'),
                    fecha_fin_train.strftime('%Y-%m-%d'),
                    params_optimizados
                )
            else:  # RandomForest
                modelo = entrenar_modelo_ventana(
                    datos_completos, 
                    fecha_inicio_train.strftime('%Y-%m-%d'),
                    fecha_fin_train.strftime('%Y-%m-%d'),
                    params_optimizados
                )
            
            if modelo is None:
                print(f"[WFA] Error entrenando modelo en ventana {ventana_actual}")
                fecha_actual += timedelta(days=TEST_WINDOW_SIZE)
                ventana_actual += 1
                continue
            
            # Generar predicciones para el período de prueba
            predicciones_ventana = predecir_ventana(
                modelo,
                datos_completos,
                fecha_inicio_test.strftime('%Y-%m-%d'),
                fecha_fin_test.strftime('%Y-%m-%d')
            )
            
            if predicciones_ventana is not None and len(predicciones_ventana) > 0:
                todas_predicciones.append(predicciones_ventana)
                print(f"[WFA] Predicciones generadas: {len(predicciones_ventana)}")
            else:
                print(f"[WFA] No se generaron predicciones para ventana {ventana_actual}")
            
            # Avanzar a la siguiente ventana
            fecha_actual += timedelta(days=TEST_WINDOW_SIZE)
            ventana_actual += 1
        
        # Consolidar todas las predicciones
        if not todas_predicciones:
            print("[WFA] No se generaron predicciones")
            return None
        
        predicciones_consolidadas = pd.concat(todas_predicciones)
        predicciones_consolidadas = predicciones_consolidadas.sort_index()
        
        print(f"\n[WFA] Walk-Forward Analysis completado")
        print(f"[WFA] Total predicciones out-of-sample: {len(predicciones_consolidadas)}")
        print(f"[WFA] Período predicciones: {predicciones_consolidadas.index[0].date()} a {predicciones_consolidadas.index[-1].date()}")
        
        return predicciones_consolidadas
        
    except Exception as e:
        print(f"[ERROR] Error en Walk-Forward Analysis: {str(e)}")
        return None
        

def ejecutar_backtesting(datos_completos: pd.DataFrame, predicciones: pd.Series, ticker: str) -> Tuple[float, float]:
    """
    Ejecuta backtesting con las predicciones out-of-sample.
    
    ESTRATEGIA LONG-ONLY:
    - Predicción = 1: Posición LARGA (invertido)
    - Predicción = 0: CASH (sin posición, retorno 0)
    
    CORRECCIÓN CRÍTICA #2: Corrige el Look-Ahead Bias aplicando .shift(1) a las predicciones.
    CORRECCIÓN CRÍTICA #3: Simulación realista sin .clip() artificial.
    
    Args:
        datos_completos: DataFrame con datos completos
        predicciones: Serie con predicciones out-of-sample (0 o 1)
        ticker: Símbolo del activo
    
    Returns:
        Tupla con (rendimiento_bz_alpha, rendimiento_buy_hold)
    """
    try:
        print("\n[BACKTEST] Iniciando backtesting...")
        print(f"[BACKTEST] Estrategia: Long-Only (Binaria)")
        
        # Alinear datos y predicciones
        datos_backtest = datos_completos.loc[predicciones.index].copy()
        
        # CORRECCIÓN CRÍTICA #2: Aplicar shift(1) para evitar Look-Ahead Bias
        # Las predicciones del día anterior determinan la posición de hoy
        predicciones_shifted = predicciones.shift(1)
        
        # Eliminar el primer día (no tiene predicción del día anterior)
        datos_backtest = datos_backtest.iloc[1:]
        predicciones_shifted = predicciones_shifted.iloc[1:]
        
        print(f"[BACKTEST] Período de backtesting: {datos_backtest.index[0].date()} a {datos_backtest.index[-1].date()}")
        print(f"[BACKTEST] Días de trading: {len(datos_backtest)}")
        
        # Calcular retornos diarios
        retornos_diarios = datos_backtest['Close'].pct_change().fillna(0)
        
        # CORRECCIÓN CRÍTICA #3: Simulación realista de crecimiento de capital
        capital_inicial = 10000  # $10,000 inicial
        capital_bz_alpha = capital_inicial
        capital_buy_hold = capital_inicial
        
        # Listas para tracking del capital
        historial_capital_bz = [capital_inicial]
        historial_capital_bh = [capital_inicial]
        
        # Simular trading día a día
        for i, fecha in enumerate(datos_backtest.index):
            retorno_dia = retornos_diarios.loc[fecha]
            prediccion = predicciones_shifted.loc[fecha]
            
            # ESTRATEGIA LONG-ONLY: solo comprar si predicción es 1 (alcista)
            if prediccion == 1:
                # Aplicar retorno menos costos de transacción
                retorno_neto = retorno_dia - COSTOS_TRANSACCION
                capital_bz_alpha *= (1 + retorno_neto)
            else:
                # No hacer nada (mantener efectivo), no hay retorno
                pass
            
            # Estrategia Buy & Hold: siempre invertido
            retorno_bh_neto = retorno_dia - (COSTOS_TRANSACCION if i == 0 else 0)  # Solo costo inicial
            capital_buy_hold *= (1 + retorno_bh_neto)
            
            historial_capital_bz.append(capital_bz_alpha)
            historial_capital_bh.append(capital_buy_hold)
        
        # Calcular rendimientos totales
        rendimiento_bz_alpha = ((capital_bz_alpha - capital_inicial) / capital_inicial) * 100
        rendimiento_buy_hold = ((capital_buy_hold - capital_inicial) / capital_inicial) * 100
        
        print(f"\n[BACKTEST] === RESULTADOS FINALES ===")
        print(f"[BACKTEST] Capital inicial: ${capital_inicial:,.2f}")
        print(f"[BACKTEST] Capital final BZ Alpha: ${capital_bz_alpha:,.2f}")
        print(f"[BACKTEST] Capital final Buy & Hold: ${capital_buy_hold:,.2f}")
        print(f"[BACKTEST] Rendimiento BZ Alpha: {rendimiento_bz_alpha:.2f}%")
        print(f"[BACKTEST] Rendimiento Buy & Hold: {rendimiento_buy_hold:.2f}%")
        
        # Crear visualización
        crear_grafico_backtest(datos_backtest, historial_capital_bz[1:], historial_capital_bh[1:], 
                              predicciones_shifted, ticker)
        
        return rendimiento_bz_alpha, rendimiento_buy_hold
        
    except Exception as e:
        print(f"[ERROR] Error en backtesting: {str(e)}")
        return 0.0, 0.0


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
        
        print(f"[CHART] Gráfico guardado: {filename}")
        
    except Exception as e:
        print(f"[ERROR] Error creando gráfico: {str(e)}")