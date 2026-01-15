# REPORTE FINAL - PRUEBAS DE LABORATORIO
## Candidatos Cripto para Portafolio BZ Alpha

**Fecha:** 2026-01-14  
**Objetivo:** Evaluar 3 nuevos candidatos cripto para alcanzar 20 activos estables

---

## CANDIDATOS PROBADOS

1. **LTC-USD** (Litecoin) - Alta compatibilidad API esperada
2. **UNI-USD** (Uniswap) - DeFi Bluechip
3. **AAVE-USD** (Aave) - DeFi Lending

---

## RESULTADOS DETALLADOS

### 1. LTC-USD (Litecoin)

**Compatibilidad API:**
- ❌ **FALLO**: No se descargaron datos correctamente
- Error: yfinance no pudo obtener datos para el rango solicitado (2017-01-01 a 2026-01-14)
- Intentos: 2 (primera ejecución falló, segunda ejecución reportó éxito pero no guardó modelo)

**Métricas:**
- Profit Factor: N/A
- Win Rate: N/A
- Rendimiento: N/A
- Sharpe Ratio: N/A

**Estado:** ❌ **DESCARTADO** - Error técnico de compatibilidad API

---

### 2. UNI-USD (Uniswap)

**Compatibilidad API:**
- ✅ **OK**: Datos descargados correctamente
- Período: 2020-09-01 a 2025-04-17 (1690 registros)
- Nota: Datos locales desactualizados (272 días), pero suficientes para backtesting

**Métricas:**
- ✅ **Profit Factor: 1.06** (NO cumple criterio > 1.5)
- 📉 Win Rate: 29.35%
- 📉 Rendimiento Total: -11.49%
- 📉 Max Drawdown: -45.48%
- 📊 Sharpe Ratio: 0.170
- 📊 Total Operaciones: 92
- 📊 Operaciones Ganadoras: 27 (29.3%)
- 📊 Operaciones Perdedoras: 65 (70.7%)

**Análisis:**
- El modelo se entrenó exitosamente
- Profit Factor ligeramente positivo (1.06) pero por debajo del umbral objetivo (1.5)
- Rendimiento negativo en el período de prueba
- Win Rate bajo (29.35%)

**Estado:** ⚠️ **NO CUMPLE** - Profit Factor < 1.5

---

### 3. AAVE-USD (Aave)

**Compatibilidad API:**
- ❌ **FALLO**: No se descargaron datos correctamente
- Error: yfinance no pudo obtener datos para el rango solicitado (2020-10-01 a 2026-01-14)
- Modelo no se guardó debido a falta de datos

**Métricas:**
- Profit Factor: N/A
- Win Rate: N/A
- Rendimiento: N/A
- Sharpe Ratio: N/A

**Estado:** ❌ **DESCARTADO** - Error técnico de compatibilidad API

---

## RESUMEN EJECUTIVO

| Activo | Compatibilidad API | Profit Factor | Cumple Criterio | Estado |
|--------|-------------------|---------------|----------------|--------|
| LTC-USD | ❌ FALLO | N/A | ❌ | DESCARTADO |
| UNI-USD | ✅ OK | 1.06 | ❌ | NO CUMPLE |
| AAVE-USD | ❌ FALLO | N/A | ❌ | DESCARTADO |

---

## CONCLUSIONES

### ❌ Resultado General: **NINGÚN CANDIDATO CUMPLE**

1. **LTC-USD y AAVE-USD:**
   - Fallos técnicos en la descarga de datos
   - Problemas de compatibilidad con yfinance
   - **Recomendación:** Descarte inmediato (similar a ADA/BNB)

2. **UNI-USD:**
   - Compatibilidad API funcional ✅
   - Modelo entrenado exitosamente ✅
   - **PERO:** Profit Factor (1.06) < 1.5 ❌
   - Rendimiento negativo en período de prueba ❌
   - **Recomendación:** No incluir en portafolio (no cumple criterio de rentabilidad)

---

## RECOMENDACIONES

1. **Buscar nuevos candidatos cripto** que:
   - Tengan alta compatibilidad con yfinance
   - Tengan suficiente historial de datos (mínimo 2-3 años)
   - Potencial de Profit Factor > 1.5

2. **Candidatos alternativos a considerar:**
   - MATIC-USD (Polygon)
   - AVAX-USD (Avalanche)
   - ATOM-USD (Cosmos)
   - ALGO-USD (Algorand)

3. **Verificar compatibilidad API** antes de entrenar modelos completos

---

## ARCHIVOS GENERADOS

- Configuraciones creadas:
  - `src/config/assets/ltc_usd.py`
  - `src/config/assets/uni_usd.py`
  - `src/config/assets/aave_usd.py`

- Modelos entrenados:
  - `models/bz_alpha_model_uni_usd.joblib` ✅

- Reportes:
  - `reports/LAB_PERFORMANCE_SUMMARY.csv`
  - `reports/trade_log_UNI-USD.csv`

---

**Generado por:** Lead Quant Researcher  
**Sistema:** BZ Alpha - Laboratorio de Pruebas
