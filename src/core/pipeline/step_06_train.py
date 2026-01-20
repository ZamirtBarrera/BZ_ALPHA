from datetime import datetime
from typing import Dict, Optional, Tuple

import pandas as pd

from src.core.logger_config import get_logger


def _obtener_modulo(strategy_modules, clave: str):
    if isinstance(strategy_modules, dict):
        return strategy_modules.get(clave)
    mapping = {
        "model_trainer": 1,
    }
    idx = mapping.get(clave)
    if idx is None or idx >= len(strategy_modules):
        return None
    return strategy_modules[idx]


def ejecutar_paso_6(
    datos_completos: pd.DataFrame,
    best_params: Optional[Dict],
    strategy_modules,
    asset_config,
    asset_name: str,
    strategy_name: str,
    mejor_rendimiento: Dict,
    mejor_sharpe: Dict,
    mejor_compuesto: Dict
) -> Tuple[Optional[object], Optional[str], Optional[Dict]]:
    """
    PASO 6: ENTRENAR Y GUARDAR MODELO FINAL PARA PRODUCCIÓN

    Returns:
        Tuple con el modelo final, la ruta del archivo guardado y la metadata.
    """
    logger = get_logger()
    model_trainer = _obtener_modulo(strategy_modules, "model_trainer")

    logger.info("\n" + "=" * 80)
    logger.info("[STEP 6] ENTRENAMIENTO DE MODELO FINAL PARA PRODUCCIÓN")
    logger.info("=" * 80)

    logger.info("[MODEL] Entrenando modelo final con TODOS los datos disponibles...")
    logger.info(f"[MODEL] Tipo de modelo: {asset_config.MODELO_A_USAR}")

    fecha_inicio_final = datos_completos.index[0]
    fecha_fin_final = datos_completos.index[-1]

    logger.info(f"[MODEL] Período de entrenamiento: {fecha_inicio_final.date()} a {fecha_fin_final.date()}")
    logger.info(f"[MODEL] Total de registros: {len(datos_completos)}")

    # Detectar si existe MODEL_PARAMS en la configuración del activo (inyección de dependencias)
    model_params = getattr(asset_config, 'MODEL_PARAMS', None)

    umbral_long = 0.5  # Default
    selected_features = asset_config.FEATURES  # Por defecto usar todas las features (para RandomForest)
    if asset_config.MODELO_A_USAR == 'XGBoost':
        # Preparar conjunto de validación (últimos 30 días del entrenamiento)
        from datetime import timedelta
        fecha_inicio_val = fecha_fin_final - timedelta(days=30)
        
        resultado = model_trainer.entrenar_modelo_xgboost(
            datos=datos_completos,
            fecha_inicio_train=fecha_inicio_final.strftime('%Y-%m-%d'),
            fecha_fin_train=fecha_fin_final.strftime('%Y-%m-%d'),
            params_optimizados=best_params,
            features=asset_config.FEATURES,
            target=asset_config.TARGET,
            custom_params=model_params,
            use_asymmetric_loss=True,
            fecha_inicio_val=fecha_inicio_val.strftime('%Y-%m-%d'),
            fecha_fin_val=fecha_fin_final.strftime('%Y-%m-%d')
        )
        if resultado is not None:
            modelo_final, umbral_long, selected_features = resultado
        else:
            modelo_final = None
            selected_features = asset_config.FEATURES  # Fallback a features originales
    else:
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
        return None, None, None

    logger.info("[MODEL] ✅ Modelo final entrenado exitosamente")

    hiperparametros_usados = modelo_final.get_params()
    if asset_config.MODELO_A_USAR == 'XGBoost':
        params_clave = ['n_estimators', 'max_depth', 'learning_rate', 'subsample',
                        'colsample_bytree', 'min_child_weight', 'gamma', 'reg_alpha', 'reg_lambda']
    else:
        params_clave = ['n_estimators', 'max_depth', 'min_samples_split', 'min_samples_leaf', 'max_features']

    hiperparametros_finales = {
        param: hiperparametros_usados.get(param)
        for param in params_clave
        if param in hiperparametros_usados
    }

    logger.info("[METADATA] Hiperparámetros guardados en el modelo:")
    for param, value in hiperparametros_finales.items():
        logger.info(f"[METADATA]    - {param}: {value}")

    metadata = {
        'fecha_entrenamiento': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'ticker': asset_config.TICKER,
        'asset_name': asset_name,
        'strategy_name': strategy_name,
        'modelo_tipo': asset_config.MODELO_A_USAR,
        'periodo_inicio': fecha_inicio_final.strftime('%Y-%m-%d'),
        'periodo_fin': fecha_fin_final.strftime('%Y-%m-%d'),
        'num_registros': len(datos_completos),
        'hiperparametros': hiperparametros_finales,
        'best_params_optuna': best_params,
        'mejor_rendimiento': float(mejor_rendimiento['Rendimiento_Total']),
        'mejor_sharpe': float(mejor_sharpe['Sharpe_Ratio']),
        'tsl_optimo': mejor_compuesto['TSL'],
        'num_features': len(asset_config.FEATURES)
    }
    
    # Agregar umbral optimizado si es XGBoost
    if asset_config.MODELO_A_USAR == 'XGBoost':
        metadata['umbral_long_optimizado'] = float(umbral_long)
        metadata['best_threshold'] = float(umbral_long)  # Clave adicional para compatibilidad con bot en vivo
        metadata['use_asymmetric_loss'] = True
        # Agregar información de features seleccionadas
        if 'selected_features' in locals() and selected_features is not None:
            metadata['selected_features'] = selected_features
            metadata['num_features_originales'] = len(asset_config.FEATURES)
            metadata['num_features_seleccionadas'] = len(selected_features)
            logger.info(f"[METADATA] Features seleccionadas: {len(selected_features)} de {len(asset_config.FEATURES)} originales")
        logger.info(f"[METADATA] Umbral optimizado para clase Long: {umbral_long:.3f}")

    ruta_modelo = f'models/bz_alpha_model_{asset_name}.joblib'
    logger.info(f"[MODEL] Guardando modelo en: {ruta_modelo}")

    # Usar features seleccionadas si están disponibles, sino usar las originales
    features_para_guardar = selected_features if 'selected_features' in locals() and selected_features is not None else asset_config.FEATURES

    model_trainer.guardar_modelo(
        modelo_final,
        ruta_modelo,
        metadata,
        features_para_guardar,  # Guardar las features seleccionadas
        asset_config.TARGET
    )

    logger.info("\n" + "-" * 80)
    logger.info("[VERIFICATION] Verificando integridad del modelo guardado...")
    logger.info("-" * 80)

    # Usar features seleccionadas para validar si están disponibles
    features_para_validar = selected_features if 'selected_features' in locals() and selected_features is not None else asset_config.FEATURES
    modelo_cargado = model_trainer.cargar_modelo(ruta_modelo, features_para_validar)
    if modelo_cargado is not None:
        logger.info("[VERIFICATION] ✅ Modelo cargado y verificado correctamente")
        logger.info("[VERIFICATION] El modelo está listo para ser usado en producción")
        try:
            muestra_test = datos_completos[features_para_validar].tail(5)
            predicciones_test = modelo_cargado.predict(muestra_test)
            logger.info(f"[VERIFICATION] Test de predicción exitoso: {len(predicciones_test)} predicciones generadas")
        except Exception as exc:
            logger.error(f"[VERIFICATION] Error en test de predicción: {str(exc)}")
    else:
        logger.error("[VERIFICATION] ❌ Error al cargar el modelo guardado")

    return modelo_final, ruta_modelo, metadata

