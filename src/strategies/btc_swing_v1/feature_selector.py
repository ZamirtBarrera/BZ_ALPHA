"""
BZ Alpha - Feature Selector (Smart Feature Selection)
Módulo para seleccionar automáticamente las mejores características usando RFE.

Este módulo implementa selección inteligente de features basada en importancia
de características. Utiliza un modelo base ligero (XGBoost o RandomForest) para
entrenar rápidamente y extraer las feature_importances_, luego selecciona las
n_features más importantes para evitar overfitting y la maldición de la dimensionalidad.
"""

import pandas as pd
import numpy as np
from typing import List, Optional, Tuple
import xgboost as xgb
from sklearn.ensemble import RandomForestClassifier
from src.core.logger_config import get_logger

# Obtener logger configurado
logger = get_logger()


class FeatureSelector:
    """
    Selector inteligente de características usando importancia de features.
    
    Utiliza un modelo base ligero para entrenar rápidamente y extraer las
    feature_importances_, luego selecciona las n_features más importantes.
    Esto ayuda a filtrar el ruido y evitar overfitting cuando hay muchas
    características disponibles.
    
    Método:
    1. Entrena un modelo base ligero con todas las características
    2. Extrae feature_importances_ del modelo
    3. Selecciona las n_features con mayor importancia
    4. Retorna la lista de nombres de las columnas seleccionadas
    5. Guarda un reporte/log indicando qué features fueron seleccionadas
    """
    
    def __init__(
        self,
        model_type: str = 'xgboost',
        n_estimators: int = 50,
        max_depth: int = 4,
        random_state: int = 42
    ):
        """
        Inicializa el FeatureSelector.
        
        Args:
            model_type: Tipo de modelo a usar ('xgboost' o 'random_forest'). 
                       Default: 'xgboost'
            n_estimators: Número de estimadores para el modelo base (ligero).
                         Default: 50
            max_depth: Profundidad máxima del árbol. Default: 4
            random_state: Semilla para reproducibilidad. Default: 42
        """
        self.model_type = model_type.lower()
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.random_state = random_state
        self.logger = logger
        
        # Validar tipo de modelo
        if self.model_type not in ['xgboost', 'random_forest']:
            self.logger.warning(
                f"[FEATURE_SELECTOR] Modelo '{model_type}' no reconocido. "
                f"Usando 'xgboost' por defecto."
            )
            self.model_type = 'xgboost'
    
    def select_best_features(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        n_features: int = 20
    ) -> List[str]:
        """
        Selecciona las mejores características basándose en su importancia.
        
        Entrena un modelo base ligero con todas las características, extrae
        las importancias, y selecciona las n_features con mayor importancia.
        
        Args:
            X_train: DataFrame con características de entrenamiento
            y_train: Serie con etiquetas de entrenamiento
            n_features: Número de características a seleccionar. Default: 20
        
        Returns:
            Lista con los nombres de las columnas seleccionadas, ordenadas
            por importancia descendente.
        """
        # Guardar columnas originales para fallback en caso de error
        original_features = list(X_train.columns)
        
        try:
            self.logger.info("\n" + "=" * 70)
            self.logger.info("[FEATURE_SELECTOR] INICIANDO SELECCIÓN DE FEATURES")
            self.logger.info("=" * 70)
            self.logger.info(f"[FEATURE_SELECTOR] Total de características disponibles: {len(X_train.columns)}")
            self.logger.info(f"[FEATURE_SELECTOR] Objetivo: Seleccionar las mejores {n_features} características")
            self.logger.info(f"[FEATURE_SELECTOR] Modelo base: {self.model_type.upper()}")
            
            # Verificar que hay suficientes características
            if len(X_train.columns) <= n_features:
                self.logger.warning(
                    f"[FEATURE_SELECTOR] Solo hay {len(X_train.columns)} características disponibles, "
                    f"menos que las {n_features} solicitadas. Retornando todas las características."
                )
                return original_features
            
            # Verificar que no hay valores nulos
            if X_train.isnull().any().any() or y_train.isnull().any():
                self.logger.warning("[FEATURE_SELECTOR] Valores nulos detectados, eliminando...")
                mask = ~(X_train.isnull().any(axis=1) | y_train.isnull())
                X_train = X_train[mask].copy()
                y_train = y_train[mask].copy()
            
            if len(X_train) == 0:
                self.logger.error("[FEATURE_SELECTOR] No hay datos válidos para selección")
                return original_features
            
            # Crear y entrenar modelo base ligero
            self.logger.info("[FEATURE_SELECTOR] Entrenando modelo base ligero...")
            
            if self.model_type == 'xgboost':
                modelo_base = xgb.XGBClassifier(
                    n_estimators=self.n_estimators,
                    max_depth=self.max_depth,
                    learning_rate=0.1,
                    objective='multi:softmax',
                    num_class=3,
                    eval_metric='mlogloss',
                    random_state=self.random_state,
                    n_jobs=-1,
                    verbosity=0  # Reducir output
                )
            else:  # random_forest
                modelo_base = RandomForestClassifier(
                    n_estimators=self.n_estimators,
                    max_depth=self.max_depth,
                    random_state=self.random_state,
                    n_jobs=-1,
                    class_weight='balanced'
                )
            
            # Entrenar modelo base
            modelo_base.fit(X_train, y_train)
            self.logger.info("[FEATURE_SELECTOR] Modelo base entrenado exitosamente")
            
            # Extraer importancias
            importances = modelo_base.feature_importances_
            
            # Crear DataFrame con características e importancias
            df_importancia = pd.DataFrame({
                'feature': X_train.columns,
                'importancia': importances
            })
            
            # Ordenar por importancia descendente
            df_importancia = df_importancia.sort_values('importancia', ascending=False)
            df_importancia = df_importancia.reset_index(drop=True)
            
            # Seleccionar las n_features más importantes
            selected_features = df_importancia.head(n_features)['feature'].tolist()
            
            # Generar reporte
            self._generar_reporte(df_importancia, selected_features, n_features)
            
            self.logger.info("=" * 70)
            self.logger.info("[FEATURE_SELECTOR] SELECCIÓN COMPLETADA")
            self.logger.info("=" * 70)
            
            return selected_features
            
        except Exception as e:
            self.logger.error(f"[FEATURE_SELECTOR] Error en selección de features: {str(e)}")
            import traceback
            self.logger.error(traceback.format_exc())
            # En caso de error, retornar todas las características originales
            self.logger.warning("[FEATURE_SELECTOR] Retornando todas las características originales como fallback")
            return original_features
    
    def _generar_reporte(
        self,
        df_importancia: pd.DataFrame,
        selected_features: List[str],
        n_features: int
    ) -> None:
        """
        Genera un reporte detallado de la selección de features.
        
        Args:
            df_importancia: DataFrame con todas las características y sus importancias
            selected_features: Lista con las características seleccionadas
            n_features: Número de características seleccionadas
        """
        try:
            self.logger.info("\n[FEATURE_SELECTOR] 📊 REPORTE DE SELECCIÓN DE FEATURES")
            self.logger.info("-" * 70)
            
            # Características seleccionadas
            self.logger.info(f"[FEATURE_SELECTOR] ✅ Características SELECCIONADAS ({len(selected_features)}):")
            df_selected = df_importancia[df_importancia['feature'].isin(selected_features)].copy()
            for idx, row in df_selected.iterrows():
                importancia_pct = (row['importancia'] / df_importancia['importancia'].sum()) * 100
                self.logger.info(
                    f"    {idx + 1:2d}. {row['feature']:25s} | "
                    f"Importancia: {row['importancia']:.6f} ({importancia_pct:.2f}%)"
                )
            
            # Características rechazadas (top 5 no seleccionadas, si existen)
            total_features = len(df_importancia)
            if total_features > n_features:
                rejected_count = total_features - n_features
                self.logger.info(f"\n[FEATURE_SELECTOR] ❌ Características RECHAZADAS ({rejected_count}):")
                df_rejected = df_importancia[~df_importancia['feature'].isin(selected_features)].copy()
                
                # Mostrar solo las top 5 rechazadas más importantes
                top_rejected = df_rejected.head(min(5, len(df_rejected)))
                for idx, row in top_rejected.iterrows():
                    importancia_pct = (row['importancia'] / df_importancia['importancia'].sum()) * 100
                    self.logger.info(
                        f"    - {row['feature']:25s} | "
                        f"Importancia: {row['importancia']:.6f} ({importancia_pct:.2f}%)"
                    )
                
                if len(df_rejected) > 5:
                    self.logger.info(f"    ... y {len(df_rejected) - 5} características más")
            
            # Estadísticas
            importancia_selected = df_selected['importancia'].sum()
            importancia_total = df_importancia['importancia'].sum()
            importancia_pct = (importancia_selected / importancia_total) * 100
            
            self.logger.info("\n[FEATURE_SELECTOR] 📈 ESTADÍSTICAS:")
            self.logger.info(f"    - Importancia acumulada seleccionada: {importancia_selected:.6f}")
            self.logger.info(f"    - Porcentaje de importancia capturado: {importancia_pct:.2f}%")
            self.logger.info(
                f"    - Reducción dimensional: {total_features} → {len(selected_features)} "
                f"({((1 - len(selected_features)/total_features) * 100):.1f}% menos features)"
            )
            
            # Categorización de features seleccionadas
            self._categorizar_features(selected_features)
            
        except Exception as e:
            self.logger.warning(f"[FEATURE_SELECTOR] Error generando reporte: {str(e)}")
    
    def _categorizar_features(self, selected_features: List[str]) -> None:
        """
        Categoriza las features seleccionadas por tipo (Tendencia, Momentum, Volatilidad, Volumen).
        
        Args:
            selected_features: Lista con los nombres de las características seleccionadas
        """
        try:
            categorias = {
                'TENDENCIA': ['SMA_', 'EMA_', 'ICH_', 'Dist_'],
                'MOMENTUM': ['RSI', 'ADX', 'MACD', 'STOCH', 'ROC', 'WILLR', 'CCI'],
                'VOLATILIDAD': ['BB', 'ATR', 'KC_', 'DC_', 'Volatility', 'Return'],
                'VOLUMEN': ['OBV', 'MFI', 'CMF', 'EOM', 'VI_', 'Vol_Trend']
            }
            
            features_por_categoria = {cat: [] for cat in categorias.keys()}
            features_otras = []
            
            for feature in selected_features:
                categorizada = False
                for categoria, prefixes in categorias.items():
                    if any(feature.startswith(prefix) or prefix in feature for prefix in prefixes):
                        features_por_categoria[categoria].append(feature)
                        categorizada = True
                        break
                
                if not categorizada:
                    features_otras.append(feature)
            
            self.logger.info("\n[FEATURE_SELECTOR] 📋 CATEGORIZACIÓN DE FEATURES SELECCIONADAS:")
            for categoria, features in features_por_categoria.items():
                if features:
                    self.logger.info(f"    - {categoria}: {len(features)} features")
                    for feat in features:
                        self.logger.info(f"        • {feat}")
            
            if features_otras:
                self.logger.info(f"    - OTRAS: {len(features_otras)} features")
                for feat in features_otras:
                    self.logger.info(f"        • {feat}")
                    
        except Exception as e:
            self.logger.warning(f"[FEATURE_SELECTOR] Error categorizando features: {str(e)}")
