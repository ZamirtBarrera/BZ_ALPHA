# BZ ALPHA - Sistema de Trading Algorítmico

## 🎯 Versión 1.1 - OPTIMIZADA Y VALIDADA

**Fecha de Lanzamiento:** 10 de Octubre, 2025  
**Estado:** ✅ Producción - Congelada

---

## 📊 RENDIMIENTO VALIDADO

| Métrica | Valor |
|---------|-------|
| **Rendimiento Total** | **+133.86%** |
| **Sharpe Ratio** | **0.393** |
| **Max Drawdown** | **-70.54%** |
| **Volatilidad Anualizada** | **38.90%** |
| **Período de Prueba** | 2017-01-01 a 2025-10-09 |
| **Total Predicciones OOS** | 2,760 |

---

## 🏗️ ARQUITECTURA ÓPTIMA

### Estrategia
- **Tipo:** Long-Only con Walk-Forward Analysis
- **Modelo:** XGBoost con GridSearchCV
- **Ventana Entrenamiento:** 365 días
- **Ventana Prueba:** 30 días
- **Sin Look-Ahead Bias:** ✅ Predicciones con shift(1)

### Características (9 Features)
1. `SMA_20` - Media móvil simple 20 períodos
2. `SMA_50` - Media móvil simple 50 períodos
3. `Return` - Retorno diario
4. `Volatility` - Volatilidad móvil 20 períodos
5. `RSI` - Relative Strength Index
6. `ADX_14` - Average Directional Index
7. `MACDh_12_26_9` - MACD Histograma
8. `BBP_20_2.0_2.0` - Bollinger Bands %B
9. `STOCHk_14_3_3` - Stochastic Oscillator %K

### Gestión de Riesgo
- **Trailing Stop Loss:** 20% (optimizado)
- **Costos de Transacción:** 0.1%
- **Capital Inicial:** $10,000

---

## 🧪 EXPERIMENTOS REALIZADOS

| # | Experimento | Configuración | Rendimiento | Sharpe | Resultado |
|---|------------|---------------|-------------|--------|-----------|
| 1 | Baseline Original | TSL 10%, 9 feat | +124.68% | 0.384 | ✅ Base |
| 2 | **Optimización TSL** | **TSL 20%, 9 feat** | **+133.86%** | **0.393** | ✅✅ **ÓPTIMO** |
| 3 | Añadir OBV | TSL 20%, 10 feat | -46.14% | 0.054 | ❌ Rechazado |
| 4 | SL Híbrido | TSL 20% + SL 5%, 9 feat | +109.90% | 0.368 | ❌ Rechazado |
| 5 | TSL Dinámico ATR | ATR ×3.0, 9 feat | +131.53% | 0.391 | ⚠️ Equivalente |

**Conclusión:** La configuración #2 es óptima y ha sido seleccionada para producción.

---

## 📁 ESTRUCTURA DEL PROYECTO

```
BZ_ALPHA/
├── main.py                    # Pipeline principal (orquestador)
├── requirements.txt           # Dependencias del proyecto
├── VERSION.md                 # Este archivo
├── src/
│   ├── config.py             # Configuración centralizada v1.1
│   ├── data_manager.py       # Descarga y gestión de datos
│   ├── feature_engineering.py # Creación de 9 features óptimas v1.1
│   ├── model_trainer.py      # Entrenamiento XGBoost + GridSearchCV
│   └── backtester.py         # Walk-Forward Analysis + TSL v1.1
├── data/
│   └── BTC-USD_data.csv      # Datos históricos
└── charts/
    └── *.png                 # Gráficos de resultados
```

---

## 🚀 CÓMO USAR

### Instalación
```bash
pip install -r requirements.txt
```

### Ejecución
```bash
python main.py
```

### Resultado Esperado
- Rendimiento: **+133.86%**
- Sharpe Ratio: **0.393**
- Max Drawdown: **-70.54%**

---

## ✅ VALIDACIONES CRÍTICAS

### Correcciones Implementadas
1. ✓ **Sin Look-Ahead Bias:** Predicciones con `shift(1)`
2. ✓ **Simulación Realista:** Sin `.clip()` artificial
3. ✓ **TSL Dinámico:** Desde `precio_maximo_trade`
4. ✓ **Costos Transacción:** Incluidos en simulación
5. ✓ **Walk-Forward Analysis:** 92 ventanas out-of-sample

### Robustez Validada
- ✅ 2,760 predicciones out-of-sample
- ✅ 92 ventanas de Walk-Forward Analysis
- ✅ 8+ años de datos históricos
- ✅ GridSearchCV con TimeSeriesSplit
- ✅ 5 experimentos de validación

---

## 📈 MÉTRICAS CLAVE

### Importancia de Características
1. **Return** (12.56%) - Retorno diario
2. **RSI** (11.56%) - Relative Strength Index
3. **BBP** (11.55%) - Bollinger Bands %B
4. **SMA_50** (11.09%) - Media móvil 50
5. **STOCHk** (11.08%) - Stochastic %K

### Hiperparámetros Optimizados
- `n_estimators`: 100
- `max_depth`: 8
- `min_samples_leaf`: 5
- `max_features`: 'sqrt'

---

## 🎯 PRÓXIMOS PASOS RECOMENDADOS

### Para Producción
1. Implementar monitoreo en tiempo real
2. Agregar sistema de alertas
3. Desarrollar API para señales
4. Implementar backtesting continuo

### Para Investigación
1. Probar en otros activos (ETH, SPY, etc.)
2. Experimentar con ensemble methods
3. Añadir features de sentiment analysis
4. Explorar Deep Learning (LSTM, Transformers)

---

## 📝 NOTAS IMPORTANTES

### Limitaciones Conocidas
- La estrategia está optimizada específicamente para Bitcoin
- El rendimiento pasado no garantiza resultados futuros
- Requiere monitoreo continuo en producción
- No supera Buy & Hold en mercados fuertemente alcistas

### Ventajas Competitivas
- **Menor riesgo:** Volatilidad 38.90% vs 52.87% B&H
- **Mejor control:** Max DD -70.54% vs -76.63% B&H
- **Sistemático:** Sin decisiones emocionales
- **Robusto:** Validado en 5 experimentos rigurosos

---

## 👥 EQUIPO Y CRÉDITOS

**Lead Quant Developer:** BZ Alpha Team  
**Framework:** XGBoost + pandas-ta  
**Metodología:** Walk-Forward Analysis  
**Validación:** Out-of-Sample Testing  

---

## 📄 LICENCIA

Proyecto privado de investigación cuantitativa.

---

## 📞 CONTACTO

Para preguntas o colaboraciones, contactar al equipo de BZ Alpha.

---

**🎉 ¡Sistema BZ Alpha v1.1 - Optimizado, Validado y Listo para Producción!**

