"""
BZ Alpha - Entrenador de Modelos
Módulo para entrenar modelos de machine learning.
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from typing import Optional, Tuple
from src.config import FEATURES, TARGET


def entrenar_modelo_ventana(datos: pd.DataFrame, fecha_inicio_train: str, fecha_fin_train: str) -> Optional[RandomForestClassifier]:
    """
    Entrena un RandomForestClassifier usando los FEATURES definidos en config.py.
    
    Args:
        datos: DataFrame con características y target
        fecha_inicio_train: Fecha de inicio del período de entrenamiento
        fecha_fin_train: Fecha de fin del período de entrenamiento
    
    Returns:
        Modelo entrenado o None si hay error
    """
    try:
        # Filtrar datos para el período de entrenamiento
        datos_train = datos.loc[fecha_inicio_train:fecha_fin_train].copy()
        
        if len(datos_train) < 50:  # Mínimo de datos para entrenar
            print(f"[WARNING] Pocos datos para entrenar: {len(datos_train)} registros")
            return None
        
        # Preparar características y target
        X_train = datos_train[FEATURES].copy()
        y_train = datos_train[TARGET].copy()
        
        # Verificar que no hay valores nulos
        if X_train.isnull().any().any() or y_train.isnull().any():
            print("[WARNING] Valores nulos detectados, eliminando...")
            mask = ~(X_train.isnull().any(axis=1) | y_train.isnull())
            X_train = X_train[mask]
            y_train = y_train[mask]
        
        if len(X_train) == 0:
            print("[ERROR] No hay datos válidos para entrenar")
            return None
        
        # Crear y entrenar el modelo
        modelo = RandomForestClassifier(
            n_estimators=100,
            max_depth=8,
            min_samples_split=10,
            min_samples_leaf=5,
            random_state=42,
            n_jobs=-1,
            class_weight='balanced'
        )
        
        modelo.fit(X_train, y_train)
        
        # Calcular accuracy en el conjunto de entrenamiento
        y_pred_train = modelo.predict(X_train)
        accuracy_train = accuracy_score(y_train, y_pred_train)
        
        print(f"[MODEL] Modelo entrenado con {len(X_train)} muestras")
        print(f"[MODEL] Accuracy en entrenamiento: {accuracy_train:.4f}")
        
        return modelo
        
    except Exception as e:
        print(f"[ERROR] Error entrenando modelo: {str(e)}")
        return None


def predecir_ventana(modelo: RandomForestClassifier, datos: pd.DataFrame, 
                    fecha_inicio_test: str, fecha_fin_test: str) -> Optional[pd.Series]:
    """
    Realiza predicciones para un período específico.
    
    Args:
        modelo: Modelo entrenado
        datos: DataFrame con características
        fecha_inicio_test: Fecha de inicio del período de prueba
        fecha_fin_test: Fecha de fin del período de prueba
    
    Returns:
        Serie con predicciones o None si hay error
    """
    try:
        # Filtrar datos para el período de prueba
        datos_test = datos.loc[fecha_inicio_test:fecha_fin_test].copy()
        
        if len(datos_test) == 0:
            print(f"[WARNING] No hay datos para el período {fecha_inicio_test} a {fecha_fin_test}")
            return None
        
        # Preparar características
        X_test = datos_test[FEATURES].copy()
        
        # Verificar que no hay valores nulos
        if X_test.isnull().any().any():
            print("[WARNING] Valores nulos en datos de prueba, rellenando con 0")
            X_test = X_test.fillna(0)
        
        # Realizar predicciones
        predicciones = modelo.predict(X_test)
        
        # Crear serie con las predicciones
        serie_predicciones = pd.Series(predicciones, index=datos_test.index, name='Prediccion')
        
        print(f"[PREDICT] Predicciones generadas: {len(serie_predicciones)} registros")
        
        return serie_predicciones
        
    except Exception as e:
        print(f"[ERROR] Error realizando predicciones: {str(e)}")
        return None