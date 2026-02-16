# 📊 BZ Alpha - Core Strategy Documentation
## Documento Unificado de la Estrategia

**Versión:** 2.0 (Tiered Portfolio Edition)  
**Fecha:** 2026-02-16  
**Autor:** Lead Quant Researcher  
**Fuente de Verdad:** Código validado contra `feature_engineering.py`, `model_trainer.py`, `risk_manager.py`, `backtester.py`, `run_portfolio.py`

---

## 1. Filosofía de la Estrategia

### 1.1 Enfoque General

**BZ Alpha** es una estrategia de **Swing Trading con Machine Learning** diseñada para operar en criptomonedas y acciones. La estrategia combina:

- **Motor de IA (XGBoost)**: Clasificación ternaria (Compra / Venta / Hold) para predicción de movimientos
- **Análisis Técnico**: ~50 indicadores técnicos (RSI, MACD, Ichimoku, Bollinger, ADX, etc.) con selección de las mejores 20 (RFE)
- **Portafolio Ponderado por Calidad (Tiered Weighted Portfolio)**: Asignación de capital por Tiers (60% / 30% / 10%) según calidad y volatilidad histórica del activo
- **Gestión de Riesgo Dinámica**: Trailing Stop Loss, filtro ADX > 25, sincronización estricta con el broker (Alpaca)
- **Broker**: Alpaca Markets (actualmente Paper Trading)

### 1.2 Principios Fundamentales

1. **Asimetría en Pérdidas**: Penalización agresiva de falsos positivos (compras que resultan en pérdidas)
2. **Adaptabilidad**: El sistema se adapta a diferentes regímenes de volatilidad
3. **Protección de Capital**: Break-Even automático garantiza ganancias mínimas una vez alcanzado ROI > 5%
4. **Sin Look-Ahead Bias**: Todas las predicciones usan solo información histórica disponible

---

## 2. Ingeniería de Características

### 2.1 Arquitectura: Feature Engineering + RFE

El sistema genera **aproximadamente 50 indicadores técnicos** (RSI, MACD, Ichimoku, Bollinger, ADX, etc.) organizados en categorías. **Recursive Feature Elimination (RFE)** selecciona las **mejores 20 features** para el modelo, reduciendo ruido y sobreajuste.

**Archivo fuente:** `src/strategies/btc_swing_v1/feature_engineering.py`

### 2.2 Indicadores de Tendencia (11 características)

| # | Indicador | Parámetros | Descripción |
|---|-----------|------------|-------------|
| 1 | **SMA_20** | 20 períodos | Media móvil simple 20 períodos |
| 2 | **SMA_50** | 50 períodos | Media móvil simple 50 períodos |
| 3 | **SMA_100** | 100 períodos | Media móvil simple 100 períodos |
| 4 | **EMA_9** | 9 períodos | Media móvil exponencial 9 períodos |
| 5 | **EMA_21** | 21 períodos | Media móvil exponencial 21 períodos |
| 6 | **EMA_50** | 50 períodos | Media móvil exponencial 50 períodos |
| 7 | **Dist_SMA200** | - | Distancia porcentual al SMA 200 (contexto largo plazo) |
| 8 | **ICH_Tenkan** | 9 períodos | Ichimoku Tenkan-sen |
| 9 | **ICH_Kijun** | 26 períodos | Ichimoku Kijun-sen |
| 10 | **ICH_SenkouA** | - | Ichimoku Senkou Span A |
| 11 | **ICH_SenkouB** | - | Ichimoku Senkou Span B |

**Nota sobre Dist_SMA200:**
- Fórmula: `((Close - SMA_200) / SMA_200) * 100`
- Valores positivos: precio sobre tendencia (mercado alcista)
- Valores negativos: precio bajo tendencia (mercado bajista)

### 2.3 Indicadores de Momentum (8 características)

| # | Indicador | Parámetros | Descripción |
|---|-----------|------------|-------------|
| 12 | **RSI** | 14 períodos | Relative Strength Index |
| 13 | **ADX_14** | 14 períodos | Average Directional Index (también usado como filtro) |
| 14 | **MACDh_12_26_9** | 12, 26, 9 | MACD Histograma |
| 15 | **STOCHk_14_3_3** | 14, 3, 3 | Stochastic Oscillator %K |
| 16 | **STOCHd_14_3_3** | 14, 3, 3 | Stochastic Oscillator %D |
| 17 | **ROC_10** | 10 períodos | Rate of Change (cambio porcentual en 10 días) |
| 18 | **WILLR_14** | 14 períodos | Williams %R (rango: -100 a 0) |
| 19 | **CCI_14** | 14 períodos | Commodity Channel Index |

**Interpretación:**
- **ROC_10**: Valores positivos = momentum alcista, negativos = momentum bajista
- **WILLR_14**: > -20 = sobrecompra, < -80 = sobreventa
- **CCI_14**: > +100 = sobrecompra, < -100 = sobreventa

### 2.4 Indicadores de Volatilidad (13 características)

| # | Indicador | Parámetros | Descripción |
|---|-----------|------------|-------------|
| 20 | **Return** | - | Retorno diario (cambio porcentual) |
| 21 | **Volatility** | 20 períodos | Volatilidad móvil (desviación estándar de retornos) |
| 22 | **BBP_20_2.0_2.0** | 20, std=2.0 | Bollinger Bands %B (posición relativa) |
| 23 | **BBU_20_2.0** | 20, std=2.0 | Bollinger Bands Upper (banda superior) |
| 24 | **BBL_20_2.0** | 20, std=2.0 | Bollinger Bands Lower (banda inferior) |
| 25 | **BBW_20_2.0** | 20, std=2.0 | Bollinger Band Width (medida de volatilidad) |
| 26 | **ATR_14** | 14 períodos | Average True Range (usado también para gestión de riesgo) |
| 27 | **KC_U** | 20, scalar=2 | Keltner Channels Upper |
| 28 | **KC_M** | 20, scalar=2 | Keltner Channels Middle |
| 29 | **KC_L** | 20, scalar=2 | Keltner Channels Lower |
| 30 | **DC_U** | 20 períodos | Donchian Channels Upper |
| 31 | **DC_M** | 20 períodos | Donchian Channels Middle |
| 32 | **DC_L** | 20 períodos | Donchian Channels Lower |

**ATR_14 - Indicador Crítico:**
- Mide la volatilidad del mercado
- Valores altos = alta volatilidad (mercado nervioso)
- Valores bajos = baja volatilidad (mercado tranquilo)
- **Usado para**: Cálculo de riesgo dinámico y Trailing Stop Loss dinámico

### 2.5 Indicadores de Volumen (8 características)

| # | Indicador | Parámetros | Descripción |
|---|-----------|------------|-------------|
| 33 | **OBV** | - | On-Balance Volume (acumulación/distribución) |
| 34 | **OBV_SMA_20** | 20 períodos | Media móvil simple de 20 períodos del OBV |
| 35 | **MFI_14** | 14 períodos | Money Flow Index (rango: 0-100) |
| 36 | **Vol_Trend** | - | Indicador booleano: 1 si OBV > OBV_SMA_20, 0 si no |
| 37 | **CMF_20** | 20 períodos | Chaikin Money Flow (rango: -1 a +1) |
| 38 | **EOM_14** | 14 períodos | Ease of Movement |
| 39 | **VI_P** | 14 períodos | Vortex Indicator Positive (+VI) |
| 40 | **VI_N** | 14 períodos | Vortex Indicator Negative (-VI) |

**Nota:** Los indicadores de volumen se calculan pero **NO se incluyen en las features del modelo XGBoost**. Se usan solo en lógica de reglas del backtester (filtro OBV).

### 2.6 Target (Variable Objetivo)

**Target Binario:**
```python
Target = (Close[t+1] > Close[t]).astype(int)
```

- `1` = Precio de mañana será mayor que el de hoy (señal de COMPRA)
- `0` = Precio de mañana será menor o igual que el de hoy (señal de MANTENER)

**Nota:** En versiones más recientes, el modelo usa clasificación ternaria (0=Neutral, 1=Long, 2=Short), pero el target base sigue siendo binario.

---

## 3. El Motor ML: XGBoost con Asymmetric Focal Loss

### 3.1 Arquitectura del Modelo

**Algoritmo:** XGBoost (eXtreme Gradient Boosting)  
**Tipo:** Clasificación ternaria (0=Neutral, 1=Long, 2=Short)  
**Archivo fuente:** `src/strategies/btc_swing_v1/model_trainer.py`

### 3.2 Selección de Características (RFE)

Antes del entrenamiento, se aplica **Recursive Feature Elimination (RFE)** para seleccionar las mejores 20 características de las ~50 generadas.

**Proceso:**
1. Se entrena un modelo XGBoost ligero (50 árboles, profundidad 4) para evaluación
2. RFE elimina iterativamente las características menos importantes
3. Se seleccionan las 20 mejores características
4. El modelo final se entrena solo con estas características seleccionadas

### 3.3 Función Objetivo: Asymmetric Focal Loss

**Función:** `asymmetric_focal_loss(y_pred, dtrain)`

Esta es la **innovación clave** del sistema. La función objetivo personalizada penaliza agresivamente los **falsos positivos** (predecir compra cuando el precio baja).

#### 3.3.1 Parámetros

```python
alpha = 2.0   # Multiplicador de penalización para falsos positivos Long
gamma = 1.5   # Factor de focalización (enfoca en ejemplos difíciles)
```

#### 3.3.2 Lógica Matemática

**Para la clase Long (c = 1):**
- Si predice Long pero la verdad **NO es Long** → Penalización `alpha = 2.0x`
- Si predice Long y la verdad **ES Long** → Penalización normal `1.0x`

**Para todas las clases:**
- Se aplica **Focal Loss** para enfocarse en ejemplos difíciles
- Fórmula del peso focal: `(1 - p_c) ^ gamma`
- Esto reduce el peso de ejemplos fáciles, aumentando el peso de ejemplos difíciles

#### 3.3.3 Implementación Técnica

```python
# Gradiente para clase c
grad[:, c] = (p_c - y_c) * penalty * focal_weight

# Hessiano (segunda derivada)
hess[:, c] = p_c * (1 - p_c) * penalty * focal_weight * (1 + gamma * (1 - p_c))
```

**Donde:**
- `p_c` = Probabilidad predicha de la clase c
- `y_c` = Etiqueta verdadera (one-hot encoding)
- `penalty` = `alpha` si es falso positivo Long, `1.0` en caso contrario
- `focal_weight` = `(1 - p_c) ^ gamma`

#### 3.3.4 Resultados Observados

Según `ASYMMETRIC_LOSS_REPORT.md`:
- **Profit Factor:** 2.65 (excelente, > 1.5)
- **Precision:** 100% en validación (umbral optimizado)
- **Ratio Ganancia/Pérdida:** 4.44:1 (excelente asimetría)
- **Max Drawdown:** -6.36% (muy controlado)

### 3.4 Optimización de Umbral

**Función:** `optimizar_umbral_precision(modelo, X_val, y_val, clase_target=1)`

**Método:**
- Búsqueda en rango `[0.3, 0.9]` con paso `0.01`
- **Métrica optimizada:** Precision (no Accuracy)
- **Objetivo:** Maximizar Precision de clase Long para reducir falsos positivos

**Resultado típico:**
- Umbral optimizado: `0.520` (vs `0.5` por defecto)
- Precision alcanzada: `1.000` (100% en validación)

### 3.5 Hiperparámetros por Defecto

**Configuración Agresiva V2:**
```python
{
    'n_estimators': 100,
    'max_depth': 8,
    'learning_rate': 0.1,
    'subsample': 0.9,
    'colsample_bytree': 0.9,
    'gamma': 0.1,
    'min_child_weight': 1,
    'reg_alpha': 0.1,
    'reg_lambda': 1.0,
    'objective': 'multi:softmax',
    'num_class': 3,
    'eval_metric': 'mlogloss',
    'random_state': 42
}
```

### 3.6 Pesos de Clases

El modelo aplica pesos personalizados para favorecer Long y Short sobre Neutral:

```python
# Cálculo de pesos
peso_base = total_samples / (n_clases * samples_per_class)

# Ajuste agresivo
if clase == 0:  # Neutral
    peso = 1.0
else:  # Long o Short
    peso = peso_base * 1.5
```

### 3.7 Metodología de Entrenamiento (ML Pipeline)

- **Validación:** **Walk-Forward Analysis (WFA)** estricto. No se usa Cross-Validation simple para evitar look-ahead bias.
- **Ventanas WFA:**
  - **Train Window:** 500 velas  
  - **Test Window:** 100 velas  
  - **Step:** 10 velas  
- **Optimización:** **Optuna** para búsqueda de hiperparámetros. Trials por activo: 50 (ajustable).
- **Feature Engineering:** Generación de ~50 indicadores técnicos y RFE para seleccionar las mejores 20 features y evitar ruido.

---

## 4. Reglas de Trading

### 4.1 Condición de Entrada (Long)

**Archivo fuente:** `src/strategies/btc_swing_v1/backtester.py`

#### 4.1.1 Condición Base

```
Señal del Modelo > Umbral Optimizado
```

- **Señal del Modelo:** Probabilidad de clase Long (1) del XGBoost
- **Umbral Optimizado:** Valor entre `[0.3, 0.9]` que maximiza Precision (típicamente `0.520`)
- Si `proba[Long] >= umbral_optimizado` → Señal = 1 (COMPRAR)

#### 4.1.2 Filtros Secuenciales

La estrategia aplica **3 filtros secuenciales** antes de ejecutar una compra:

**Filtro #1: Sobrecompra (RSI)**
```
Condición: RSI > 75
Acción: Bloquear entrada
```
- **Razón:** Evitar entradas tardías cuando el activo está muy extendido

**Filtro #2: Fuerza de Tendencia (ADX)**
```
Condición: ADX_14 < adx_threshold
Acción: Filtrar señal de compra (no entrar)
```
- **Indicador:** ADX_14 (Average Directional Index, 14 períodos)
- **Umbral por defecto:** `adx_threshold = 20` (optimizable mediante Optuna)
- **Lógica:** Solo operar cuando `ADX_14 >= adx_threshold`
- **Objetivo:** Evitar operar en mercados laterales (sin tendencia clara)

**Filtro #3: Confirmación de Volumen (OBV)**
```
Condición: OBV < OBV_SMA_20
Acción: Filtrar señal de compra (no entrar)
```
- **Lógica:** Solo operar cuando `OBV >= OBV_SMA_20`
- **Objetivo:** Confirmar que el volumen respalda la tendencia

#### 4.1.3 Condición Completa de Entrada

**Pseudocódigo:**
```python
if (proba_long >= umbral_optimizado) and (not en_posicion):
    if (RSI <= 75):  # No sobrecompra
        if (ADX_14 >= adx_threshold):  # Tendencia fuerte
            if (OBV >= OBV_SMA_20):  # Volumen confirmado
                # EJECUTAR COMPRA
```

### 4.2 Lógica de Salida

**Sistema:** Salida Híbrida v3.7 (Break-Even + Trailing Stop Loss Dinámico)

#### 4.2.1 Regla #1: Trailing Stop Loss (TSL) Dinámico

**Cálculo:**
```python
# Si ATR está disponible
nivel_tsl_dinamico = precio_maximo_trade - (ATR_14 * atr_multiplier)

# Si ATR no está disponible (fallback)
nivel_tsl_fallback = precio_maximo_trade * (1 - 0.10)  # 10% fijo
```

**Parámetros:**
- `atr_multiplier = 3.0` (por defecto, optimizable mediante Optuna)
- `precio_maximo_trade` = Precio máximo alcanzado desde la entrada del trade

**Comportamiento:**
- Se actualiza dinámicamente cuando `precio_actual > precio_maximo_trade`
- El stop loss **nunca baja**, solo sube con el precio
- `precio_maximo_trade` se actualiza cada día: `max(precio_maximo_trade, precio_actual)`

**Ventaja del TSL Dinámico:**
- Se adapta automáticamente a la volatilidad del activo
- En activos volátiles, el stop loss es más amplio (evita salidas prematuras)
- En activos estables, el stop loss es más ajustado (protege ganancias)

#### 4.2.2 Regla #2: Break-Even Automático

**Activación:**
```
Si ROI > 5%:
    break_even_stop = precio_entrada * 1.01  # Precio entrada + 1%
    nivel_tsl = max(nivel_tsl_dinamico, break_even_stop)
```

**Lógica:**
- Cuando el ROI supera el **5%**, se activa el Break-Even
- El stop loss se mueve a `precio_entrada × 1.01` (garantiza +1% de ganancia)
- El stop loss efectivo es el **máximo** entre TSL dinámico y Break-Even
- **Objetivo:** Proteger ganancias tempranas sin restringir demasiado el precio

**Ejemplo:**
- Precio entrada: $60,000
- Precio actual: $63,000 (ROI = 5%)
- Break-Even activado: $60,600 (entrada + 1%)
- Precio máximo: $63,000
- ATR_14: $1,000, atr_multiplier: 3.0
- TSL dinámico: $63,000 - ($1,000 × 3.0) = $60,000
- **Stop Loss efectivo:** `max($60,000, $60,600) = $60,600`

#### 4.2.3 Regla #3: Salida por Señal + Confirmación Técnica

**Condición:**
```python
if (signal == 0) and (precio_actual < SMA_20):
    # SALIR DE POSICIÓN
```

**Lógica:**
- Si el modelo genera señal = 0 (vender) **Y** el precio está por debajo de SMA_20
- **Objetivo:** Salidas más estrictas = dejar correr las ganancias
- Solo se sale si ambas condiciones se cumplen (señal 0 + precio < SMA_20)

#### 4.2.4 Condición Completa de Salida

**Pseudocódigo:**
```python
if en_posicion:
    # Calcular TSL dinámico
    if ATR_14 disponible:
        nivel_tsl_dinamico = precio_maximo_trade - (ATR_14 * atr_multiplier)
    else:
        nivel_tsl_dinamico = precio_maximo_trade * 0.90  # 10% fijo
    
    # Calcular Break-Even si ROI > 5%
    roi_actual = (precio_actual - precio_entrada) / precio_entrada
    if roi_actual > 0.05:
        break_even_stop = precio_entrada * 1.01
        nivel_tsl = max(nivel_tsl_dinamico, break_even_stop)
    else:
        nivel_tsl = nivel_tsl_dinamico
    
    # Evaluar condiciones de salida
    if (precio_actual < nivel_tsl) or (signal == 0 and precio_actual < SMA_20):
        # EJECUTAR VENTA
```

### 4.3 Razones de Salida Registradas

El sistema registra la razón de salida para análisis:
- **"TSL"** - Salida por Trailing Stop Loss activado
- **"Signal+SMA20"** - Salida por señal 0 + precio < SMA_20
- **"Other"** - Otras condiciones (fallback)

---

## 5. Gestión de Capital

### 5.1 Sistema: Tiered Weighted Portfolio (Estrategia de Portafolio Ponderado por Calidad)

**Versión:** v2.0 — Ya no se opera con capital igualitario. El sistema ha migrado a una **Estrategia de Portafolio Ponderado por Calidad** (Tiered Weighted Portfolio) para maximizar ROI y reducir riesgo.

**Archivos fuente:** `src/config/settings.py`, `run_portfolio.py`

#### 5.1.1 Lógica de Asignación

- **Criterio:** Asignación de capital según **calidad** y **volatilidad histórica** del activo.
- **Activos fuera de las listas de Tiers** (ej. XRP, TRX) se **filtran automáticamente** y no se operan.

#### 5.1.2 Distribución del Capital por Tier

| Tier | Nombre | % del Capital | Descripción |
|------|--------|----------------|-------------|
| **TIER 1** | Elite | **60%** | Alta convicción |
| **TIER 2** | Strong | **30%** | Blue chips y fuertes |
| **TIER 3** | Speculative | **10%** | Alto riesgo/recompensa |

#### 5.1.3 Activos Actuales por Tier

**TIER 1 (Elite — 60% del capital):**
- FTM-USD, RNDR-USD, BNB-USD, MATIC-USD, SOL-USD

**TIER 2 (Strong — 30% del capital):**
- DOGE-USD, NVDA, INJ-USD, TSLA, BTC-USD

**TIER 3 (Speculative — 10% del capital):**
- MARA, AVAX-USD, NEAR-USD, MSTR, LTC-USD

**Activos ignorados:** Cualquier activo no incluido en las listas anteriores (ej. XRP-USD, TRX-USD) es filtrado automáticamente por `run_portfolio.py` y no recibe asignación ni órdenes.

#### 5.1.4 Cálculo del Tamaño de Posición por Tier

El capital asignado a cada activo se deriva del porcentaje del Tier correspondiente sobre el capital total invertible (tras buffer de seguridad). El **risk_manager** y las reglas de salida (TSL, ADX, sincronización con Alpaca) se aplican sobre esas posiciones.

### 5.2 Sistema Complementario: Guardián de Riesgo (Backtesting)

**Archivo fuente:** `src/strategies/btc_swing_v1/backtester.py`

En el backtester, se usa un sistema diferente basado en **volatilidad (ATR)** para calcular el tamaño de posición.

#### 5.2.1 Cálculo del Risk Factor Dinámico

**Proceso:**
1. Se obtiene el ATR_14 del día actual
2. Se calculan los cuantiles históricos (últimos 252 días o todos los disponibles):
   - `atr_cuantil_25` = Percentil 25 del ATR histórico
   - `atr_cuantil_75` = Percentil 75 del ATR histórico
3. Se determina el régimen de volatilidad:
   - **Alta Volatilidad** (ATR > Cuantil 75): `risk_factor = 0.05` (5%)
   - **Baja Volatilidad** (ATR < Cuantil 25): `risk_factor = 0.12` (12%)
   - **Volatilidad Normal** (ATR entre cuantiles): `risk_factor = 0.10` (10%)

#### 5.2.2 Cálculo del Monto a Invertir

```python
monto_a_invertir = efectivo_disponible * risk_factor
efectivo_post_comision = monto_a_invertir * (1 - COSTOS_TRANSACCION)
cantidad_activo = efectivo_post_comision / precio_actual
```

**Nota:** Si ATR_14 no está disponible, se usa `risk_factor = 0.10` (10% fijo)

#### 5.2.3 Ejemplo de Cálculo

**Escenario: Cuenta con $10,000, BTC a $60,000, ATR en rango normal (10%)**
```
Efectivo disponible: $10,000
Risk Factor: 0.10 (volatilidad normal)
Monto a invertir: $10,000 × 0.10 = $1,000
Comisión (0.1%): $1,000 × 0.001 = $1.00
Efectivo post-comisión: $999.00
Cantidad BTC: $999.00 / $60,000 = 0.01665 BTC
```

**Escenario: Alta Volatilidad (ATR > Cuantil 75)**
```
Efectivo disponible: $10,000
Risk Factor: 0.05 (alta volatilidad - reducir exposición)
Monto a invertir: $10,000 × 0.05 = $500
```

**Escenario: Baja Volatilidad (ATR < Cuantil 25)**
```
Efectivo disponible: $10,000
Risk Factor: 0.12 (baja volatilidad - aumentar exposición)
Monto a invertir: $10,000 × 0.12 = $1,200
```

### 5.3 Comparación de Sistemas

| Sistema | Uso | Ventaja |
|--------|-----|---------|
| **Tiered Weighted Portfolio** | Bot en vivo (`run_portfolio.py`) | Asignación 60/30/10 por calidad; filtra activos no-Tier; maximiza ROI y control de riesgo |
| **Guardián de Riesgo (ATR)** | Backtesting | Adapta tamaño según volatilidad (ATR) dentro de cada Tier |

**Nota:** El Tiered Portfolio define *cuánto* capital va a cada Tier; el Guardián de Riesgo y las reglas de salida (TSL, ADX) definen el comportamiento dentro de cada posición.

---

## 6. Resumen Ejecutivo

### 6.1 Flujo Completo de una Operación

1. **ENTRADA:**
   - Modelo genera probabilidad de Long
   - Si `proba[Long] >= umbral_optimizado` → Señal = 1
   - Filtros: RSI <= 75, ADX >= umbral, OBV >= OBV_SMA_20
   - Cálculo de tamaño: Smart Scale (live) o Risk Factor dinámico (backtesting)
   - Ejecución: Compra con comisión del 0.1%

2. **GESTIÓN:**
   - Tracking de `precio_maximo_trade` (actualizado diariamente)
   - Cálculo de TSL dinámico: `precio_maximo_trade - (ATR_14 * 3.0)`
   - Si ROI > 5%: Break-Even activado a `precio_entrada × 1.01`
   - Stop Loss efectivo: `max(TSL_dinamico, Break-Even)`

3. **SALIDA:**
   - Condición 1: `precio_actual < nivel_tsl` (TSL activado)
   - Condición 2: `(signal == 0) and (precio_actual < SMA_20)` (Señal + confirmación)
   - Ejecución: Venta con comisión del 0.1%

### 6.2 Características Clave

✅ **Sin Look-Ahead Bias:** Predicciones con `shift(1)`  
✅ **Gestión de Riesgo Dinámica:** Ajuste según volatilidad (ATR) o equity (Smart Scale)  
✅ **Protección de Ganancias:** Break-Even automático al +1% cuando ROI > 5%  
✅ **Filtros Múltiples:** RSI, ADX, Volumen (OBV)  
✅ **Salida Híbrida:** TSL dinámico + Break-Even + Señal técnica  
✅ **Costos Realistas:** Comisiones del 0.1% incluidas  
✅ **Asimetría en Pérdidas:** Penalización 2.0x de falsos positivos  
✅ **Feature Selection:** RFE selecciona las mejores 20 características  

### 6.3 Archivos Relacionados

- **Feature Engineering:** `src/strategies/btc_swing_v1/feature_engineering.py`
- **Model Trainer:** `src/strategies/btc_swing_v1/model_trainer.py`
- **Backtester:** `src/strategies/btc_swing_v1/backtester.py`
- **Risk Manager:** `src/core/risk_manager.py`
- **Hyperparameter Optimizer:** `src/strategies/btc_swing_v1/hyperparameter_optimizer.py`
- **Configuración de Activos:** `src/config/assets/[ACTIVO].py`

---

## 7. Validación del Código

Este documento ha sido validado contra el código actual en:
- ✅ `src/strategies/btc_swing_v1/feature_engineering.py` (líneas 1-587)
- ✅ `src/strategies/btc_swing_v1/model_trainer.py` (líneas 1-1152)
- ✅ `src/core/risk_manager.py` (líneas 1-117)
- ✅ `src/strategies/btc_swing_v1/backtester.py` (validado contra búsquedas semánticas)

**Última actualización:** 2026-02-16  
**Versión del código validado:** v2.0 (Tiered Portfolio Edition), backtester v3.7, feature engineering v4.1

---

**Fin del Documento**
