# BZ Alpha - Institutional Algorithmic Trading System

**Sistema de Swing Trading basado en Machine Learning (XGBoost) con validación estadística robusta**

---

## 📊 Descripción

BZ Alpha es un sistema de trading algorítmico institucional diseñado para operar múltiples activos (criptomonedas y acciones) mediante estrategias de swing trading basadas en Machine Learning. El sistema utiliza modelos XGBoost optimizados con Optuna, validación robusta multi-capa, y gestión de riesgo dinámica para generar señales de trading automatizadas.

**Versión:** v1.0 Production Ready  
**Estado:** ✅ Sistema completamente funcional y validado

---

## 🎯 Características Clave

### Validación Estadística Robusta
- **Optuna Optimization**: 200 trials de optimización multi-objetivo
- **Hard Holdout**: Últimos 180 días separados como conjunto de prueba final
- **Walk-Forward Cross-Validation**: 5 splits temporales para validación robusta
- **Filtro de Estabilidad Local**: Validación de parámetros mediante análisis de vecinos
- **Filtro de Consenso Top-N**: Selección de modelos basada en rendimiento consistente

### Machine Learning
- **Modelo**: XGBoost Classifier con hiperparámetros optimizados
- **Características**: 10 indicadores técnicos profesionales (RSI, ADX, MACD, Bollinger, OBV, Volatilidad, etc.)
- **Pipeline**: Entrenamiento "Deep Training" con validación multi-capa

### Gestión de Riesgo
- **Salida Híbrida**: Break-Even al 5% + Trailing Stop Dinámico (20%)
- **Tamaño de Posición**: Dinámico basado en volatilidad (ATR)
- **Capital Preservado**: Sistema conservador con gestión de riesgo institucional

### Multi-Activo
- **Portafolio Elite 10**: 10 activos seleccionados mediante purga rigurosa
- **Ejecución Paralela**: Entrenamiento y trading simultáneo para múltiples activos
- **Consolidación**: Reportes unificados y gestión centralizada

---

## 🚀 Instalación y Uso

### Requisitos Previos

- Python 3.8 o superior
- pip (gestor de paquetes de Python)
- Git (para clonar el repositorio)

### Instalación

#### Windows

```powershell
# Crear entorno virtual
python -m venv venv

# Activar entorno virtual
.\venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt
```

#### Linux / Ubuntu

```bash
# Crear entorno virtual
python3 -m venv venv

# Activar entorno virtual
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt
```

### Configuración

1. **Crear archivo `.env`** en la raíz del proyecto:

```bash
# Credenciales de Alpaca (Paper Trading)
APCA_API_KEY_ID=tu_api_key_id_aqui
APCA_API_SECRET_KEY=tu_secret_key_aqui

# Credenciales de Telegram (Opcional)
TELEGRAM_BOT_TOKEN=tu_bot_token_aqui
TELEGRAM_CHAT_ID=tu_chat_id_aqui
```

2. **Configurar activos**: Los activos están preconfigurados en `src/config/assets/`

---

## 📖 Uso del Sistema

### 1. Entrenar la Flota de Modelos

Entrena todos los modelos para los activos configurados:

```bash
python train_fleet.py
```

### 1.1. Entrenar la Flota de Modelos de laboratorio

```bash
python train_lab.py
```

Este comando:
- Escanea todos los activos en `src/config/assets/`
- Ejecuta optimización Optuna (200 trials) para cada activo
- Aplica validación robusta (Hard Holdout + Walk-Forward CV)
- Guarda modelos entrenados en `models/`
- Genera reportes de rendimiento en `reports/`

**Tiempo estimado:** 2-4 horas (dependiendo del hardware)

### 2. Comandos de Analisis y Auditoría

Simula las operaciones sobre los datos históricos (incluyendo los 180 días ocultos)
y te genera la tabla de Profit Factor, Win Rate y Rendimiento.

```bash
python audit_fleet.py
```

### 2.2 Comandos de Analisis y Auditoría de leboratorio

```bash
python audit_lab.py
```

### 3. Ejecutar Portafolio (Una Vez)

Ejecuta el trading para todos los activos una sola vez:

```bash
python run_portfolio.py
```

Este comando:
- Carga modelos entrenados desde `models/`
- Obtiene datos de mercado en tiempo real
- Genera señales de trading para cada activo
- Ejecuta órdenes automáticamente (si está configurado)
- Genera reportes consolidados

### 4. Ejecutar Portafolio en Modo Loop (24/7)

Ejecuta el trading continuamente en modo bucle:

```bash
python run_portfolio.py --loop
```

Este comando:
- Ejecuta el ciclo de trading diariamente a las 00:10 UTC
- Mantiene el proceso activo indefinidamente
- Envía notificaciones consolidadas por Telegram
- Registra todas las operaciones en logs

**Para detener:** `Ctrl+C` o cerrar la terminal

### 5. Ejecutar Activo Individual

Ejecuta el trading para un activo específico:

```bash
python main.py --asset btc_usd
```

Opciones disponibles:
- `--asset`: Nombre del activo (ej: `btc_usd`, `eth_usd`, `aapl`)
- `--strategy`: Estrategia a usar (default: `btc_swing_v1`)
- `--train`: Forzar re-entrenamiento del modelo

---

## 📁 Estructura del Proyecto

```
BZ_ALPHA/
├── README.md                      # Este archivo (Portada)
├── TECHNICAL_WHITEPAPER.md        # Documentación técnica detallada
├── ASSET_PERFORMANCE_REPORT.md    # Reporte de rendimiento de activos
├── requirements.txt               # Dependencias del proyecto
├── .env                           # Credenciales (no versionado)
├── main.py                        # Script principal (activo individual)
├── train_fleet.py                 # Entrenador de flota de modelos
├── run_portfolio.py               # Ejecutor de portafolio multidivisa
├── audit_fleet.py                 # Auditoría de rendimiento
├── src/
│   ├── core/                      # Módulos compartidos
│   │   ├── data_manager.py        # Gestión de datos de mercado
│   │   ├── broker_connection.py   # Conexión con Alpaca
│   │   ├── logger_config.py       # Sistema de logging
│   │   └── notifications.py       # Notificaciones Telegram
│   ├── strategies/                # Estrategias de trading
│   │   └── btc_swing_v1/          # Estrategia Long-Only Swing
│   │       ├── feature_engineering.py    # Ingeniería de características
│   │       ├── model_trainer.py           # Entrenamiento de modelos
│   │       ├── hyperparameter_optimizer.py # Optimización Optuna
│   │       └── backtester.py              # Backtesting y validación
│   ├── live_bot/                  # Bot de trading en vivo
│   │   ├── controller.py          # Controlador principal
│   │   ├── trader.py              # Ejecutor de órdenes
│   │   ├── analyzer.py            # Analizador de señales
│   │   └── data_manager.py        # Gestión de datos en vivo
│   └── config/                    # Configuraciones por activo
│       └── assets/                # Configuraciones individuales
│           ├── btc_usd.py
│           ├── eth_usd.py
│           ├── aapl.py
│           └── ...
├── models/                        # Modelos entrenados (.joblib)
├── data/                          # Datos históricos (.csv)
├── reports/                       # Reportes de rendimiento (.csv)
├── charts/                        # Gráficos de backtesting (.png)
└── logs/                          # Logs del sistema
```

---

## 🔬 Características Técnicas

### Indicadores Técnicos (10 Features)

1. **SMA_20**: Media móvil simple 20 períodos
2. **SMA_50**: Media móvil simple 50 períodos
3. **Return**: Retorno diario
4. **Volatility**: Volatilidad móvil 20 períodos
5. **RSI**: Relative Strength Index (14 períodos)
6. **ADX_14**: Average Directional Index (14 períodos)
7. **MACDh_12_26_9**: MACD Histograma
8. **BBP_20_2.0_2.0**: Bollinger Bands %B
9. **STOCHk_14_3_3**: Stochastic Oscillator %K
10. **Dist_SMA200**: Distancia % al SMA 200

### Pipeline de Machine Learning

1. **Ingeniería de Características**: Cálculo de 10 indicadores técnicos
2. **Optimización Optuna**: 200 trials con validación multi-objetivo
3. **Hard Holdout**: Separación de últimos 180 días como test final
4. **Walk-Forward CV**: 5 splits temporales para validación robusta
5. **Filtro de Estabilidad**: Validación de parámetros mediante vecinos
6. **Entrenamiento Final**: Modelo entrenado con mejores hiperparámetros

---

## 📊 Métricas de Rendimiento

El sistema calcula las siguientes métricas:

- **Rendimiento Total**: Retorno acumulado sobre el período
- **Sharpe Ratio**: Relación riesgo-retorno (anualizado)
- **Max Drawdown**: Máxima pérdida desde un pico
- **Volatilidad**: Desviación estándar de retornos (anualizada)
- **Win Rate**: Porcentaje de operaciones ganadoras
- **Profit Factor**: Ratio ganancias / pérdidas

**Objetivo:** Profit Factor > 2.0 y Rendimiento positivo consistente

---

## 🔒 Seguridad

- ✅ Credenciales almacenadas en variables de entorno (`.env`)
- ✅ Archivo `.env` excluido de Git (`.gitignore`)
- ✅ Modelos binarios no versionados
- ✅ Logs con información sensible protegidos
- ✅ Paper trading por defecto (simulado, sin riesgo real)

---

## 📚 Documentación Adicional

- **[TECHNICAL_WHITEPAPER.md](TECHNICAL_WHITEPAPER.md)**: Documentación técnica detallada sobre arquitectura, pipeline de ML, y gestión de riesgo
- **[ASSET_PERFORMANCE_REPORT.md](ASSET_PERFORMANCE_REPORT.md)**: Reporte de rendimiento de los "Elite 10" activos y activos purgados

---

## ⚠️ Disclaimer

Este sistema es solo para fines **educativos y de investigación**. El trading algorítmico conlleva **riesgos significativos**:

- ⚠️ Puedes perder parte o todo tu capital
- ⚠️ Los resultados pasados **NO garantizan** resultados futuros
- ⚠️ Los mercados son altamente volátiles
- ⚠️ Errores de software pueden resultar en pérdidas

**Recomendaciones:**
- ✅ Usa **SOLO** paper trading hasta estar 100% seguro
- ✅ Nunca inviertas dinero que no puedas permitirte perder
- ✅ Entiende completamente cómo funciona el sistema antes de usar dinero real
- ✅ Consulta con un asesor financiero profesional

**NO se proporciona ninguna garantía** sobre el rendimiento en trading real.

---

## 📄 Licencia

Uso interno - Todos los derechos reservados.

---

**Desarrollado por el equipo BZ Alpha** 🚀

*Última actualización: 2025-01-XX*  
*Versión: v1.0 Production Ready*
