# 🏗️ BZ Alpha - System Architecture
## Manual Técnico de Arquitectura del Sistema

**Versión:** 1.0  
**Fecha:** 2026-02-05  
**Autor:** Senior Software Architect  
**Propósito:** Documentación técnica para mantenimiento y operación del software

---

## 1. Mapa del Proyecto

### 1.1 Estructura de Directorios

```
BZ_ALPHA/
├── src/                          # Código fuente principal
│   ├── core/                     # Módulos core del sistema
│   │   ├── pipeline/             # Pipeline de entrenamiento (6 pasos)
│   │   │   ├── orchestrator.py   # Orquestador principal
│   │   │   ├── step_01_data.py   # Paso 1: Descarga de datos
│   │   │   ├── step_02_features.py # Paso 2: Feature engineering
│   │   │   ├── step_03_optimize.py  # Paso 3: Optimización Optuna
│   │   │   ├── step_04_wfa.py    # Paso 4: Walk-Forward Analysis
│   │   │   ├── step_05_tsl.py    # Paso 5: Optimización TSL
│   │   │   └── step_06_train.py  # Paso 6: Entrenamiento final
│   │   ├── data_manager.py       # Gestor de datos (yfinance + caché)
│   │   ├── risk_manager.py       # Gestor de riesgo (Smart Scale)
│   │   ├── logger_config.py      # Configuración de logging
│   │   ├── broker_connection.py  # Conexión con broker (Alpaca)
│   │   └── notifications.py       # Notificaciones (Telegram)
│   │
│   ├── strategies/               # Estrategias de trading
│   │   └── btc_swing_v1/         # Estrategia principal (Swing Trading)
│   │       ├── feature_engineering.py  # Generación de ~35 características
│   │       ├── feature_selector.py     # RFE (selección de features)
│   │       ├── model_trainer.py        # Entrenamiento XGBoost
│   │       ├── hyperparameter_optimizer.py # Optimización Optuna
│   │       └── backtester.py           # Backtesting y Walk-Forward
│   │
│   ├── config/                   # Configuración del sistema
│   │   ├── settings.py           # Configuración central (ACTIVE_TICKERS)
│   │   └── assets/               # Configuraciones por activo
│   │       ├── btc_usd.py        # Configuración BTC-USD
│   │       ├── eth_usd.py        # Configuración ETH-USD
│   │       └── ...                # Otros activos
│   │
│   ├── live_bot/                 # Bot de trading en vivo
│   │   ├── controller.py         # Controlador principal
│   │   ├── analyzer.py           # Análisis y predicción
│   │   ├── trader.py             # Ejecución de órdenes
│   │   └── data_manager.py       # Gestión de datos en vivo
│   │
│   ├── utils/                    # Utilidades
│   │   ├── market_utils.py       # Utilidades de mercado
│   │   ├── clean_project.py      # Limpieza de proyecto
│   │   └── purge_assets.py      # Purga de activos
│   │
│   └── analysis/                 # Análisis y herramientas
│       └── forensic_tool.py      # Herramientas forenses
│
├── data/                         # Datos históricos (CSV caché)
│   ├── BTC-USD_data.csv
│   ├── ETH-USD_data.csv
│   └── ...
│
├── models/                       # Modelos entrenados
│   ├── bz_alpha_model_BTC-USD.joblib
│   ├── bz_alpha_model_ETH-USD.joblib
│   └── ...
│
├── reports/                      # Reportes y resultados
│   ├── trade_log_BTC-USD.csv
│   ├── LAB_PERFORMANCE_SUMMARY.csv
│   └── ...
│
├── logs/                         # Logs del sistema
│   ├── bz_alpha.log
│   ├── train_fleet.log
│   └── ...
│
├── main.py                       # Punto de entrada principal
├── train_fleet.py                # Entrenador de flota (MLOps)
├── audit_lab.py                  # Auditor de laboratorio
├── run_portfolio.py              # Ejecutor de portafolio en vivo
├── requirements.txt              # Dependencias Python
└── README.md                     # Documentación general
```

### 1.2 Descripción de Directorios Clave

#### `src/core/`
**Propósito:** Módulos core del sistema que son compartidos por todas las estrategias.

**Componentes:**
- **`pipeline/`**: Pipeline de entrenamiento modular (6 pasos)
- **`data_manager.py`**: Descarga de datos con caché local (yfinance)
- **`risk_manager.py`**: Gestión de capital (Smart Scale)
- **`logger_config.py`**: Sistema de logging centralizado
- **`broker_connection.py`**: Conexión con broker (Alpaca API)
- **`notifications.py`**: Notificaciones (Telegram)

#### `src/strategies/`
**Propósito:** Estrategias de trading implementadas.

**Estrategia Principal: `btc_swing_v1`**
- **`feature_engineering.py`**: Genera ~35 características técnicas
- **`feature_selector.py`**: RFE para seleccionar mejores 20 features
- **`model_trainer.py`**: Entrenamiento XGBoost con Asymmetric Focal Loss
- **`hyperparameter_optimizer.py`**: Optimización con Optuna
- **`backtester.py`**: Backtesting y Walk-Forward Analysis

#### `src/config/`
**Propósito:** Configuración centralizada del sistema.

**Archivos:**
- **`settings.py`**: Lista maestra de activos (`ACTIVE_TICKERS`)
- **`assets/`**: Configuración individual por activo (TICKER, FEATURES, etc.)

#### `src/live_bot/`
**Propósito:** Bot de trading en vivo (Paper Trading / Live Trading).

**Componentes:**
- **`controller.py`**: Controlador principal del bot
- **`analyzer.py`**: Análisis de mercado y generación de señales
- **`trader.py`**: Ejecución de órdenes (compra/venta)
- **`data_manager.py`**: Gestión de datos en tiempo real

---

## 2. Flujos de Datos

### 2.1 Flujo de Entrenamiento (Pipeline)

**Archivo:** `main.py` → `src/core/pipeline/orchestrator.py`

```
┌─────────────────────────────────────────────────────────────┐
│                    PIPELINE DE ENTRENAMIENTO                  │
└─────────────────────────────────────────────────────────────┘

1. PASO 1: Descarga de Datos (step_01_data.py)
   ┌─────────────────────────────────────────┐
   │ yfinance → data_manager.py → CSV caché  │
   │                                          │
   │ Input:  TICKER, FECHA_INICIO, FECHA_FIN │
   │ Output: DataFrame OHLCV                  │
   └─────────────────────────────────────────┘
                    ↓
2. PASO 2: Feature Engineering (step_02_features.py)
   ┌─────────────────────────────────────────┐
   │ feature_engineering.py                  │
   │                                          │
   │ Input:  DataFrame OHLCV                 │
   │ Output: DataFrame con ~35 características│
   │         (Tendencia, Momentum, Volatilidad, Volumen) │
   └─────────────────────────────────────────┘
                    ↓
3. PASO 3: Optimización (step_03_optimize.py)
   ┌─────────────────────────────────────────┐
   │ hyperparameter_optimizer.py (Optuna)    │
   │                                          │
   │ Input:  DataFrame con features          │
   │ Output: best_params (hiperparámetros)    │
   └─────────────────────────────────────────┘
                    ↓
4. PASO 4: Walk-Forward Analysis (step_04_wfa.py)
   ┌─────────────────────────────────────────┐
   │ backtester.py (Walk-Forward)           │
   │                                          │
   │ Input:  DataFrame, best_params         │
   │ Output: predicciones_consolidadas       │
   └─────────────────────────────────────────┘
                    ↓
5. PASO 5: Optimización TSL (step_05_tsl.py)
   ┌─────────────────────────────────────────┐
   │ Optimización de Trailing Stop Loss     │
   │                                          │
   │ Input:  predicciones, datos            │
   │ Output: tsl_optimizado                 │
   └─────────────────────────────────────────┘
                    ↓
6. PASO 6: Entrenamiento Final (step_06_train.py)
   ┌─────────────────────────────────────────┐
   │ model_trainer.py                        │
   │                                          │
   │ Input:  DataFrame, best_params          │
   │ Output: modelo.joblib + metadata        │
   └─────────────────────────────────────────┘
```

### 2.2 Flujo de Trading en Vivo

**Archivo:** `run_portfolio.py` → `src/live_bot/controller.py`

```
┌─────────────────────────────────────────────────────────────┐
│                    FLUJO DE TRADING EN VIVO                  │
└─────────────────────────────────────────────────────────────┘

1. INICIALIZACIÓN
   ┌─────────────────────────────────────────┐
   │ LiveTradingBot.inicializar()           │
   │                                          │
   │ - Cargar modelo entrenado               │
   │ - Conectar con broker (Alpaca)         │
   │ - Verificar posición actual            │
   └─────────────────────────────────────────┘
                    ↓
2. ANÁLISIS (analyzer.py)
   ┌─────────────────────────────────────────┐
   │ - Descargar datos actuales (yfinance)  │
   │ - Calcular features técnicas            │
   │ - Generar predicción (modelo)            │
   │ - Aplicar umbral optimizado             │
   └─────────────────────────────────────────┘
                    ↓
3. DECISIÓN
   ┌─────────────────────────────────────────┐
   │ - Señal > Umbral? → COMPRA              │
   │ - En posición + TSL activado? → VENTA   │
   │ - En posición + Break-Even? → VENTA     │
   │ - En posición + Señal 0? → VENTA        │
   └─────────────────────────────────────────┘
                    ↓
4. EJECUCIÓN (trader.py)
   ┌─────────────────────────────────────────┐
   │ - Calcular tamaño posición (Smart Scale)│
   │ - Ejecutar orden (Alpaca API)          │
   │ - Actualizar posición                   │
   └─────────────────────────────────────────┘
```

### 2.3 Flujo de Datos: yfinance → Modelo → Señal

**Detalle del flujo completo:**

```
┌─────────────────────────────────────────────────────────────┐
│              FLUJO: yfinance → Feature → Model → Signal     │
└─────────────────────────────────────────────────────────────┘

1. FUENTE DE DATOS
   ┌─────────────────────────────────────────┐
   │ yfinance (yf.download)                  │
   │                                          │
   │ Descarga: OHLCV histórico               │
   │ Guarda en: data/{TICKER}_data.csv       │
   └─────────────────────────────────────────┘
                    ↓
2. FEATURE ENGINEERING
   ┌─────────────────────────────────────────┐
   │ feature_engineering.py                  │
   │                                          │
   │ Input:  OHLCV (Open, High, Low, Close, Volume) │
   │                                          │
   │ Proceso:                                 │
   │ - Indicadores de Tendencia (11)         │
   │ - Indicadores de Momentum (8)           │
   │ - Indicadores de Volatilidad (13)       │
   │ - Indicadores de Volumen (8)            │
   │                                          │
   │ Output: DataFrame con ~35 características│
   └─────────────────────────────────────────┘
                    ↓
3. FEATURE SELECTION (RFE)
   ┌─────────────────────────────────────────┐
   │ feature_selector.py                     │
   │                                          │
   │ Input:  ~35 características              │
   │ Proceso: Recursive Feature Elimination  │
   │ Output: 20 mejores características      │
   └─────────────────────────────────────────┘
                    ↓
4. MODELO (XGBoost)
   ┌─────────────────────────────────────────┐
   │ model_trainer.py                        │
   │                                          │
   │ Input:  20 características seleccionadas │
   │ Proceso: XGBoost con Asymmetric Focal Loss │
   │ Output: Probabilidades [Neutral, Long, Short] │
   └─────────────────────────────────────────┘
                    ↓
5. SEÑAL
   ┌─────────────────────────────────────────┐
   │ analyzer.py                             │
   │                                          │
   │ Input:  proba[Long]                     │
   │ Proceso: proba[Long] >= umbral_optimizado │
   │ Output: Señal = 1 (COMPRA) o 0 (NO COMPRA) │
   └─────────────────────────────────────────┘
```

---

## 3. Componentes Principales

### 3.1 Pipeline de Entrenamiento

**Ubicación:** `src/core/pipeline/orchestrator.py`

**Función Principal:**
```python
ejecutar_pipeline_completo(asset_config, strategy_modules)
```

**Pasos:**
1. **Paso 1:** Descarga de datos (yfinance → CSV caché)
2. **Paso 2:** Feature engineering (~35 características)
3. **Paso 3:** Optimización de hiperparámetros (Optuna)
4. **Paso 4:** Walk-Forward Analysis (validación temporal)
5. **Paso 5:** Optimización de TSL (Trailing Stop Loss)
6. **Paso 6:** Entrenamiento final (modelo + metadata)

### 3.2 Feature Engineering

**Ubicación:** `src/strategies/btc_swing_v1/feature_engineering.py`

**Clase Principal:** `FeatureEngineer`

**Métodos:**
- `_add_trend_indicators()`: 11 indicadores de tendencia
- `_add_momentum_indicators()`: 8 indicadores de momentum
- `_add_volatility_indicators()`: 13 indicadores de volatilidad
- `_add_volume_indicators()`: 8 indicadores de volumen
- `generate_features()`: Método principal que orquesta todo

**Output:** DataFrame con ~35 características técnicas

### 3.3 Model Trainer

**Ubicación:** `src/strategies/btc_swing_v1/model_trainer.py`

**Función Principal:**
```python
entrenar_modelo_xgboost(datos, fecha_inicio_train, fecha_fin_train, ...)
```

**Características:**
- XGBoost con clasificación ternaria (0=Neutral, 1=Long, 2=Short)
- Asymmetric Focal Loss (penalización 2.0x de falsos positivos)
- Optimización de umbral (maximiza Precision)
- RFE para selección de features

**Output:** Modelo XGBoost guardado en `models/bz_alpha_model_{TICKER}.joblib`

### 3.4 Backtester

**Ubicación:** `src/strategies/btc_swing_v1/backtester.py`

**Función Principal:**
```python
ejecutar_backtesting(datos_completos, predicciones, ticker, ...)
```

**Características:**
- Walk-Forward Analysis (sin look-ahead bias)
- TSL dinámico basado en ATR
- Break-Even automático (ROI > 5% → +1%)
- Gestión de riesgo dinámica (ATR-based)

**Output:** Métricas de rendimiento + CSV de trades

### 3.5 Live Trading Bot

**Ubicación:** `src/live_bot/controller.py`

**Clase Principal:** `LiveTradingBot`

**Métodos:**
- `inicializar()`: Carga modelo, conecta con broker
- `ejecutar_iteracion()`: Análisis → Decisión → Ejecución
- `analizar_mercado()`: Genera predicción
- `gestionar_posicion()`: Ejecuta compra/venta

---

## 4. Configuración

### 4.1 Configuración Central

**Archivo:** `src/config/settings.py`

**Variables Principales:**
```python
# Lista maestra de activos activos
ACTIVE_TICKERS = CRYPTO_ARMY_15 + STOCKS_CRAZY_5

# Ejército Cripto (15 activos)
CRYPTO_ARMY_15 = [
    'BTC-USD', 'ETH-USD', 'XRP-USD', 'DOGE-USD', 'LINK-USD', 
    'FTM-USD', 'SOL-USD', 'BNB-USD', 'RNDR-USD', 'AVAX-USD', 
    'TRX-USD', 'LTC-USD', 'INJ-USD', 'MATIC-USD', 'NEAR-USD'
]

# Acciones "Locas" (5 activos)
STOCKS_CRAZY_5 = ['MSTR', 'MARA', 'COIN', 'TSLA', 'NVDA']
```

### 4.2 Configuración por Activo

**Ubicación:** `src/config/assets/{activo}.py`

**Estructura Típica:**
```python
# Ticker del activo
TICKER = 'BTC-USD'

# Rango de fechas
FECHA_INICIO = '2017-01-01'
FECHA_FIN = datetime.now().strftime('%Y-%m-%d')

# Walk-Forward Analysis
TRAIN_WINDOW_SIZE = 365  # Días de entrenamiento
TEST_WINDOW_SIZE = 30    # Días de prueba

# Modelo
MODELO_A_USAR = 'XGBoost'

# Características técnicas
FEATURES = [
    'SMA_20', 'SMA_50', 'Return', 'Volatility', 'RSI',
    'ADX_14', 'MACDh_12_26_9', 'BBP_20_2.0_2.0', ...
]

# Variable objetivo
TARGET = 'Target'
```

### 4.3 Cómo Agregar un Activo Nuevo

**Paso 1: Crear archivo de configuración**

Crear `src/config/assets/{activo}.py`:
```python
"""
BZ Alpha - Configuración para {ACTIVO}
"""

from datetime import datetime

TICKER = '{TICKER}'
FECHA_INICIO = '2017-01-01'
FECHA_FIN = datetime.now().strftime('%Y-%m-%d')

TRAIN_WINDOW_SIZE = 365
TEST_WINDOW_SIZE = 30

MODELO_A_USAR = 'XGBoost'

FEATURES = [
    'SMA_20', 'SMA_50', 'Return', 'Volatility', 'RSI',
    'ADX_14', 'MACDh_12_26_9', 'BBP_20_2.0_2.0',
    'STOCHk_14_3_3', 'ATR_14', 'Dist_SMA200',
    'BBW_20_2.0', 'ROC_10'
]

TARGET = 'Target'
```

**Paso 2: Agregar a configuración central**

Editar `src/config/settings.py`:
```python
# Agregar el ticker a la lista correspondiente
CRYPTO_ARMY_15 = [
    # ... activos existentes ...
    'NUEVO-USD',  # ← Agregar aquí
]

# O si es acción:
STOCKS_CRAZY_5 = [
    # ... activos existentes ...
    'NUEVO',  # ← Agregar aquí
]
```

**Paso 3: Entrenar el modelo**

```bash
python train_fleet.py
```

O entrenar solo el nuevo activo:
```bash
python main.py --asset nuevo_usd --strategy btc_swing_v1 --mode backtest
```

---

## 5. Scripts Principales

### 5.1 `main.py`

**Propósito:** Punto de entrada principal para entrenamiento individual.

**Uso:**
```bash
python main.py --asset btc_usd --strategy btc_swing_v1 --mode backtest
```

**Flujo:**
1. Carga configuración del activo
2. Carga módulos de la estrategia
3. Ejecuta pipeline completo (6 pasos)
4. Guarda modelo entrenado

### 5.2 `train_fleet.py`

**Propósito:** Entrenar modelos para todos los activos de forma desatendida (MLOps).

**Uso:**
```bash
python train_fleet.py
```

**Flujo:**
1. Escanea `src/config/assets/` para encontrar activos
2. Para cada activo:
   - Limpia archivos residuales
   - Ejecuta `main.py --asset {activo}`
   - Extrae métricas post-entrenamiento
3. Genera resumen consolidado

**Output:**
- Modelos entrenados en `models/`
- Logs en `logs/train_fleet.log`

### 5.3 `audit_lab.py`

**Propósito:** Auditar rendimiento de modelos del laboratorio.

**Uso:**
```bash
python audit_lab.py                    # Audita activos del lab por defecto
python audit_lab.py --asset ftm_usd    # Audita solo FTM
python audit_lab.py --assets ftm_usd,rndr_usd  # Audita múltiples
```

**Flujo:**
1. Carga modelo entrenado
2. Descarga datos actualizados
3. Calcula features
4. Genera predicciones
5. Ejecuta backtesting
6. Genera reporte consolidado

**Output:**
- `reports/LAB_PERFORMANCE_SUMMARY.csv`

### 5.4 `run_portfolio.py`

**Propósito:** Ejecutar trading en vivo para todo el portafolio.

**Uso:**
```bash
python run_portfolio.py              # Ejecutar una vez
python run_portfolio.py --loop       # Modo bucle 24/7
python run_portfolio.py --live       # Cuenta real (¡CUIDADO!)
```

**Flujo:**
1. Escanea `src/config/assets/` para encontrar activos
2. Para cada activo:
   - Inicializa `LiveTradingBot`
   - Ejecuta análisis y decisión
   - Ejecuta orden si es necesario
3. Consolida resultados
4. Envía mensaje a Telegram

---

## 6. Gestión de Datos

### 6.1 Sistema de Caché Local

**Archivo:** `src/core/data_manager.py`

**Estrategia:**
1. **Prioridad 1:** Cargar desde CSV local (`data/{TICKER}_data.csv`)
2. **Prioridad 2:** Si datos desactualizados (>1 día), descargar de yfinance
3. **Prioridad 3:** Si descarga falla, usar datos locales desactualizados

**Ventajas:**
- Evita timeouts de red
- Acelera ejecuciones repetidas
- Resiliente a fallos de API

### 6.2 Almacenamiento de Modelos

**Ubicación:** `models/`

**Formato:** `bz_alpha_model_{TICKER}.joblib`

**Contenido:**
```python
{
    'modelo': XGBClassifier,
    'metadata': {
        'best_threshold': 0.520,
        'best_params_optuna': {...},
        'fecha_entrenamiento': '2025-01-14',
        ...
    },
    'features': ['SMA_20', 'SMA_50', ...],
    'target': 'Target'
}
```

### 6.3 Reportes

**Ubicación:** `reports/`

**Archivos:**
- `trade_log_{TICKER}.csv`: Historial de trades por activo
- `LAB_PERFORMANCE_SUMMARY.csv`: Resumen de laboratorio
- `FLEET_PERFORMANCE_SUMMARY.csv`: Resumen de flota

---

## 7. Logging y Monitoreo

### 7.1 Sistema de Logging

**Archivo:** `src/core/logger_config.py`

**Configuración:**
- **Nivel:** INFO por defecto
- **Archivos:** `logs/bz_alpha.log` (rotación automática)
- **Formato:** `[TIMESTAMP] - [MODULE] - LEVEL - MESSAGE`

### 7.2 Notificaciones

**Archivo:** `src/core/notifications.py`

**Canal:** Telegram Bot

**Eventos Notificados:**
- Inicio de entrenamiento
- Finalización exitosa
- Errores críticos
- Resumen de portafolio (en vivo)

**Configuración:**
- Variables de entorno: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`

---

## 8. Dependencias Principales

**Archivo:** `requirements.txt`

**Librerías Clave:**
- `pandas`: Manipulación de datos
- `numpy`: Cálculos numéricos
- `xgboost`: Modelo ML
- `yfinance`: Descarga de datos
- `pandas-ta`: Indicadores técnicos
- `optuna`: Optimización de hiperparámetros
- `alpaca-trade-api`: Broker API
- `python-telegram-bot`: Notificaciones

---

## 9. Convenciones de Código

### 9.1 Nomenclatura

- **Archivos:** `snake_case.py`
- **Clases:** `PascalCase`
- **Funciones:** `snake_case()`
- **Constantes:** `UPPER_SNAKE_CASE`

### 9.2 Estructura de Módulos

- Cada módulo tiene docstring con descripción
- Funciones principales documentadas con Args/Returns
- Logging consistente: `logger.info()`, `logger.error()`, etc.

### 9.3 Manejo de Errores

- Try-except con logging detallado
- Fallbacks cuando es posible (ej: datos locales si descarga falla)
- Códigos de salida apropiados (0=éxito, 1=error)

---

## 10. Extensibilidad

### 10.1 Agregar Nueva Estrategia

1. Crear directorio: `src/strategies/{nueva_estrategia}/`
2. Implementar módulos requeridos:
   - `feature_engineering.py`
   - `model_trainer.py`
   - `backtester.py`
3. Usar en `main.py`: `--strategy nueva_estrategia`

### 10.2 Agregar Nuevo Indicador

1. Agregar método en `feature_engineering.py`:
   ```python
   def _add_nuevo_indicador(self, df):
       df['NUEVO_INDICADOR'] = ...
       return df
   ```
2. Llamar en `generate_features()`
3. Agregar a `FEATURES` en configuraciones de activos

### 10.3 Agregar Nuevo Broker

1. Crear módulo: `src/core/broker_{nuevo}.py`
2. Implementar interfaz similar a `broker_connection.py`
3. Actualizar `live_bot/trader.py` para usar nuevo broker

---

**Fin del Documento**
