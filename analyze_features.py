"""
BZ Alpha - Feature Importance Analysis
Script para analizar la importancia de características en modelos XGBoost entrenados.

Uso:
    python analyze_features.py --asset xrp_usd
"""

import argparse
import os
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Modo sin interfaz gráfica
import matplotlib.pyplot as plt
from typing import Optional, Dict, Any
import importlib

# Configurar logging básico
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


def cargar_modelo(asset_name: str) -> Optional[Dict[str, Any]]:
    """
    Carga el modelo entrenado desde el archivo .joblib.
    
    Args:
        asset_name: Nombre del activo (ej: 'xrp_usd')
    
    Returns:
        Diccionario con 'modelo', 'features', 'metadata' o None si hay error
    """
    ruta_modelo = f'models/bz_alpha_model_{asset_name}.joblib'
    
    if not os.path.exists(ruta_modelo):
        logger.error(f"❌ El modelo no existe: {ruta_modelo}")
        logger.error(f"   Asegúrate de haber entrenado el modelo primero.")
        return None
    
    try:
        logger.info(f"📦 Cargando modelo desde: {ruta_modelo}")
        modelo_cargado = joblib.load(ruta_modelo)
        
        modelo = modelo_cargado.get('modelo')
        features = modelo_cargado.get('features', [])
        metadata = modelo_cargado.get('metadata', {})
        target = modelo_cargado.get('target', 'Target')
        
        if modelo is None:
            logger.error("❌ El modelo cargado no contiene un modelo válido")
            return None
        
        # Verificar que es XGBoost
        import xgboost as xgb
        if not isinstance(modelo, xgb.XGBClassifier):
            logger.error("❌ Este script solo funciona con modelos XGBoost")
            logger.error(f"   Tipo de modelo encontrado: {type(modelo)}")
            return None
        
        logger.info(f"✅ Modelo cargado exitosamente")
        logger.info(f"   Tipo: XGBoost Classifier")
        logger.info(f"   Features: {len(features)} características")
        logger.info(f"   Target: {target}")
        
        return {
            'modelo': modelo,
            'features': features,
            'metadata': metadata,
            'target': target
        }
        
    except Exception as e:
        logger.error(f"❌ Error cargando modelo: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def obtener_nombres_features(modelo_info: Dict[str, Any]) -> list:
    """
    Obtiene los nombres de las features en el orden correcto.
    
    Prioridad:
    1. feature_names_in_ del modelo (si está disponible)
    2. features guardadas en el modelo
    3. Fallback a índices numéricos
    
    Args:
        modelo_info: Diccionario con información del modelo
    
    Returns:
        Lista de nombres de features
    """
    modelo = modelo_info['modelo']
    features_guardadas = modelo_info['features']
    
    # Intentar obtener feature_names_in_ del modelo XGBoost
    if hasattr(modelo, 'feature_names_in_') and modelo.feature_names_in_ is not None:
        logger.info("📋 Usando feature_names_in_ del modelo")
        return list(modelo.feature_names_in_)
    
    # Si no, usar las features guardadas
    if features_guardadas and len(features_guardadas) > 0:
        logger.info("📋 Usando features guardadas en el modelo")
        return features_guardadas
    
    # Fallback: crear nombres genéricos
    num_features = len(modelo.feature_importances_)
    logger.warning(f"⚠️ No se encontraron nombres de features, usando índices genéricos")
    return [f'Feature_{i}' for i in range(num_features)]


def extraer_importancias(modelo_info: Dict[str, Any]) -> pd.DataFrame:
    """
    Extrae las importancias de características del modelo XGBoost.
    
    Args:
        modelo_info: Diccionario con información del modelo
    
    Returns:
        DataFrame con features y sus importancias, ordenado por importancia descendente
    """
    modelo = modelo_info['modelo']
    feature_names = obtener_nombres_features(modelo_info)
    importances = modelo.feature_importances_
    
    # Verificar que las longitudes coinciden
    if len(feature_names) != len(importances):
        logger.warning(f"⚠️ Desajuste: {len(feature_names)} nombres vs {len(importances)} importancias")
        # Usar el mínimo
        min_len = min(len(feature_names), len(importances))
        feature_names = feature_names[:min_len]
        importances = importances[:min_len]
    
    # Crear DataFrame
    df_importance = pd.DataFrame({
        'feature': feature_names,
        'importance': importances
    })
    
    # Ordenar por importancia descendente
    df_importance = df_importance.sort_values('importance', ascending=False).reset_index(drop=True)
    
    return df_importance


def calcular_poder_predictivo(df_importance: pd.DataFrame) -> Dict[str, float]:
    """
    Calcula el porcentaje de poder predictivo del Top 5 vs el resto.
    
    Args:
        df_importance: DataFrame con features e importancias
    
    Returns:
        Diccionario con porcentajes
    """
    total_importance = df_importance['importance'].sum()
    
    # Top 5
    top_5_importance = df_importance.head(5)['importance'].sum()
    top_5_pct = (top_5_importance / total_importance) * 100 if total_importance > 0 else 0
    
    # Resto
    resto_importance = df_importance.iloc[5:]['importance'].sum()
    resto_pct = (resto_importance / total_importance) * 100 if total_importance > 0 else 0
    
    return {
        'top_5_pct': top_5_pct,
        'resto_pct': resto_pct,
        'top_5_importance': top_5_importance,
        'resto_importance': resto_importance,
        'total_importance': total_importance
    }


def generar_grafico(df_importance: pd.DataFrame, asset_name: str, poder_predictivo: Dict[str, float]) -> str:
    """
    Genera un gráfico de barras horizontal con las importancias de características.
    
    Args:
        df_importance: DataFrame con features e importancias
        asset_name: Nombre del activo
        poder_predictivo: Diccionario con porcentajes de poder predictivo
    
    Returns:
        Ruta del archivo guardado
    """
    # Crear directorio charts/ si no existe
    os.makedirs('charts', exist_ok=True)
    
    # Configurar figura
    fig, ax = plt.subplots(figsize=(14, max(10, len(df_importance) * 0.4)))
    
    # Colores: verde para top, rojo para bottom, azul para el resto
    colors = []
    for i in range(len(df_importance)):
        if i < 10:
            colors.append('#2E86AB')  # Azul para top 10
        elif i >= len(df_importance) - 10:
            colors.append('#A23B72')  # Rojo para bottom 10
        else:
            colors.append('#6C757D')  # Gris para el resto
    
    # Crear gráfico de barras horizontal
    y_pos = np.arange(len(df_importance))
    bars = ax.barh(y_pos, df_importance['importance'], color=colors, alpha=0.8)
    
    # Etiquetas
    ax.set_yticks(y_pos)
    ax.set_yticklabels(df_importance['feature'], fontsize=9)
    ax.set_xlabel('Importancia', fontsize=12, fontweight='bold')
    ax.set_title(
        f'Feature Importance Analysis - {asset_name.upper()}\n'
        f'Top 5: {poder_predictivo["top_5_pct"]:.1f}% | Resto: {poder_predictivo["resto_pct"]:.1f}%',
        fontsize=14,
        fontweight='bold',
        pad=20
    )
    
    # Añadir valores en las barras
    for i, (idx, row) in enumerate(df_importance.iterrows()):
        importance_val = row['importance']
        ax.text(importance_val * 0.01, i, f'{importance_val:.4f}', 
                va='center', fontsize=8, color='black', fontweight='bold')
    
    # Invertir eje Y para mostrar el más importante arriba
    ax.invert_yaxis()
    
    # Grid
    ax.grid(True, alpha=0.3, axis='x')
    
    # Ajustar layout
    plt.tight_layout()
    
    # Guardar
    ruta_grafico = f'charts/feature_importance_{asset_name}.png'
    plt.savefig(ruta_grafico, dpi=300, bbox_inches='tight')
    plt.close()
    
    logger.info(f"📊 Gráfico guardado: {ruta_grafico}")
    
    return ruta_grafico


def imprimir_tabla(df_importance: pd.DataFrame, poder_predictivo: Dict[str, float]) -> None:
    """
    Imprime una tabla de texto con TOP 10 y BOTTOM 10 indicadores.
    
    Args:
        df_importance: DataFrame con features e importancias
        poder_predictivo: Diccionario con porcentajes de poder predictivo
    """
    print("\n" + "=" * 80)
    print("📊 ANÁLISIS DE IMPORTANCIA DE CARACTERÍSTICAS")
    print("=" * 80)
    
    # TOP 10
    print("\n🟢 TOP 10 INDICADORES (Mantener)")
    print("-" * 80)
    print(f"{'Rank':<6} {'Feature':<30} {'Importance':<15} {'% Total':<10}")
    print("-" * 80)
    
    top_10 = df_importance.head(10)
    total_importance = poder_predictivo['total_importance']
    
    for idx, (rank, row) in enumerate(top_10.iterrows(), 1):
        feature = row['feature']
        importance = row['importance']
        pct = (importance / total_importance) * 100 if total_importance > 0 else 0
        
        # Truncar nombre de feature si es muy largo
        if len(feature) > 28:
            feature = feature[:25] + "..."
        
        print(f"{idx:<6} {feature:<30} {importance:<15.6f} {pct:<10.2f}%")
    
    # BOTTOM 10
    print("\n🔴 BOTTOM 10 INDICADORES (Posible Basura)")
    print("-" * 80)
    print(f"{'Rank':<6} {'Feature':<30} {'Importance':<15} {'% Total':<10}")
    print("-" * 80)
    
    bottom_10 = df_importance.tail(10)
    total_features = len(df_importance)
    
    for idx, (rank, row) in enumerate(bottom_10.iterrows(), 1):
        feature = row['feature']
        importance = row['importance']
        pct = (importance / total_importance) * 100 if total_importance > 0 else 0
        rank_actual = total_features - 10 + idx
        
        # Truncar nombre de feature si es muy largo
        if len(feature) > 28:
            feature = feature[:25] + "..."
        
        print(f"{rank_actual:<6} {feature:<30} {importance:<15.6f} {pct:<10.2f}%")
    
    # Resumen de poder predictivo
    print("\n" + "=" * 80)
    print("💡 PODER PREDICTIVO")
    print("=" * 80)
    print(f"Top 5 Features:     {poder_predictivo['top_5_pct']:.2f}% ({poder_predictivo['top_5_importance']:.6f})")
    print(f"Resto ({len(df_importance) - 5} Features): {poder_predictivo['resto_pct']:.2f}% ({poder_predictivo['resto_importance']:.6f})")
    print(f"Total:              {poder_predictivo['total_importance']:.6f}")
    print("=" * 80)
    
    # Recomendaciones
    print("\n💡 RECOMENDACIONES:")
    if poder_predictivo['top_5_pct'] > 70:
        print("   ✅ El Top 5 concentra >70% del poder predictivo. Considera reducir features.")
    elif poder_predictivo['top_5_pct'] > 50:
        print("   ⚠️ El Top 5 concentra >50% del poder predictivo. Revisa features del bottom 10.")
    else:
        print("   ℹ️ El poder predictivo está distribuido. Todas las features aportan valor.")
    
    bottom_5_importance = df_importance.tail(5)['importance'].sum()
    bottom_5_pct = (bottom_5_importance / total_importance) * 100 if total_importance > 0 else 0
    
    if bottom_5_pct < 1:
        print(f"   🗑️ Bottom 5 features aportan <1% ({bottom_5_pct:.2f}%). Considera eliminarlas.")
    
    print()


def main():
    """Función principal del script."""
    parser = argparse.ArgumentParser(
        description='Analiza la importancia de características en modelos XGBoost entrenados'
    )
    parser.add_argument(
        '--asset',
        type=str,
        required=True,
        help='Nombre del activo (ej: xrp_usd)'
    )
    
    args = parser.parse_args()
    asset_name = args.asset
    
    logger.info("=" * 80)
    logger.info("🔍 BZ ALPHA - FEATURE IMPORTANCE ANALYSIS")
    logger.info("=" * 80)
    logger.info(f"Activo: {asset_name}")
    logger.info("=" * 80)
    
    # Paso 1: Cargar modelo
    modelo_info = cargar_modelo(asset_name)
    if modelo_info is None:
        logger.error("❌ No se pudo cargar el modelo. Abortando.")
        sys.exit(1)
    
    # Paso 2: Extraer importancias
    logger.info("\n📊 Extrayendo importancias de características...")
    df_importance = extraer_importancias(modelo_info)
    logger.info(f"✅ {len(df_importance)} características analizadas")
    
    # Paso 3: Calcular poder predictivo
    logger.info("\n💡 Calculando poder predictivo...")
    poder_predictivo = calcular_poder_predictivo(df_importance)
    
    # Paso 4: Generar gráfico
    logger.info("\n📈 Generando gráfico...")
    ruta_grafico = generar_grafico(df_importance, asset_name, poder_predictivo)
    
    # Paso 5: Imprimir tabla
    imprimir_tabla(df_importance, poder_predictivo)
    
    logger.info("=" * 80)
    logger.info("✅ Análisis completado exitosamente")
    logger.info(f"📊 Gráfico: {ruta_grafico}")
    logger.info("=" * 80)


if __name__ == '__main__':
    main()
