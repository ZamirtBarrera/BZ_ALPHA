# 🚀 BZ Alpha - Quickstart Guide
## Guía Rápida de Inicio

**Versión:** 2.0 (Tiered Portfolio Edition)  
**Fecha:** 2026-02-16  
**Propósito:** Guía rápida para operar el sistema BZ Alpha con estrategia de portafolio ponderado por calidad (Tiers).

---

## 1. Instalación Inicial

### 1.1 Requisitos Previos

- Python 3.8+
- pip (gestor de paquetes Python)

### 1.2 Instalación de Dependencias

```bash
# Crear entorno virtual (recomendado)
python -m venv venv

# Activar entorno virtual
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt
```

### 1.3 Configuración de Variables de Entorno

Crear archivo `.env` en la raíz del proyecto:

```env
# Telegram (opcional, para notificaciones)
TELEGRAM_BOT_TOKEN=tu_token_aqui
TELEGRAM_CHAT_ID=tu_chat_id_aqui

# Alpaca API (Paper Trading por defecto)
ALPACA_API_KEY=tu_api_key_aqui
ALPACA_SECRET_KEY=tu_secret_key_aqui
ALPACA_BASE_URL=https://paper-api.alpaca.markets
```

---

## 2. Operaciones Básicas

### 2.1 Entrenar Toda la Flota

**Comando:**
```bash
python train_fleet.py
```

**Qué hace:**
- Escanea todos los activos en `src/config/assets/`
- Entrena un modelo para cada activo
- Guarda modelos en `models/`
- Genera logs en `logs/train_fleet.log`

**Tiempo estimado:** 30-60 minutos (depende del número de activos)

**Output:**
```
✅ Modelos entrenados exitosamente: [btc_usd, eth_usd, ...]
❌ Fallos: []
```

### 2.2 Entrenar un Activo Específico

**Comando:**
```bash
python main.py --asset btc_usd --strategy btc_swing_v1 --mode backtest
```

**Parámetros:**
- `--asset`: Nombre del activo (sin extensión .py)
- `--strategy`: Estrategia a usar (default: `btc_swing_v1`)
- `--mode`: Modo de ejecución (`backtest` o `live`)

**Qué hace:**
- Descarga datos históricos
- Calcula características técnicas
- Optimiza hiperparámetros (Optuna)
- Ejecuta Walk-Forward Analysis
- Entrena modelo final
- Guarda modelo en `models/bz_alpha_model_{TICKER}.joblib`

### 2.3 Auditar Resultados (Rendimiento Histórico)

**Auditar flota completa (recomendado):**
```bash
python audit_fleet.py
```

**Qué hace:**
- Itera sobre todos los activos configurados
- Carga modelos entrenados y ejecuta backtesting con datos actualizados
- Calcula métricas (Rendimiento, Profit Factor, Win Rate, Max Drawdown)
- Genera reporte consolidado de la flota

**Output:** Tabla en consola y archivos en `reports/`

**Auditar laboratorio (activo específico o múltiples):**
```bash
python audit_lab.py
python audit_lab.py --asset ftm_usd
python audit_lab.py --assets ftm_usd,rndr_usd,inj_usd
```

**Output:** `reports/LAB_PERFORMANCE_SUMMARY.csv`

### 2.4 Iniciar Trading en Vivo (Paper Trading)

**Script principal de ejecución:** `run_portfolio.py`

**Ejecutar una vez:**
```bash
python run_portfolio.py
```

**Modo bucle continuo (recomendado para operación):**
```bash
python run_portfolio.py --loop
```

**Qué hace:**
- Itera sobre la lista de activos del portafolio (Tiers 1, 2 y 3)
- Para cada activo: verifica que esté en la lista de Tiers, comprueba si el mercado está abierto (Criptos 24/7; Stocks L-V 9:30–16:00 ET), genera predicción con el modelo y ejecuta compra/venta si aplica
- Respeta gestión de riesgo (Trailing Stop, filtro ADX > 25, sincronización con Alpaca)
- Envía notificación por Telegram si está configurado

**Modo cuenta real (¡CUIDADO!):**
```bash
python run_portfolio.py --live
```

⚠️ **ADVERTENCIA:** El modo `--live` usa dinero real. Solo usar después de validar exhaustivamente en Paper Trading.

### 2.5 Limpieza de Caché

**Comando:**
```bash
python clean_all.py
```

**Qué hace:**
- Elimina archivos de caché (`.json`, `.pkl`, `.db`) en el proyecto para evitar estados obsoletos o "fantasmas" entre datos locales y la API de Alpaca
- No borra `settings.py`, `requirements.txt` ni el propio script

**Cuándo usar:** Tras cambios de configuración, antes de re-entrenar la flota o si se detectan inconsistencias entre posiciones locales y el broker.

---

## 3. Comandos por Escenario

### 3.1 Escenario: Primera Vez (Setup Inicial)

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Entrenar todos los modelos
python train_fleet.py

# 3. Auditar resultados
python audit_fleet.py

# 4. Verificar que los modelos se entrenaron correctamente
ls models/
```

### 3.2 Escenario: Re-entrenamiento Mensual

```bash
# 1. Re-entrenar toda la flota con datos actualizados
python train_fleet.py

# 2. Auditar para verificar rendimiento
python audit_fleet.py

# 3. Si todo está bien, iniciar trading en vivo
python run_portfolio.py --loop
```

### 3.3 Escenario: Agregar Nuevo Activo

```bash
# 1. Crear archivo de configuración
# Editar: src/config/assets/nuevo_usd.py

# 2. Agregar a settings.py
# Editar: src/config/settings.py (agregar ticker a ACTIVE_TICKERS)

# 3. Entrenar solo el nuevo activo
python main.py --asset nuevo_usd --strategy btc_swing_v1 --mode backtest

# 4. Auditar el nuevo activo
python audit_lab.py --asset nuevo_usd
# (O auditar flota completa: python audit_fleet.py)
```

### 3.4 Escenario: Debugging de un Activo

```bash
# 1. Entrenar con logs detallados
python main.py --asset btc_usd --strategy btc_swing_v1 --mode backtest

# 2. Revisar logs
tail -f logs/bz_alpha.log

# 3. Verificar modelo generado
ls -lh models/bz_alpha_model_BTC-USD.joblib

# 4. Verificar reporte de trades
cat reports/trade_log_BTC-USD.csv
```

---

## 4. Configuración de Activos

### 4.1 Agregar un Activo Nuevo

**Paso 1:** Crear archivo de configuración

Crear `src/config/assets/{activo}.py`:
```python
"""
BZ Alpha - Configuración para {ACTIVO}
"""

from datetime import datetime

TICKER = '{TICKER}'  # Ej: 'BTC-USD', 'TSLA'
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

**Paso 2:** Agregar a configuración central

Editar `src/config/settings.py`:
```python
# Si es criptomoneda:
CRYPTO_ARMY_15 = [
    # ... activos existentes ...
    'NUEVO-USD',  # ← Agregar aquí
]

# Si es acción:
STOCKS_CRAZY_5 = [
    # ... activos existentes ...
    'NUEVO',  # ← Agregar aquí
]
```

**Paso 3:** Entrenar el modelo

```bash
python train_fleet.py
```

O solo el nuevo activo:
```bash
python main.py --asset nuevo_usd --strategy btc_swing_v1 --mode backtest
```

### 4.2 Modificar Configuración de Activo Existente

**Editar:** `src/config/assets/{activo}.py`

**Parámetros comunes a modificar:**
- `FECHA_INICIO`: Fecha inicial de datos históricos
- `TRAIN_WINDOW_SIZE`: Días de entrenamiento (default: 365)
- `TEST_WINDOW_SIZE`: Días de prueba (default: 30)
- `FEATURES`: Lista de características técnicas

**Después de modificar:**
```bash
# Re-entrenar el activo
python main.py --asset {activo} --strategy btc_swing_v1 --mode backtest
```

---

## 5. Monitoreo y Logs

### 5.1 Ver Logs en Tiempo Real

```bash
# Logs principales
tail -f logs/bz_alpha.log

# Logs de entrenamiento de flota
tail -f logs/train_fleet.log

# Logs de laboratorio
tail -f logs/train_lab.log
```

### 5.2 Verificar Modelos Entrenados

```bash
# Listar todos los modelos
ls models/

# Verificar tamaño de modelo (debe ser > 0)
ls -lh models/bz_alpha_model_*.joblib
```

### 5.3 Verificar Reportes

```bash
# Listar reportes de trades
ls reports/trade_log_*.csv

# Ver resumen de laboratorio
cat reports/LAB_PERFORMANCE_SUMMARY.csv
```

---

## 6. Troubleshooting

### 6.1 Error: "No se encontró configuración para el activo"

**Causa:** El archivo de configuración no existe o está en ubicación incorrecta.

**Solución:**
1. Verificar que existe `src/config/assets/{activo}.py`
2. Verificar que el nombre del archivo coincide con `--asset`
3. Verificar que `__init__.py` existe en `src/config/assets/`

### 6.2 Error: "Modelo no encontrado"

**Causa:** El modelo no ha sido entrenado o está en ubicación incorrecta.

**Solución:**
```bash
# Entrenar el modelo primero
python main.py --asset {activo} --strategy btc_swing_v1 --mode backtest

# Verificar que se generó
ls models/bz_alpha_model_{TICKER}.joblib
```

### 6.3 Error: "Error descargando datos"

**Causa:** Problema de conexión o ticker inválido.

**Solución:**
1. Verificar conexión a internet
2. Verificar que el TICKER es correcto (ej: 'BTC-USD', no 'BTCUSD')
3. Verificar que yfinance puede descargar el ticker:
   ```python
   import yfinance as yf
   data = yf.download('BTC-USD', start='2020-01-01', end='2020-01-02')
   ```

### 6.4 Error: "Telegram no configurado"

**Causa:** Variables de entorno de Telegram no están configuradas.

**Solución:**
1. Crear archivo `.env` en la raíz
2. Agregar:
   ```env
   TELEGRAM_BOT_TOKEN=tu_token
   TELEGRAM_CHAT_ID=tu_chat_id
   ```
3. O simplemente ignorar (las notificaciones son opcionales)

### 6.5 Error: "Alpaca API Error"

**Causa:** Credenciales de Alpaca incorrectas o cuenta no configurada.

**Solución:**
1. Verificar variables de entorno en `.env`:
   ```env
   ALPACA_API_KEY=tu_api_key
   ALPACA_SECRET_KEY=tu_secret_key
   ALPACA_BASE_URL=https://paper-api.alpaca.markets
   ```
2. Verificar que la cuenta de Alpaca está activa
3. Para Paper Trading, usar `https://paper-api.alpaca.markets`

---

## 7. Checklist de Operación

### 7.1 Checklist Diario (Trading en Vivo)

- [ ] Verificar que `run_portfolio.py --loop` está ejecutándose
- [ ] Revisar logs para errores: `tail -f logs/bz_alpha.log`
- [ ] Verificar notificaciones de Telegram
- [ ] Revisar posiciones en Alpaca Dashboard

### 7.2 Checklist Semanal

- [ ] Revisar rendimiento: `python audit_fleet.py`
- [ ] Verificar que modelos están actualizados
- [ ] Revisar reportes: `reports/LAB_PERFORMANCE_SUMMARY.csv`
- [ ] Verificar que no hay errores persistentes en logs

### 7.3 Checklist Mensual

- [ ] Re-entrenar toda la flota: `python train_fleet.py`
- [ ] Auditar resultados: `python audit_fleet.py`
- [ ] Revisar y actualizar configuraciones de activos si es necesario
- [ ] Verificar que todos los modelos tienen Profit Factor > 2.0

---

## 8. Comandos de Referencia Rápida

```bash
# ENTRENAMIENTO
python train_fleet.py                    # Entrenar toda la flota
python main.py --asset btc_usd --mode backtest  # Entrenar un activo

# AUDITORÍA
python audit_fleet.py                    # Auditar flota (rendimiento histórico)
python audit_lab.py                      # Auditar laboratorio
python audit_lab.py --asset ftm_usd      # Auditar un activo

# TRADING EN VIVO
python run_portfolio.py                  # Ejecutar una vez
python run_portfolio.py --loop           # Modo bucle 24/7
python run_portfolio.py --live           # Cuenta real (¡CUIDADO!)

# UTILIDADES
python clean_all.py                      # Limpieza de caché (.json, .pkl, .db)
ls models/                               # Ver modelos entrenados
ls reports/                              # Ver reportes
tail -f logs/bz_alpha.log                # Ver logs en tiempo real
```

---

## 9. Recursos Adicionales

### 9.1 Documentación

- **Estrategia Core:** `docs/01_STRATEGY_CORE.md`
- **Performance:** `docs/02_PORTFOLIO_PERFORMANCE.md`
- **Arquitectura:** `docs/03_SYSTEM_ARCHITECTURE.md`

### 9.2 Archivos de Configuración

- **Configuración Central:** `src/config/settings.py`
- **Configuraciones de Activos:** `src/config/assets/`

### 9.3 Logs y Reportes

- **Logs:** `logs/`
- **Reportes:** `reports/`
- **Modelos:** `models/`

---

**Fin del Documento**
