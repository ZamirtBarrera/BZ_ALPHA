# 📊 Estructura del Proyecto BZ Alpha

Bot de trading algorítmico con Machine Learning para Bitcoin (BTC-USD).

---

## 📁 Estructura de Carpetas y Archivos

### **Raíz del Proyecto (`BZ_ALPHA/`)**

#### **Scripts Principales**
- **`main.py`**: Script principal que orquesta el pipeline de backtesting/entrenamiento completo. Ejecuta Walk-Forward Analysis, optimización multi-objetivo con Optuna, y análisis de importancia de características.
- **`run_bot.py`**: Script para ejecutar el bot en modo de trading en vivo (paper trading). Mantiene el bot en ejecución continua con scheduler diario.
- **`simulate.py`**: Simulador de trading v3.0 que evalúa el rendimiento del modelo en los últimos N meses usando el modelo pre-entrenado.
- **`test_connection.py`**: Script de prueba para verificar la conexión con Alpaca Markets.

#### **Archivos de Configuración**
- **`requirements.txt`**: Lista las dependencias de Python del proyecto (pandas, numpy, yfinance, scikit-learn, xgboost, alpaca-py, optuna, etc.).
- **`BTC-USD_data.csv`**: Datos históricos de BTC-USD almacenados localmente como caché.
- **`VERSION.md`**: Control de versiones del sistema.
- **`.gitignore`**: Especifica archivos y carpetas a ignorar por Git.

#### **Archivos de Documentación**
- **`README.md`**: Documentación principal del proyecto con instrucciones de instalación, configuración y uso.
- **`BZ_ALPHA_v3.5_SISTEMA_COMPLETO.md`**: Documentación técnica completa del sistema v3.5.
- **`CONFIRMACIÓN_13_CARACTERÍSTICAS_v3.5.md`**: Confirmación de implementación de las 13 características técnicas.
- **`CONFIRMACIÓN_OPTUNA_v3.5_ACTIVADO.md`**: Documentación de la optimización multi-objetivo con Optuna.
- **`LÓGICA_ASIMÉTRICA_v3.5_IMPLEMENTADA.md`**: Documentación de la lógica de salida asimétrica implementada.
- **`SISTEMA_ROBUSTO_DATA_MANAGER_v2.0.md`**: Documentación del sistema robusto de gestión de datos.
- **`REFACTORING_SUMMARY.md`**: Resumen de refactorizaciones realizadas en el proyecto.
- **`RESUMEN_MODIFICACIONES_BACKTESTER_v3.4.md`**: Resumen de modificaciones en el backtester.
- **`DIAGNOSTICO_OPTUNA_FIX.md`**: Diagnóstico de fixes aplicados a Optuna.
- **`DEPLOYMENT_CHECKLIST.md`**: Checklist de despliegue del sistema.

---

### **📁 `config/` - Configuraciones del Sistema**
Contiene archivos de configuración del proyecto.

- **`__init__.py`**: Inicialización del paquete de configuración.

#### **📁 `config/assets/` - Configuraciones por Activo**
Configuraciones específicas por activo financiero.

- **`__init__.py`**: Inicialización del paquete de activos.
- **`btc_usd.py`**: Configuración específica para BTC-USD con 13 características técnicas, parámetros de Walk-Forward Analysis (ventanas de entrenamiento/prueba), configuración del modelo (XGBoost/RandomForest), y parámetros de Trailing Stop Loss optimizados.

---

### **📁 `src/` - Código Fuente Principal**
Contiene el código fuente principal de la aplicación.

- **`__init__.py`**: Inicialización del paquete principal.

#### **📁 `src/core/` - Módulos Centrales**
Módulos centrales y utilidades compartidas por todo el sistema.

- **`__init__.py`**: Inicialización del paquete core.
- **`data_manager.py`**: Gestor de datos v2.0 con sistema robusto de caché local. Descarga y gestiona datos históricos priorizando datos locales (CSV) para evitar timeouts de red, con estrategia de resiliencia y fallback.
- **`logger_config.py`**: Configura el sistema de logging profesional que escribe simultáneamente a consola y archivos persistentes con rotación automática.
- **`notifications.py`**: Sistema de notificaciones en tiempo real que envía alertas por Telegram sobre inicio de ejecución, finalización exitosa, errores críticos y decisiones de trading importantes.
- **`broker_connection.py`**: Interfaz robusta y segura para comunicación con la API de Alpaca Markets. Maneja conexiones, órdenes de compra/venta, consultas de cuenta y gestión de posiciones en modo paper trading.

#### **📁 `src/strategies/` - Estrategias de Trading**
Lógica específica de cada estrategia de trading.

- **`__init__.py`**: Inicialización del paquete de estrategias.

##### **📁 `src/strategies/btc_swing_v1/` - Estrategia BTC Swing Trading**
Estrategia actual para BTC-USD con 13 características técnicas y optimización multi-objetivo.

- **`__init__.py`**: Inicialización de la estrategia BTC Swing v1.
- **`feature_engineering.py`**: Calcula 13 indicadores técnicos avanzados usando pandas-ta. Genera características técnicas híbridas donde el modelo usa 10 características principales y ATR se usa para gestión de riesgo dinámico.
- **`model_trainer.py`**: Entrena y guarda los modelos ML (RandomForest y XGBoost). Incluye funciones para análisis de importancia de características, guardado con metadata completa, y carga de modelos pre-entrenados.
- **`backtester.py`**: Motor de simulación histórica y análisis con lógica de salida asimétrica. Implementa Walk-Forward Analysis sin look-ahead bias, Trailing Stop Loss dinámico, y simulación realista con costos de transacción.
- **`hyperparameter_optimizer.py`**: Optimizador multi-objetivo con Optuna que maximiza simultáneamente Sharpe Ratio (60%) y Rendimiento Total (40%) usando optimización bayesiana con frontera de Pareto.

---

### **📁 `models/` - Modelos de Machine Learning**
Guarda los modelos de Machine Learning entrenados.

- **`bz_alpha_model_btc_usd.joblib`**: Modelo entrenado de XGBoost para BTC-USD con metadata completa incluyendo fecha de entrenamiento, hiperparámetros optimizados, características utilizadas, rendimiento validado y mejores métricas.

---

### **📁 `logs/` - Sistema de Logging**
Almacena los archivos de log generados por el sistema.

- **`bz_alpha.log`**: Log principal de eventos del sistema con rotación automática.
- **`bz_alpha_errors.log`**: Log específico para errores críticos del sistema.
- **`bz_alpha.log.1`, `bz_alpha.log.2`, `bz_alpha.log.3`, `bz_alpha.log.4`, `bz_alpha.log.5`**: Archivos de log rotados para mantener historial.

---

### **📁 `reports/` - Reportes Generados**
Guarda los reportes generados y logs de trades.

- **`trade_log_v3.4.csv`**: Registro detallado de operaciones del backtest con análisis completo de trades individuales, incluyendo fechas, precios, P&L, y métricas de rendimiento.

---

### **📁 `charts/` - Visualizaciones**
Directorio que contiene gráficos generados durante el análisis y backtesting del sistema.

*(Carpeta de salida para visualizaciones)*

---

### **📁 `data/` - Almacenamiento de Datos**
Almacenamiento de datos descargados o procesados (actualmente vacío, los datos se almacenan en archivos CSV en la raíz).

*(Directorio reservado para datos adicionales)*

---

### **📁 `venv/` - Entorno Virtual**
Entorno virtual de Python con todas las dependencias instaladas, incluyendo paquetes como pandas, numpy, scikit-learn, xgboost, alpaca-py, optuna, y otras librerías esenciales.

---

### **📁 `__pycache__/` - Archivos de Caché**
Archivos de caché de Python compilados (.pyc) para optimización de rendimiento durante la ejecución.

---

## 🔧 Flujo de Ejecución del Sistema

1. **`main.py`** → Orquesta el pipeline completo de backtesting
2. **`data_manager.py`** → Descarga datos históricos con caché local
3. **`feature_engineering.py`** → Genera características técnicas
4. **`hyperparameter_optimizer.py`** → Optimiza hiperparámetros con Optuna
5. **`backtester.py`** → Ejecuta Walk-Forward Analysis
6. **`model_trainer.py`** → Entrena modelo final para producción
7. **`run_bot.py`** → Programa ejecución automática diaria
8. **`broker_connection.py`** → Ejecuta trades en vivo
9. **`notifications.py`** → Envía alertas por Telegram

---

## 🎯 Características Principales del Sistema

- ✅ **Walk-Forward Analysis**: Validación robusta sin look-ahead bias
- ✅ **Machine Learning**: XGBoost con optimización multi-objetivo
- ✅ **13 Características Técnicas**: Indicadores avanzados de análisis técnico
- ✅ **Trailing Stop Loss Dinámico**: Optimizado mediante experimentación (20%)
- ✅ **Logging Profesional**: Sistema de logs persistentes con rotación automática
- ✅ **Persistencia de Modelos**: Guardado y carga de modelos entrenados con metadata
- ✅ **Notificaciones en Tiempo Real**: Alertas por Telegram
- ✅ **Gestión de Riesgo**: Sistema conservador basado en ATR
- ✅ **Ejecución Automática**: Compra y venta autónomas basadas en señales ML
- ✅ **Lógica Asimétrica**: Salida más estricta que entrada para maximizar ganancias

---

## 📊 Rendimiento Validado

- **Rendimiento**: +210.73% en backtest
- **Sharpe Ratio**: 0.856
- **Max Drawdown**: -70.54%
- **TSL Óptimo**: 20%

---

*Este documento proporciona una visión completa y estructurada del proyecto BZ Alpha, facilitando el análisis del estado actual del código base frente a los objetivos del sistema de trading algorítmico.*
