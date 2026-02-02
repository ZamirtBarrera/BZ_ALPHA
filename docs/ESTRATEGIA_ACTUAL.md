# 📊 Radiografía de la Estrategia BZ Alpha (Versión Estable)

**Fecha de Análisis:** 2024  
**Versión del Backtester:** v3.6 (SALIDA HÍBRIDA: BREAK-EVEN + TRAILING STOP)  
**Archivo Principal:** `src/strategies/btc_swing_v1/backtester.py`

---

## 1. Lógica de Entrada (Long)

### 1.1 Condición Base de Disparo

**Condición Principal:**
```
Señal del Modelo = 1 (Predicción de compra)
```

**Detalles:**
- El modelo de Machine Learning (XGBoost o RandomForest) genera una predicción binaria:
  - `1` = Precio de mañana será mayor que el de hoy (señal de COMPRA)
  - `0` = Precio de mañana será menor o igual que el de hoy (señal de MANTENER)
- **Target del Modelo:** `Target = (Close[t+1] > Close[t])` (binario: 0 o 1)
- Las predicciones se desplazan con `shift(1)` para evitar look-ahead bias

### 1.2 Indicadores Técnicos Utilizados por el Modelo

El modelo utiliza **13 características técnicas** para generar la predicción:

#### Indicadores de Tendencia (3):
1. **SMA_20** - Media Móvil Simple 20 períodos
2. **SMA_50** - Media Móvil Simple 50 períodos
3. **Dist_SMA200** - Distancia porcentual al SMA 200 (tendencia largo plazo)

#### Indicadores de Momentum (5):
4. **RSI** - Relative Strength Index (14 períodos)
5. **ADX_14** - Average Directional Index (14 períodos) - **USADO TAMBIÉN COMO FILTRO**
6. **MACDh_12_26_9** - MACD Histograma (12, 26, 9)
7. **STOCHk_14_3_3** - Stochastic Oscillator %K (14, 3, 3)
8. **ROC_10** - Rate of Change (10 períodos)

#### Indicadores de Volatilidad (4):
9. **Return** - Retorno diario (cambio porcentual)
10. **Volatility** - Volatilidad móvil 20 períodos (desviación estándar)
11. **ATR_14** - Average True Range (14 períodos) - **USADO TAMBIÉN PARA GESTIÓN DE RIESGO**
12. **BBP_20_2.0_2.0** - Bollinger Bands %B (posición relativa)
13. **BBW_20_2.0** - Bollinger Band Width (medida de volatilidad)

### 1.3 Filtros que Impiden la Entrada

La estrategia aplica **3 filtros secuenciales** antes de ejecutar una compra:

#### Filtro #1: Día de la Semana (Domingo)
```
Condición: dia_semana == 6 (Domingo)
Acción: Ignorar señal de compra completamente
```
- **Lógica:** `fecha.weekday() == 6`
- **Razón:** Evitar operar en días de baja liquidez

#### Filtro #2: Fuerza de Tendencia (ADX)
```
Condición: ADX_14 < adx_threshold
Acción: Filtrar señal de compra (no entrar)
```
- **Indicador:** ADX_14 (Average Directional Index, 14 períodos)
- **Umbral por defecto:** `adx_threshold = 20` (optimizable mediante Optuna)
- **Lógica:** Solo operar cuando `ADX_14 >= adx_threshold`
- **Objetivo:** Evitar operar en mercados laterales (sin tendencia clara)
- **Nota:** Si ADX no está disponible o es NaN, se asume tendencia válida (no se filtra)

#### Filtro #3: Confirmación de Volumen (OBV)
```
Condición: OBV < OBV_SMA_20
Acción: Filtrar señal de compra (no entrar)
```
- **Indicadores:**
  - `OBV` - On-Balance Volume
  - `OBV_SMA_20` - Media móvil simple de 20 períodos del OBV
- **Lógica:** Solo operar cuando `OBV >= OBV_SMA_20`
- **Objetivo:** Confirmar que el volumen respalda la tendencia
- **Nota:** Si OBV u OBV_SMA_20 no están disponibles, se asume volumen válido (no se filtra)

### 1.4 Condición Completa de Entrada

**Pseudocódigo:**
```python
if (señal == 1) and (not en_posicion):
    if (dia_semana != 6):  # No es domingo
        if (ADX_14 >= adx_threshold):  # Tendencia fuerte
            if (OBV >= OBV_SMA_20):  # Volumen confirmado
                # EJECUTAR COMPRA
```

---

## 2. Gestión de Riesgo y Posición

### 2.1 Cálculo del Tamaño de Posición

**Sistema:** Guardián de Riesgo v3.0 (Dinámico basado en volatilidad)

#### Método: Tamaño Dinámico según ATR

**Capital Base:** `CAPITAL_INICIAL = $10,000` (constante)

**Cálculo del Risk Factor:**
1. Se obtiene el ATR_14 del día actual
2. Se calculan los cuantiles históricos (últimos 252 días o todos los disponibles):
   - `atr_cuantil_25` = Percentil 25 del ATR histórico
   - `atr_cuantil_75` = Percentil 75 del ATR histórico
3. Se determina el régimen de volatilidad:
   - **Alta Volatilidad** (ATR > Cuantil 75): `risk_factor = 0.05` (5%)
   - **Baja Volatilidad** (ATR < Cuantil 25): `risk_factor = 0.12` (12%)
   - **Volatilidad Normal** (ATR entre cuantiles): `risk_factor = 0.10` (10%)

**Cálculo del Monto a Invertir:**
```python
monto_a_invertir = efectivo_disponible * risk_factor
efectivo_post_comision = monto_a_invertir * (1 - COSTOS_TRANSACCION)
cantidad_activo = efectivo_post_comision / precio_actual
```

**Nota:** Si ATR_14 no está disponible, se usa `risk_factor = 0.10` (10% fijo)

### 2.2 Stop Loss Inicial

**Tipo:** Trailing Stop Loss (TSL) - No hay Stop Loss fijo inicial

**Cálculo del TSL Estándar:**
```python
nivel_tsl_estandar = precio_maximo_trade * (1 - TRAILING_STOP_PCT)
```

**Parámetros:**
- `TRAILING_STOP_PCT = 0.20` (20% por defecto, configurable en `asset_config`)
- `precio_maximo_trade` = Precio máximo alcanzado desde la entrada del trade
- El TSL se actualiza dinámicamente cuando el precio sube (nunca baja)

**Ejemplo:**
- Precio entrada: $60,000
- Precio máximo alcanzado: $70,000
- TSL estándar: $70,000 × (1 - 0.20) = $56,000

### 2.3 Take Profit

**No existe Take Profit fijo.** La estrategia utiliza un sistema híbrido de salida que combina:
1. **Trailing Stop Loss estándar** (20% desde precio máximo)
2. **Break-Even automático** (activado cuando ROI > 5%)
3. **Filtro de salida por señal** (señal = 0 + precio < SMA_20)

---

## 3. Lógica de Salida

### 3.1 Sistema de Salida Híbrida v3.6

La estrategia implementa una **salida híbrida** que combina Break-Even y Trailing Stop Loss.

#### Regla #1: Trailing Stop Loss (TSL) Estándar

**Cálculo:**
```python
nivel_tsl_estandar = precio_maximo_trade * (1 - TRAILING_STOP_PCT)
```

**Comportamiento:**
- Se actualiza dinámicamente cuando `precio_actual > precio_maximo_trade`
- El stop loss **nunca baja**, solo sube con el precio
- `precio_maximo_trade` se actualiza cada día: `max(precio_maximo_trade, precio_actual)`

#### Regla #2: Break-Even Automático

**Activación:**
```
Si ROI > 5%:
    break_even_stop = precio_entrada * 1.01  # Precio entrada + 1%
    nivel_tsl = max(nivel_tsl_estandar, break_even_stop)
```

**Lógica:**
- Cuando el ROI supera el 5%, se activa el Break-Even
- El stop loss se mueve a `precio_entrada × 1.01` (garantiza +1% de ganancia)
- El stop loss efectivo es el **máximo** entre TSL estándar y Break-Even
- **Objetivo:** Proteger ganancias tempranas sin restringir demasiado el precio

**Ejemplo:**
- Precio entrada: $60,000
- Precio actual: $63,000 (ROI = 5%)
- Break-Even activado: $60,600 (entrada + 1%)
- Precio máximo: $63,000
- TSL estándar: $50,400 (20% desde $63,000)
- **Stop Loss efectivo:** `max($50,400, $60,600) = $60,600`

#### Regla #3: Salida por Señal + Confirmación Técnica

**Condición:**
```python
if (signal == 0) and (precio_actual < SMA_20):
    # SALIR DE POSICIÓN
```

**Lógica:**
- Si el modelo genera señal = 0 (vender) **Y** el precio está por debajo de SMA_20
- **Objetivo:** Salidas más estrictas = dejar correr las ganancias
- Solo se sale si ambas condiciones se cumplen (señal 0 + precio < SMA_20)

### 3.2 Condición Completa de Salida

**Pseudocódigo:**
```python
if en_posicion:
    # Calcular TSL estándar
    nivel_tsl_estandar = precio_maximo_trade * (1 - 0.20)
    
    # Calcular Break-Even si ROI > 5%
    roi_actual = (precio_actual - precio_entrada) / precio_entrada
    if roi_actual > 0.05:
        break_even_stop = precio_entrada * 1.01
        nivel_tsl = max(nivel_tsl_estandar, break_even_stop)
    else:
        nivel_tsl = nivel_tsl_estandar
    
    # Evaluar condiciones de salida
    if (precio_actual < nivel_tsl) or (signal == 0 and precio_actual < SMA_20):
        # EJECUTAR VENTA
```

### 3.3 Razones de Salida Registradas

El sistema registra la razón de salida para análisis:
- **"TSL"** - Salida por Trailing Stop Loss activado
- **"Signal+SMA20"** - Salida por señal 0 + precio < SMA_20
- **"Other"** - Otras condiciones (fallback)

---

## 4. Parámetros Clave (Variables Configurables)

### 4.1 Parámetros de Backtesting

**Ubicación:** `src/config/assets/[ACTIVO].py` (ejemplo: `btc_usd.py`)

| Parámetro | Valor por Defecto | Descripción |
|-----------|-------------------|-------------|
| `CAPITAL_INICIAL` | `10000` | Capital inicial en USD (constante en `backtester.py`) |
| `TRAILING_STOP_PCT` | `0.20` | Trailing Stop Loss (20% desde precio máximo) |
| `COSTOS_TRANSACCION` | `0.001` | Comisión por transacción (0.1%) |

### 4.2 Parámetros de Walk-Forward Analysis

| Parámetro | Valor por Defecto | Descripción |
|-----------|-------------------|-------------|
| `TRAIN_WINDOW_SIZE` | `365` | Días de entrenamiento (1 año) |
| `TEST_WINDOW_SIZE` | `30` | Días de prueba (1 mes) |

### 4.3 Parámetros del Modelo

| Parámetro | Valor por Defecto | Descripción |
|-----------|-------------------|-------------|
| `MODELO_A_USAR` | `'XGBoost'` | Modelo ML: 'XGBoost' o 'RandomForest' |
| `FEATURES` | `[13 características]` | Lista de características técnicas (ver sección 1.2) |
| `TARGET` | `'Target'` | Variable objetivo: `(Close[t+1] > Close[t])` |

### 4.4 Parámetros Optimizables (Optuna)

**Ubicación:** `params_optimizados` (diccionario pasado al backtester)

| Parámetro | Rango Típico | Descripción |
|-----------|--------------|-------------|
| `adx_threshold` | `15-30` (default: 20) | Umbral mínimo de ADX para filtrar señales |
| `n_estimators` | `100-3000` | Número de árboles (XGBoost/RandomForest) |
| `max_depth` | `4-9` | Profundidad máxima de árboles |
| `learning_rate` | `0.005-0.1` | Tasa de aprendizaje (XGBoost) |
| `subsample` | `0.5-0.8` | Fracción de muestras por árbol |
| `colsample_bytree` | `0.5-0.8` | Fracción de features por árbol |

### 4.5 Parámetros del Guardián de Riesgo v3.0

**Valores Fijos (no configurables):**
- **Alta Volatilidad:** `risk_factor = 0.05` (5%)
- **Volatilidad Normal:** `risk_factor = 0.10` (10%)
- **Baja Volatilidad:** `risk_factor = 0.12` (12%)
- **Ventana Histórica:** `252 días` (1 año) para calcular cuantiles

**Umbrales de Cuantiles:**
- `atr_cuantil_25` = Percentil 25 del ATR histórico
- `atr_cuantil_75` = Percentil 75 del ATR histórico

### 4.6 Parámetros del Break-Even

**Valores Fijos:**
- **Umbral de Activación:** `ROI > 5%` (0.05)
- **Nivel de Break-Even:** `precio_entrada × 1.01` (+1% de ganancia garantizada)

---

## 5. Resumen Ejecutivo

### 5.1 Flujo Completo de una Operación

1. **ENTRADA:**
   - Modelo genera señal = 1
   - Filtros: No domingo, ADX >= umbral, OBV >= OBV_SMA_20
   - Cálculo de tamaño: Risk Factor dinámico según ATR (5%, 10% o 12%)
   - Ejecución: Compra con comisión del 0.1%

2. **GESTIÓN:**
   - Tracking de `precio_maximo_trade` (actualizado diariamente)
   - Cálculo de TSL estándar: `precio_maximo_trade × 0.80`
   - Si ROI > 5%: Break-Even activado a `precio_entrada × 1.01`
   - Stop Loss efectivo: `max(TSL_estándar, Break-Even)`

3. **SALIDA:**
   - Condición 1: `precio_actual < nivel_tsl` (TSL activado)
   - Condición 2: `(signal == 0) and (precio_actual < SMA_20)` (Señal + confirmación)
   - Ejecución: Venta con comisión del 0.1%

### 5.2 Características Clave

✅ **Sin Look-Ahead Bias:** Predicciones con `shift(1)`  
✅ **Gestión de Riesgo Dinámica:** Ajuste según volatilidad (ATR)  
✅ **Protección de Ganancias:** Break-Even automático al +1% cuando ROI > 5%  
✅ **Filtros Múltiples:** Domingo, ADX, Volumen (OBV)  
✅ **Salida Híbrida:** TSL + Break-Even + Señal técnica  
✅ **Costos Realistas:** Comisiones del 0.1% incluidas  

### 5.3 Archivos Relacionados

- **Backtester Principal:** `src/strategies/btc_swing_v1/backtester.py`
- **Feature Engineering:** `src/strategies/btc_swing_v1/feature_engineering.py`
- **Model Trainer:** `src/strategies/btc_swing_v1/model_trainer.py`
- **Hyperparameter Optimizer:** `src/strategies/btc_swing_v1/hyperparameter_optimizer.py`
- **Configuración de Activos:** `src/config/assets/[ACTIVO].py`

---

**Fin del Documento**
