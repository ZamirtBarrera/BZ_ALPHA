from typing import Dict, List, Optional, Tuple

import pandas as pd

from src.core.logger_config import get_logger


def _obtener_backtester(strategy_modules):
    if isinstance(strategy_modules, dict):
        return strategy_modules.get("backtester")
    if not strategy_modules:
        return None
    return strategy_modules[2]


def ejecutar_paso_5(
    datos_completos: pd.DataFrame,
    predicciones_consolidadas: pd.DataFrame,
    asset_config,
    strategy_modules,
    params_optimizados: Optional[Dict] = None
) -> Tuple[pd.DataFrame, List[Dict], Dict, Dict, Dict, Dict]:
    """
    PASO 4: OPTIMIZACIÓN DE TRAILING STOP LOSS Y ANÁLISIS COMPARATIVO

    Returns:
        Tupla con:
            - DataFrame con los resultados comparativos.
            - Lista de diccionarios con métricas por TSL.
            - Diccionario del mejor rendimiento.
            - Diccionario del mejor Sharpe.
            - Diccionario del menor drawdown.
            - Diccionario del score compuesto óptimo.
    """
    logger = get_logger()
    backtester = _obtener_backtester(strategy_modules)

    logger.info("\n" + "=" * 60)
    logger.info("[STEP 4] OPTIMIZACIÓN DE TRAILING STOP LOSS")
    logger.info("=" * 60)

    tsl_a_probar = [0.05, 0.10, 0.15, 0.20]
    resultados_tsl: List[Dict] = []

    logger.info(f"[TSL OPTIM] Probando {len(tsl_a_probar)} valores diferentes de TSL...")
    logger.info(f"[TSL OPTIM] Valores a probar: {[f'{tsl:.0%}' for tsl in tsl_a_probar]}")

    for idx, tsl in enumerate(tsl_a_probar, 1):
        logger.info("\n" + "=" * 60)
        logger.info(f"[TSL OPTIM] PRUEBA {idx}/{len(tsl_a_probar)}: TSL = {tsl:.0%}")
        logger.info("=" * 60)

        rendimiento_bz_alpha, rendimiento_buy_hold, metricas_bz = backtester.ejecutar_backtesting(
            datos_completos=datos_completos,
            predicciones=predicciones_consolidadas,
            ticker=asset_config.TICKER,
            tsl_valor=tsl,
            asset_config=asset_config,
            params_optimizados=params_optimizados
        )

        resultados_tsl.append({
            'TSL': f'{tsl:.0%}',
            'TSL_decimal': tsl,
            'Rendimiento_Total': rendimiento_bz_alpha,
            'Sharpe_Ratio': metricas_bz.get('sharpe_ratio', 0.0),
            'Max_Drawdown': metricas_bz.get('max_drawdown', 0.0),
            'Volatilidad': metricas_bz.get('volatilidad', 0.0),
            'Rendimiento_Buy_Hold': rendimiento_buy_hold
        })

        logger.info(f"[TSL OPTIM] TSL {tsl:.0%} completado: Rendimiento = {rendimiento_bz_alpha:.2f}%")

    logger.info("\n" + "=" * 80)
    logger.info("*** ANÁLISIS COMPARATIVO DE TRAILING STOP LOSS ***")
    logger.info("=" * 80)

    df_resultados = pd.DataFrame(resultados_tsl)
    logger.info("\n📊 TABLA COMPARATIVA DE RESULTADOS:\n")
    logger.info("\n" + df_resultados.to_string(index=False))

    mejor_rendimiento = df_resultados.loc[df_resultados['Rendimiento_Total'].idxmax()]
    mejor_sharpe = df_resultados.loc[df_resultados['Sharpe_Ratio'].idxmax()]
    menor_drawdown = df_resultados.loc[df_resultados['Max_Drawdown'].idxmax()]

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

    logger.info("\n" + "=" * 80)
    logger.info("💡 RECOMENDACIÓN PROFESIONAL:")
    logger.info("=" * 80)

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

    return (
        df_resultados,
        resultados_tsl,
        mejor_rendimiento.to_dict(),
        mejor_sharpe.to_dict(),
        menor_drawdown.to_dict(),
        mejor_compuesto.to_dict()
    )

