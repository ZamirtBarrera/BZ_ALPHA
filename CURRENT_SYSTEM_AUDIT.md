# CURRENT_SYSTEM_AUDIT.md

**Date:** Generated on audit execution  
**Auditor Role:** Senior Code Auditor & Technical Lead  
**Scope:** Comprehensive audit of `src/strategies/btc_swing_v1/` and `config/assets/btc_usd.py`

---

## 1. FEATURE ENGINEERING & INDICATORS

### 1.1 Technical Indicators Calculated in `feature_engineering.py`

The `feature_engineering.py` module calculates **13 technical indicators** using `pandas-ta`:

| # | Indicator | Calculation Method | Parameters | Purpose |
|---|-----------|-------------------|------------|---------|
| 1 | **SMA_20** | Simple Moving Average | length=20 | Short-term trend |
| 2 | **SMA_50** | Simple Moving Average | length=50 | Medium-term trend |
| 3 | **Return** | Percentage change | `Close.pct_change()` | Daily returns |
| 4 | **Volatility** | Rolling standard deviation | window=20 | 20-period volatility |
| 5 | **RSI** | Relative Strength Index | length=14 | Momentum oscillator |
| 6 | **ADX_14** | Average Directional Index | length=14 | Trend strength |
| 7 | **MACDh_12_26_9** | MACD Histogram | fast=12, slow=26, signal=9 | Trend momentum |
| 8 | **BBP_20_2.0_2.0** | Bollinger Bands %B | length=20, std=2 | Price position relative to bands |
| 9 | **STOCHk_14_3_3** | Stochastic Oscillator %K | k=14, d=3 | Momentum indicator |
| 10 | **ATR_14** | Average True Range | length=14 | Volatility measure |
| 11 | **Dist_SMA200** | Distance to SMA 200 | Calculated as `((Close - SMA_200) / SMA_200) * 100` | Long-term trend context |
| 12 | **BBW_20_2.0** | Bollinger Band Width | Derived from BBands | Volatility expansion/contraction |
| 13 | **ROC_10** | Rate of Change | length=10 | Short-term momentum |

**Note:** The module also calculates `SMA_200` internally but drops it after computing `Dist_SMA200`.

### 1.2 CRITICAL: Feature Usage Discrepancy Analysis

#### Features Enabled in `config/assets/btc_usd.py` (FEATURES list):

```python
FEATURES = [
    'SMA_20',           # ✅ ENABLED
    'SMA_50',           # ✅ ENABLED
    'Return',           # ✅ ENABLED
    'Volatility',       # ✅ ENABLED
    'RSI',              # ✅ ENABLED
    'ADX_14',           # ✅ ENABLED
    'MACDh_12_26_9',    # ✅ ENABLED
    'BBP_20_2.0_2.0',   # ✅ ENABLED
    'STOCHk_14_3_3',    # ✅ ENABLED
    'ATR_14',           # ✅ ENABLED
    'Dist_SMA200',      # ✅ ENABLED
    'BBW_20_2.0',       # ✅ ENABLED
    'ROC_10'            # ✅ ENABLED
]
```

**Total Features Enabled: 13**

#### Features Calculated but NOT Used in Model (per `feature_engineering.py` docstring):

According to the module's docstring (lines 7-26), the model is supposed to use only **10 features** (v2.1), with 3 calculated but unused:

- ❌ **ATR_14**: Documented as "SOLO para gestión de riesgo dinámico" (only for dynamic risk management)
- ❌ **BBW_20_2.0**: Documented as "NO usado en v3.3"
- ❌ **ROC_10**: Documented as "NO usado en v3.3"

#### ⚠️ DISCREPANCY IDENTIFIED:

**CRITICAL FINDING:** There is a **documentation mismatch** between:
- **`feature_engineering.py` docstring**: Claims model uses 10 features (v2.1)
- **`config/assets/btc_usd.py`**: Enables ALL 13 features (v3.5)

**Current State:** The configuration file (`btc_usd.py`) enables all 13 features, meaning the model is **actually using all 13 features**, not 10 as documented in `feature_engineering.py`.

**Recommendation:** Update the docstring in `feature_engineering.py` to reflect v3.5 reality (13 features enabled) OR verify if the model should indeed use only 10 features and update the config accordingly.

### 1.3 Additional Features Used Outside Model Training

- **ATR_14**: Used in backtester for dynamic risk management (Guardian of Risk v3.0)
- **SMA_20**: Used in backtester for asymmetric exit logic (v3.5)

---

## 2. MACHINE LEARNING STACK (XGBoost)

### 2.1 Model Type

**Model:** `XGBClassifier` (Binary Classification)

- **Objective:** `binary:logistic`
- **Evaluation Metric:** `logloss`
- **Task:** Binary classification (0 = No buy, 1 = Buy)

**Location:** `src/strategies/btc_swing_v1/model_trainer.py` (function: `entrenar_modelo_xgboost`)

### 2.2 Input Features Expected by Model

The model expects the features specified in `asset_config.FEATURES`:

**Current Configuration (13 features):**
1. `SMA_20`
2. `SMA_50`
3. `Return`
4. `Volatility`
5. `RSI`
6. `ADX_14`
7. `MACDh_12_26_9`
8. `BBP_20_2.0_2.0`
9. `STOCHk_14_3_3`
10. `ATR_14`
11. `Dist_SMA200`
12. `BBW_20_2.0`
13. `ROC_10`

**Feature Validation:** The model trainer validates that all features exist in the training data and handles missing values by dropping rows with NaN.

### 2.3 Training Methodology

- **Walk-Forward Analysis:** Model is retrained on rolling windows
- **Training Window:** 365 days (configurable via `TRAIN_WINDOW_SIZE`)
- **Test Window:** 30 days (configurable via `TEST_WINDOW_SIZE`)
- **Time Series Split:** Uses `TimeSeriesSplit` to respect temporal order (no look-ahead bias)

---

## 3. HYPERPARAMETER OPTIMIZATION (Optuna)

### 3.1 Optimization Framework

**Tool:** Optuna v3.4 (Multi-Objective Optimization)

**Algorithm:** MOTPE (Multi-Objective Tree-structured Parzen Estimator)

**Objectives (Maximized Simultaneously):**
1. **Sharpe Ratio** (60% weight in final selection)
2. **Total Return** (40% weight in final selection)

**Result:** Pareto Frontier with optimal risk-return combinations

### 3.2 Hyperparameters Being Optimized

The following XGBoost hyperparameters are tuned by Optuna:

| Parameter | Type | Range | Step/Notes |
|-----------|------|-------|------------|
| `n_estimators` | Integer | 50 - 300 | step=50 |
| `max_depth` | Integer | 3 - 10 | - |
| `learning_rate` | Float (log) | 0.01 - 0.3 | log scale |
| `subsample` | Float | 0.6 - 1.0 | - |
| `colsample_bytree` | Float | 0.6 - 1.0 | - |
| `min_child_weight` | Integer | 1 - 10 | - |
| `gamma` | Float | 0.0 - 0.5 | Regularization |
| `reg_alpha` | Float | 0.0 - 1.0 | L1 regularization |
| `reg_lambda` | Float | 0.0 - 1.0 | L2 regularization |

**Total Hyperparameters Optimized: 9**

### 3.3 Dynamic Logic Parameters Optimized

#### ⚠️ CRITICAL: ADX Threshold Optimization

**Parameter:** `adx_threshold`

- **Type:** Integer
- **Range:** 10 - 40
- **Step:** 5
- **Purpose:** Filter entry signals based on trend strength
- **Location:** `hyperparameter_optimizer.py` (line 66)

**How It Works:**
- During optimization, Optuna tests different ADX threshold values
- In the objective function, entry signals are filtered: only signals with `ADX_14 >= adx_threshold` are executed
- This threshold is **optimized dynamically** by Optuna, not hardcoded

**Implementation Details:**
- The `adx_threshold` is included in the `params` dictionary returned by Optuna
- It is passed to the backtester via `params_optimizados` dictionary
- The backtester uses this threshold to filter entry signals (see `backtester.py` lines 402-408)

**Other Dynamic Logic:**
- **Trailing Stop Loss (TSL):** Fixed at 20% (not optimized by Optuna, but configurable)
- **Risk Factor:** Dynamic based on ATR quantiles (not optimized, but adaptive)

---

## 4. TRADING LOGIC & FILTERS (Backtester)

### 4.1 Entry Rules

**Primary Condition:** `Signal == 1` (Model prediction = Buy)

**Active Filters Applied (in order):**

1. **Sunday Filter** (Day-of-Week Filter)
   - **Logic:** Prohibits buying on Sundays (`dia_semana == 6`)
   - **Location:** `backtester.py` lines 534-540
   - **Rationale:** Avoid low-liquidity weekend trading

2. **ADX Filter** (Trend Strength Filter)
   - **Logic:** Only enter if `ADX_14 >= adx_threshold`
   - **Threshold:** Dynamically optimized by Optuna (range: 10-40)
   - **Location:** `backtester.py` lines 544-571
   - **Rationale:** Only trade in strong trending markets

**Entry Execution:**
- Position size determined by dynamic risk management (ATR-based)
- Risk factors: 5% (high volatility), 10% (normal), 12% (low volatility)

### 4.2 Exit Rules

**Asymmetric Exit Logic (v3.5):**

The exit logic is **more strict** than entry to let winners run:

**Exit Conditions (OR logic):**
1. **Trailing Stop Loss (TSL) Activated:**
   - `precio_actual < (precio_maximo_trade * (1 - TRAILING_STOP_PCT))`
   - TSL = 20% (0.20)

2. **Signal 0 + Price Below SMA_20:**
   - `signal == 0 AND precio_actual < SMA_20`
   - This is the "asymmetric" part: even if signal turns to 0, position is held if price is above SMA_20

**Location:** `backtester.py` lines 456-525

**Philosophy:** 
- Entry: Strict (requires signal + filters)
- Exit: More patient (requires TSL OR signal reversal + price confirmation)

### 4.3 Active Filters Summary

| Filter | Type | Status | Configuration |
|--------|------|--------|---------------|
| **Sunday Filter** | Entry Filter | ✅ Active | Blocks Sunday trades |
| **ADX Filter** | Entry Filter | ✅ Active | Threshold: 10-40 (optimized) |
| **Trailing Stop Loss** | Exit Protection | ✅ Active | 20% from peak |
| **Dynamic Risk Management** | Position Sizing | ✅ Active | ATR-based (5%, 10%, 12%) |
| **Asymmetric Exit Logic** | Exit Strategy | ✅ Active | Signal 0 + SMA_20 confirmation |

### 4.4 Stop Loss Types

**Trailing Stop Loss (TSL):**
- **Type:** Trailing (moves up, never down)
- **Percentage:** 20% from highest price in trade
- **Activation:** Triggers immediate exit
- **Location:** `backtester.py` line 457

**No Fixed Stop Loss:** The system does not use a fixed stop loss (e.g., -5% from entry). Only TSL is used.

### 4.5 Risk Management

**Guardian of Risk v3.0:**
- **Method:** Dynamic position sizing based on ATR quantiles
- **Logic:**
  - ATR > 75th percentile (High Volatility) → Risk Factor: 5%
  - ATR < 25th percentile (Low Volatility) → Risk Factor: 12%
  - ATR in normal range → Risk Factor: 10%
- **Location:** `backtester.py` lines 583-628
- **Look-ahead Prevention:** Uses only historical data up to current date for quantile calculation

---

## 5. PROJECT STRUCTURE

### 5.1 File Hierarchy

```
BZ_ALPHA/
├── src/
│   ├── strategies/
│   │   └── btc_swing_v1/
│   │       ├── feature_engineering.py      # Technical indicators calculation
│   │       ├── hyperparameter_optimizer.py # Optuna multi-objective optimization
│   │       ├── model_trainer.py            # XGBoost training & prediction
│   │       └── backtester.py               # Walk-Forward Analysis & Backtesting
│   ├── core/
│   │   ├── data_manager.py                 # Data fetching & management
│   │   ├── logger_config.py                # Logging configuration
│   │   └── pipeline/
│   │       └── orchestrator.py             # Pipeline orchestration
│   └── analysis/
│       └── forensic_tool.py                # Analysis tools
├── config/
│   └── assets/
│       └── btc_usd.py                      # Asset configuration
└── main.py                                 # Entry point
```

### 5.2 Main Module Responsibilities

#### `feature_engineering.py`
- **Responsibility:** Calculate 13 technical indicators from OHLCV data
- **Input:** DataFrame with OHLCV columns
- **Output:** DataFrame with technical features + Target column
- **Dependencies:** `pandas`, `pandas-ta`

#### `hyperparameter_optimizer.py`
- **Responsibility:** Multi-objective hyperparameter optimization using Optuna
- **Input:** Training data, feature list, target column
- **Output:** Dictionary of optimized hyperparameters (including `adx_threshold`)
- **Dependencies:** `optuna`, `xgboost`, `sklearn`

#### `model_trainer.py`
- **Responsibility:** Train XGBoost models using Walk-Forward Analysis
- **Functions:**
  - `entrenar_modelo_xgboost()`: Train XGBoost classifier
  - `predecir_ventana()`: Generate predictions for test window
  - `guardar_modelo()` / `cargar_modelo()`: Model persistence
- **Dependencies:** `xgboost`, `sklearn`, `joblib`

#### `backtester.py`
- **Responsibility:** Execute Walk-Forward Analysis and simulate trading
- **Functions:**
  - `ejecutar_walk_forward_analysis()`: Generate out-of-sample predictions
  - `ejecutar_backtesting()`: Simulate trading with TSL and filters
  - `calcular_metricas_rendimiento()`: Calculate performance metrics
- **Dependencies:** `pandas`, `matplotlib`

#### `config/assets/btc_usd.py`
- **Responsibility:** Centralize all configuration parameters
- **Contains:**
  - Feature list (13 features)
  - Model selection (XGBoost)
  - Walk-Forward parameters (365/30 days)
  - Trading parameters (TSL, costs, etc.)

### 5.3 Pipeline Flow

1. **Data Loading** → `data_manager.py`
2. **Feature Engineering** → `feature_engineering.py`
3. **Hyperparameter Optimization** → `hyperparameter_optimizer.py` (Optuna)
4. **Walk-Forward Analysis** → `backtester.py` → `model_trainer.py`
5. **Backtesting** → `backtester.py`
6. **Results & Reporting** → Logs, charts, CSV files

---

## 6. SUMMARY: CURRENT TECHNICAL STATE

### 6.1 Feature Engineering
- ✅ **13 technical indicators** calculated
- ✅ **13 features** enabled in configuration (v3.5)
- ⚠️ **Documentation mismatch:** `feature_engineering.py` docstring claims 10 features (v2.1), but config uses 13
- ✅ ATR_14 used for both model input AND dynamic risk management
- ✅ SMA_20 used for both model input AND asymmetric exit logic

### 6.2 Machine Learning
- ✅ **Model Type:** XGBClassifier (Binary Classification)
- ✅ **Features:** 13 input features (all enabled)
- ✅ **Training:** Walk-Forward Analysis (365-day training, 30-day test windows)
- ✅ **No Look-ahead Bias:** Predictions shifted by 1 period

### 6.3 Hyperparameter Optimization
- ✅ **Framework:** Optuna v3.4 (Multi-Objective)
- ✅ **Objectives:** Maximize Sharpe Ratio (60%) + Total Return (40%)
- ✅ **9 XGBoost parameters** optimized
- ✅ **1 Dynamic Logic parameter** optimized: `adx_threshold` (10-40, step 5)
- ✅ **Result:** Pareto Frontier with optimal solutions

### 6.4 Trading Logic
- ✅ **Entry:** Signal=1 + Sunday Filter + ADX Filter
- ✅ **Exit:** TSL (20%) OR (Signal=0 AND Price < SMA_20) - Asymmetric Logic v3.5
- ✅ **Risk Management:** Dynamic position sizing (ATR-based: 5%, 10%, 12%)
- ✅ **Stop Loss:** Trailing Stop Loss only (20%, no fixed stop)
- ✅ **Costs:** 0.1% transaction costs included

### 6.5 Project Architecture
- ✅ **Modular Design:** Clear separation of concerns
- ✅ **Configuration-Driven:** Centralized config in `btc_usd.py`
- ✅ **Pipeline Orchestration:** Structured workflow via `orchestrator.py`
- ✅ **Logging:** Comprehensive logging system
- ✅ **Walk-Forward Analysis:** Proper out-of-sample testing

### 6.6 Key Findings for Lead Architect

**✅ Strengths:**
1. Multi-objective optimization balances risk and return
2. Asymmetric exit logic allows winners to run
3. Dynamic risk management adapts to volatility regimes
4. No look-ahead bias in predictions
5. Comprehensive filtering (Sunday, ADX) reduces false signals

**⚠️ Issues Identified:**
1. **Documentation Mismatch:** `feature_engineering.py` docstring outdated (claims 10 features, but 13 are used)
2. **ADX Threshold Optimization:** Dynamic parameter optimized by Optuna (good), but threshold range (10-40) may need validation
3. **Feature Redundancy:** Some features may be correlated (e.g., Volatility and ATR, BBW and ATR)

**🔧 Recommendations:**
1. Update `feature_engineering.py` docstring to reflect v3.5 (13 features)
2. Consider feature importance analysis to identify redundant features
3. Validate ADX threshold range (10-40) with domain expertise
4. Consider adding feature selection step before model training
5. Document the rationale for asymmetric exit logic in code comments

---

**End of Audit Report**



