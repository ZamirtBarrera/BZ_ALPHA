# BZ Alpha - Technical Whitepaper

**Evolución del Cerebro: Optimización y Roadmap Tecnológico**

---

## 🛠️ Estado Actual del Motor ML (XGBoost)

Actualmente, BZ Alpha utiliza una implementación **robusta pero estándar** de XGBoost.

### Utilización de Potencia: ~40%
Estamos utilizando las capacidades base:
- ✅ Árboles de decisión potenciados por gradiente.
- ✅ Optimización de hiperparámetros básicos (Depth, Learning Rate, Subsample) con Optuna.
- ✅ Prevención de Overfitting mediante Walk-Forward CV.

### Potencial Latente (El 60% restante)
Aún no hemos desbloqueado las capacidades avanzadas ("Alpha Generation") de XGBoost:

1. **Funciones Objetivo Personalizadas (Custom Objective Functions):**
   - *Actual:* Minimizamos el error cuadrático (RMSE) o LogLoss.
   - *Potencial:* Escribir una función matemática propia para que XGBoost minimice directamente el "Negative Sharpe Ratio" o maximice el "Profit Factor" durante el entrenamiento.

2. **Restricciones Monótonas (Monotonic Constraints):**
   - *Potencial:* Forzar al modelo a respetar lógica de mercado (ej: "Si el volumen es 0, la probabilidad de compra NO puede subir"). Esto elimina el ruido estadístico.

3. **Interacción de Características (Feature Interaction Constraints):**
   - *Potencial:* Enseñar al modelo explícitamente qué indicadores deben cruzarse (ej: RSI solo importa si la Volatilidad es alta).

4. **GPU Acceleration (CUDA):**
   - *Potencial:* Acelerar el entrenamiento 10x para permitir optimizaciones más profundas en tiempo real.

---

## ⚠️ Gestión de Errores y API (Refactorización)

Debido a inconsistencias en el entorno de Paper Trading, se ha implementado una nueva capa de defensa en `broker_connection.py`:

1. **Validación Previa de Activos ("Early Check"):** Antes de analizar un activo, se consulta a la API si es `tradeable`. Si no, se descarta (Skip) para ahorrar cómputo.
   - Método: `obtener_simbolo_alpaca()` valida `asset.tradable` antes de proceder.
   - Beneficio: Evita procesamiento innecesario de activos no disponibles.

2. **Sincronización de Estado Forzada:** Para evitar errores de `qty must be > 0`, el sistema ahora prioriza el saldo reportado por la API sobre el estado local en base de datos.
   - Método: `check_asset_availability()` y uso de `qty_available` de la API en lugar de estado local.
   - Proceso: Antes de ventas, se obtiene posición fresca de la API y se usa `qty_available` directamente.
   - Beneficio: Elimina desincronización entre BD local y API.

3. **Resolución de Símbolos Agnóstica:** Un sistema de traducción automática intenta múltiples formatos (`ADA-USD`, `ADA/USD`, `ADAUSD`) antes de fallar.
   - Método: `obtener_simbolo_alpaca()` con "Smart Symbol Resolution" que prueba variantes en orden de prioridad.
   - Prioridad: `BASE/USD` (formato Alpaca) → `BASEUSD` (compacto) → `BASE-USD` (Yahoo/Yfinance).
   - Beneficio: Resuelve problemas de formato de símbolos entre diferentes fuentes de datos.

4. **Limpieza Agresiva de Órdenes Pendientes:** Antes de ventas o Stop Loss, se cancelan todas las órdenes pendientes para liberar fondos bloqueados.
   - Método: `cancelar_ordenes_pendientes()` con normalización agnóstica de símbolos.
   - Proceso: Obtiene TODAS las órdenes abiertas, normaliza símbolos, y cancela coincidencias.
   - Espera: 10 segundos después de cancelaciones para liberación de fondos en Alpaca.

---

## 📐 Arquitectura del Sistema

### Estructura Modular

BZ Alpha está diseñado con una arquitectura modular que separa claramente las responsabilidades:

```
┌─────────────────────────────────────────────────────────────┐
│                    CAPA DE ORQUESTACIÓN                      │
│  main.py | train_fleet.py | run_portfolio.py                │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    CAPA DE ESTRATEGIAS                       │
│  src/strategies/btc_swing_v1/                               │
│  ├── feature_engineering.py    (Ingeniería de Features)     │
│  ├── model_trainer.py          (Entrenamiento ML)           │
│  ├── hyperparameter_optimizer.py (Optimización Optuna)      │
│  └── backtester.py            (Validación y Backtesting)   │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    CAPA DE CORE                              │
│  src/core/                                                    │
│  ├── data_manager.py          (Gestión de datos)            │
│  ├── broker_connection.py     (Conexión Alpaca)             │
│  ├── logger_config.py         (Sistema de logging)           │
│  └── notifications.py         (Notificaciones Telegram)      │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                    CAPA DE LIVE BOT                          │
│  src/live_bot/                                                │
│  ├── controller.py            (Controlador principal)        │
│  ├── trader.py                (Ejecutor de órdenes)         │
│  ├── analyzer.py              (Analizador de señales)         │
│  └── data_manager.py         (Datos en tiempo real)         │
└─────────────────────────────────────────────────────────────┘
```

### Módulos Principales

#### 1. **src/live_bot/** - Sistema de Trading en Vivo
- **controller.py**: Orquesta el flujo completo de trading en vivo
- **trader.py**: Ejecuta órdenes de compra/venta en el broker
- **analyzer.py**: Analiza señales del modelo y toma decisiones
- **data_manager.py**: Gestiona datos de mercado en tiempo real

#### 2. **src/strategies/** - Estrategias de Trading
- **btc_swing_v1/**: Estrategia Long-Only Swing Trading
  - Diseñada para operar múltiples activos (no solo BTC)
  - Utiliza XGBoost con validación robusta
  - Implementa gestión de riesgo dinámica

#### 3. **src/core/** - Módulos Compartidos
- **data_manager.py**: Descarga y gestión de datos históricos (yfinance)
- **broker_connection.py**: Conexión con Alpaca Markets (paper trading)
- **logger_config.py**: Sistema de logging profesional con rotación
- **notifications.py**: Notificaciones en tiempo real por Telegram

---

## 🔬 Ingeniería de Características

### Indicadores Técnicos Utilizados

El sistema utiliza **10 características técnicas** cuidadosamente seleccionadas:

#### 1. **SMA_20** - Media Móvil Simple 20 períodos
- **Propósito**: Identificar tendencia de corto plazo
- **Cálculo**: Promedio de precios de cierre de últimos 20 días
- **Uso**: Filtro de salida asimétrica (precio < SMA_20 para salir)

#### 2. **SMA_50** - Media Móvil Simple 50 períodos
- **Propósito**: Identificar tendencia de mediano plazo
- **Cálculo**: Promedio de precios de cierre de últimos 50 días
- **Uso**: Señal de tendencia para el modelo

#### 3. **Return** - Retorno Diario
- **Propósito**: Capturar momentum inmediato
- **Cálculo**: `(Close_t - Close_{t-1}) / Close_{t-1}`
- **Uso**: Feature más importante (12.56% de importancia)

#### 4. **Volatility** - Volatilidad Móvil
- **Propósito**: Medir riesgo y estabilidad
- **Cálculo**: Desviación estándar móvil de 20 períodos de retornos
- **Uso**: Ajuste dinámico de tamaño de posición

#### 5. **RSI** - Relative Strength Index
- **Propósito**: Identificar condiciones de sobrecompra/sobreventa
- **Cálculo**: RSI(14) usando pandas-ta
- **Uso**: Segunda feature más importante (11.56% de importancia)

#### 6. **ADX_14** - Average Directional Index
- **Propósito**: Medir fuerza de tendencia
- **Cálculo**: ADX(14) usando pandas-ta
- **Uso**: Filtro de señales (umbral optimizado por Optuna)

#### 7. **MACDh_12_26_9** - MACD Histograma
- **Propósito**: Detectar cambios de momentum
- **Cálculo**: MACD(12,26,9) histograma usando pandas-ta
- **Uso**: Señal de divergencia y convergencia

#### 8. **BBP_20_2.0_2.0** - Bollinger Bands %B
- **Propósito**: Medir posición relativa dentro de bandas
- **Cálculo**: `(Close - Lower_Band) / (Upper_Band - Lower_Band)`
- **Uso**: Tercera feature más importante (11.55% de importancia)

#### 9. **STOCHk_14_3_3** - Stochastic Oscillator %K
- **Propósito**: Identificar puntos de reversión
- **Cálculo**: Stochastic(14,3,3) %K usando pandas-ta
- **Uso**: Señal de momentum de corto plazo

#### 10. **Dist_SMA200** - Distancia % al SMA 200
- **Propósito**: Contexto de tendencia de largo plazo
- **Cálculo**: `(Close - SMA_200) / SMA_200 * 100`
- **Uso**: Filtro de contexto macro

### Características Adicionales (No usadas en el modelo)

- **ATR_14**: Average True Range - Usado solo para gestión de riesgo dinámica
- **BBW_20_2.0**: Bollinger Band Width - Medida de volatilidad (no usado en v3.3)
- **ROC_10**: Rate of Change - Momentum de corto plazo (no usado en v3.3)

---

## 🤖 Pipeline de Machine Learning: "Deep Training"

El sistema implementa un pipeline de entrenamiento robusto de **4 capas** diseñado para prevenir overfitting y garantizar generalización:

### CAPA 1: Hard Holdout (180 días)

**Objetivo**: Separar los últimos 180 días como conjunto de prueba final (no visto durante optimización)

**Proceso**:
1. Datos completos se dividen en:
   - **train_data**: Todo excepto últimos 180 días (para optimización)
   - **test_data (Holdout)**: Últimos 180 días (reservado para validación final)

2. **Regla**: El modelo nunca ve el holdout durante la optimización

3. **Validación Final**: Después de optimización, se evalúa el modelo final contra el holdout

**Beneficio**: Prueba de fuego final que simula datos completamente nuevos

### CAPA 2: Walk-Forward Cross-Validation (5 splits)

**Objetivo**: Validación cruzada temporal dentro de train_data

**Proceso**:
1. Se usa `TimeSeriesSplit(n_splits=5)` para crear 5 divisiones temporales
2. En cada split:
   - **Train**: Datos anteriores
   - **Val**: Datos posteriores (simulando futuro)
3. Para cada trial de Optuna:
   - Se entrena modelo en train de cada split
   - Se evalúa en val de cada split
   - Se calcula Sharpe Ratio en cada split
   - Se promedia el Sharpe Ratio de los 5 splits

**Beneficio**: Valida que el modelo generaliza en diferentes períodos temporales

### CAPA 3: Filtro de Estabilidad Local (Vecinos)

**Objetivo**: Validar que parámetros similares producen resultados similares

**Proceso**:
1. Después de optimización Optuna, se identifican los Top-N trials
2. Para cada trial top:
   - Se buscan "vecinos" (trials con parámetros similares)
   - Se valida que vecinos tienen rendimiento similar
   - Si vecinos tienen rendimiento muy diferente → trial marcado como inestable

**Beneficio**: Detecta configuraciones que funcionan solo por casualidad

### CAPA 4: Filtro de Consenso Top-N

**Objetivo**: Seleccionar modelo basado en rendimiento consistente

**Proceso**:
1. Se identifican los Top-N trials por Sharpe Ratio
2. Se evalúa cada trial en el holdout
3. Se selecciona el trial que:
   - Tiene alto Sharpe en Walk-Forward CV
   - Tiene alto Sharpe en Holdout
   - Pasa el filtro de estabilidad

**Beneficio**: Garantiza que el modelo seleccionado es robusto y generalizable

### Flujo Completo del Pipeline

```
┌─────────────────────────────────────────────────────────────┐
│  DATOS COMPLETOS                                             │
└─────────────────────────────────────────────────────────────┘
                    │
                    ▼
        ┌───────────────────────┐
        │  CAPA 1: HARD HOLDOUT │
        │  Separar últimos      │
        │  180 días             │
        └───────────────────────┘
                    │
        ┌───────────┴───────────┐
        │                         │
        ▼                         ▼
┌──────────────┐        ┌──────────────┐
│  train_data  │        │  test_data   │
│ (Optimización)│        │  (Holdout)   │
└──────────────┘        └──────────────┘
        │                         │
        │                         │ (Reservado)
        ▼                         │
┌─────────────────────────────────┘
│  CAPA 2: WALK-FORWARD CV        │
│  TimeSeriesSplit(n_splits=5)   │
│  Dentro de objective()         │
└─────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────┐
│  OPTUNA OPTIMIZATION            │
│  200 trials                     │
│  Objetivo: Maximizar Sharpe     │
└─────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────┐
│  CAPA 3: FILTRO ESTABILIDAD     │
│  Validar vecinos                │
└─────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────┐
│  CAPA 4: FILTRO CONSENSO        │
│  Seleccionar Top-N              │
└─────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────┐
│  ENTRENAMIENTO FINAL             │
│  Con mejores hiperparámetros    │
│  En train_data completo         │
└─────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────┐
│  VALIDACIÓN FINAL                │
│  Acid Test contra Holdout       │
└─────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────┐
│  MODELO GUARDADO                 │
│  models/bz_alpha_model_*.joblib │
└─────────────────────────────────┘
```

### Optimización Optuna (200 Trials)

**Hiperparámetros Optimizados**:

- `n_estimators`: 50-300 (step 50)
- `max_depth`: 3-10
- `learning_rate`: 0.01-0.3 (log scale)
- `subsample`: 0.6-1.0
- `colsample_bytree`: 0.6-1.0
- `min_child_weight`: 1-10
- `gamma`: 0.0-0.5
- `reg_alpha`: 0.0-1.0
- `reg_lambda`: 0.0-1.0
- `adx_threshold`: 10-40 (step 5) - Umbral para filtro ADX

**Objetivo**: Maximizar Sharpe Ratio promedio de los 5 splits de Walk-Forward CV

**Pruning**: Optuna Pruning activado para detener trials malos rápidamente

---

## 🛡️ Gestión de Riesgo

### Estrategia de Salida Híbrida

El sistema implementa una **estrategia híbrida de salida** que combina Break-Even y Trailing Stop Loss:

#### Reglas de Salida

1. **Trailing Stop Loss (TSL) Estándar**: 20% desde precio máximo del trade
   - Se actualiza dinámicamente cuando el precio sube
   - Nunca baja (solo sube con el precio)

2. **Break-Even**: Activado cuando ROI > 5%
   - Mueve Stop Loss a `Precio_Entrada * 1.01` (1% de ganancia garantizada)
   - El Stop Loss nunca baja: `max(TSL_estándar, Precio_Entrada * 1.01)`

3. **Filtro de Señal**: Salida también activada si:
   - Señal del modelo = 0 (vender)
   - Y Precio < SMA_20 (confirmación técnica)

#### Lógica de Entrada

- **Condición**: Señal del modelo = 1 (comprar)
- **Tamaño de Posición**: Dinámico basado en volatilidad (ATR)

### Tamaño de Posición Dinámico

El sistema ajusta el tamaño de posición según la volatilidad del activo:

**Guardian de Riesgo v3.0**:

- **Alta Volatilidad** (ATR > Cuantil 75): Risk Factor = 5%
- **Baja Volatilidad** (ATR < Cuantil 25): Risk Factor = 12%
- **Volatilidad Normal**: Risk Factor = 10%

**Cálculo**:
```
Tamaño_Posición = Capital_Disponible * Risk_Factor
```

**Beneficio**: Reduce exposición en mercados volátiles, aumenta en mercados estables

### Ejemplo de Operación

**Escenario**: Cuenta con $10,000 USD, BTC a $60,000, ATR en rango normal (10%)

1. **Día 1 - Señal COMPRAR**:
   - Tamaño posición: $10,000 × 10% = $1,000
   - Cantidad: 0.0166 BTC
   - Precio entrada: $60,000
   - Stop Loss inicial: $48,000 (20% TSL)

2. **Día 5 - Precio sube a $63,000 (ROI = 5%)**:
   - Break-Even activado
   - Stop Loss movido a: $60,600 (1% de ganancia garantizada)
   - TSL estándar: $50,400 (20% desde $63,000)
   - Stop Loss efectivo: max($60,600, $50,400) = $60,600

3. **Día 10 - Precio sube a $70,000**:
   - TSL estándar: $56,000 (20% desde $70,000)
   - Break-Even: $60,600
   - Stop Loss efectivo: max($56,000, $60,600) = $60,600
   - **Ganancia garantizada**: 1% mínimo

4. **Día 15 - Precio baja a $60,500**:
   - Stop Loss activado ($60,600)
   - Venta ejecutada: 0.0166 BTC × $60,600 = $1,005.96
   - **Ganancia**: $5.96 (0.6% después de costos)

---

## 📊 Métricas de Validación

### Métricas Calculadas

1. **Rendimiento Total**: `(Capital_Final / Capital_Inicial - 1) * 100`
2. **Sharpe Ratio**: `(Retorno_Promedio * 252) / (Volatilidad * sqrt(252))`
3. **Max Drawdown**: Máxima caída desde un pico
4. **Volatilidad Anualizada**: `std(Retornos) * sqrt(252) * 100`
5. **Win Rate**: `Operaciones_Ganadoras / Total_Operaciones * 100`
6. **Profit Factor**: `Ganancias_Totales / Pérdidas_Totales`

### Criterios de Aceptación

Un modelo se considera válido si:

- ✅ **Sharpe Ratio > 0** en Holdout
- ✅ **Rendimiento Total > 0%** en Holdout
- ✅ **Profit Factor > 2.0** (objetivo)
- ✅ **Pasa filtro de estabilidad** (vecinos consistentes)

Si un modelo falla estos criterios, se marca como "FALLIDO" pero se guarda para análisis posterior.

---

## 🔄 Flujo de Trabajo Completo

### Fase 1: Entrenamiento (train_fleet.py)

1. Escanea `src/config/assets/` para encontrar activos
2. Para cada activo:
   - Descarga datos históricos
   - Calcula características técnicas
   - Ejecuta optimización Optuna (200 trials)
   - Aplica validación robusta (4 capas)
   - Guarda modelo si pasa validación
3. Genera reporte consolidado en `reports/FLEET_PERFORMANCE_SUMMARY.csv`

### Fase 2: Trading en Vivo (run_portfolio.py)

1. Carga modelos entrenados desde `models/`
2. Para cada activo:
   - Obtiene datos de mercado en tiempo real
   - Calcula características técnicas actualizadas
   - Genera predicción con modelo
   - Ejecuta orden si corresponde
3. Consolida resultados y envía notificación por Telegram

### Fase 3: Auditoría (audit_fleet.py)

1. Evalúa rendimiento de todos los modelos
2. Genera reportes de métricas
3. Identifica modelos que requieren re-entrenamiento

---

## 🎯 Ventajas del Sistema

### 1. Validación Robusta
- **4 capas de validación** previenen overfitting
- **Hard Holdout** simula datos completamente nuevos
- **Walk-Forward CV** valida en múltiples períodos temporales

### 2. Gestión de Riesgo Inteligente
- **Salida híbrida** protege ganancias tempranas
- **Tamaño de posición dinámico** ajusta según volatilidad
- **Break-Even** garantiza ganancias mínimas

### 3. Escalabilidad
- **Arquitectura modular** permite agregar nuevos activos fácilmente
- **Ejecución paralela** para múltiples activos
- **Configuración centralizada** por activo

### 4. Transparencia
- **Logging completo** de todas las operaciones
- **Reportes detallados** de rendimiento
- **Notificaciones en tiempo real** por Telegram

---

## 📚 Referencias Técnicas

- **XGBoost**: https://xgboost.readthedocs.io/
- **Optuna**: https://optuna.org/
- **pandas-ta**: https://github.com/twopirllc/pandas-ta
- **Walk-Forward Analysis**: Prado, M. L. (2018). "Advances in Financial Machine Learning"
- **Time Series Cross-Validation**: Bergmeir, C., & Benítez, J. M. (2012). "On the use of cross-validation for time series predictor evaluation"

---

**Documentación Técnica v2.0**  
*Última actualización: Enero 2026*












