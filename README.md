./venv/Scripts/python.exe main.py 
./venv/Scripts/python.exe run_bot.py
./venv/Scripts/python.exe run_bot.py --asset btc_usd
./venv/Scripts/python.exe run_bot.py --asset btc_usd --loop #Dejalo ejecutando en un bucle
rm BTC-USD_data.csv

python train_fleet.py

python generate_configs.py     # Configuracion de los activos
python train_fleet.py          # Entrenar los modelos configurados
python run_portfolio.py --loop # Ejecutar los modelos entrenados
python audit_fleet.py          #Hacer el Test



# 🚀 BZ Alpha - Sistema de Trading Algorítmico v2.1-risk-managed

Sistema profesional de trading algorítmico con Machine Learning para Bitcoin (BTC-USD).

## 📊 Características Principales

- ✅ **Walk-Forward Analysis**: Validación robusta sin look-ahead bias
- ✅ **Machine Learning**: XGBoost con optimización de hiperparámetros
- ✅ **Trailing Stop Loss Dinámico**: Optimizado mediante experimentación
- ✅ **Logging Profesional**: Sistema de logs persistentes con rotación automática
- ✅ **Persistencia de Modelos**: Guardado y carga de modelos entrenados
- ✅ **Notificaciones en Tiempo Real**: Alertas por Telegram
- ✅ **Análisis Técnico Avanzado**: 10 características técnicas optimizadas
- ✅ **Gestión de Riesgo**: Sistema conservador de 10% por operación
- ✅ **Ejecución Automática**: Compra y venta autónomas basadas en señales ML

## 📈 Rendimiento

**Backtest validado:**
- 📊 Rendimiento: **+210.73%**
- 📈 Sharpe Ratio: **0.856**
- 📉 Max Drawdown: **-70.54%**
- 🎯 TSL Óptimo: **20%**

## 🛠️ Instalación

### Requisitos Previos

- Python 3.8 o superior
- pip (gestor de paquetes de Python)
- Git (para clonar el repositorio)

### Paso 1: Clonar el Repositorio

```bash
git clone <url-del-repositorio>
cd BZ_ALPHA
```

### Paso 2: Crear Entorno Virtual

#### 🪟 Windows

```powershell
# Crear el entorno virtual
python -m venv venv

# Activar el entorno virtual
.\venv\Scripts\activate

# Deberías ver (venv) al inicio de tu línea de comando
```

#### 🐧 Linux / Ubuntu

```bash
# Crear el entorno virtual
python3 -m venv venv

# Activar el entorno virtual
source venv/bin/activate

# Deberías ver (venv) al inicio de tu línea de comando
```

> **💡 Nota Importante:** Los comandos son diferentes porque:
> - **Windows** usa la carpeta `Scripts` y el ejecutable `python.exe`
> - **Linux/Ubuntu** usa la carpeta `bin` y el ejecutable `python`
> 
> Esta diferencia es normal y parte del diseño de Python. Ver la sección [Diferencias entre Windows y Linux](#-diferencias-entre-windows-y-linux) para más detalles.

### Paso 3: Instalar Dependencias

Con el entorno virtual activado (ambos sistemas operativos):

```bash
pip install -r requirements.txt
```

> **⏱️ Tiempo estimado:** 2-5 minutos dependiendo de tu conexión a internet.

## ⚙️ Configuración

### Configuración Básica

El sistema está preconfigurado para analizar Bitcoin (BTC-USD). Puedes modificar la configuración en `src/config.py`:

```python
TICKER = 'BTC-USD'          # Activo a analizar
FECHA_INICIO = '2017-01-01' # Fecha de inicio del análisis
MODELO_A_USAR = 'XGBoost'   # Modelo: 'XGBoost' o 'RandomForest'
```

### Configuración de Notificaciones

El sistema utiliza **Telegram** para enviar notificaciones en tiempo real sobre:
- 🚀 Inicio de ejecución del pipeline
- ✅ Finalización exitosa con resumen de resultados
- 🚨 Errores críticos que requieren atención
- 📊 Operaciones de trading (compras y ventas automáticas)
- 🔵 Decisiones HOLD y FLAT

#### Paso 1: Crear un Bot de Telegram

1. Abre Telegram y busca **@BotFather**
2. Envía el comando `/newbot`
3. Sigue las instrucciones para crear tu bot
4. Guarda el **token** que te proporciona (ej: `123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`)

#### Paso 2: Obtener tu Chat ID

1. Busca **@userinfobot** en Telegram
2. Inicia una conversación
3. El bot te mostrará tu **Chat ID** (ej: `987654321`)

#### Paso 3: Configurar Variables de Entorno

Crea un archivo `.env` en la raíz del proyecto:

```bash
# .env
TELEGRAM_BOT_TOKEN=123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11
TELEGRAM_CHAT_ID=987654321
```

**⚠️ IMPORTANTE:** 
- Nunca subas el archivo `.env` a Git (ya está en `.gitignore`)
- Mantén tus credenciales seguras
- Para desactivar las notificaciones, simplemente no configures estas variables

#### Paso 4: Probar las Notificaciones (Opcional)

Puedes probar que las notificaciones funcionan ejecutando:

```python
from src.notifications import test_notificaciones
test_notificaciones()
```

Si todo está configurado correctamente, recibirás un mensaje de prueba en Telegram.

### Configuración de Alpaca (Paper Trading)

El sistema utiliza **Alpaca Markets** como broker para ejecutar operaciones en modo paper trading (simulado). Esto te permite probar el bot sin arriesgar dinero real.

#### Paso 1: Crear Cuenta en Alpaca

1. Ve a **https://alpaca.markets**
2. Regístrate para una cuenta gratuita
3. Activa el **Paper Trading** en tu cuenta
4. Ve a la sección "Paper Trading" en tu dashboard

#### Paso 2: Obtener API Keys

1. En el dashboard de Paper Trading, ve a "API Keys"
2. Genera un nuevo par de keys (API Key ID y Secret Key)
3. Guarda ambas keys de forma segura

#### Paso 3: Configurar Variables de Entorno

Añade las siguientes variables a tu archivo `.env`:

```bash
# .env (añadir estas líneas)
APCA_API_KEY_ID=tu_api_key_id_aqui
APCA_API_SECRET_KEY=tu_secret_key_aqui
```

**⚠️ IMPORTANTE:** 
- Estas son credenciales de **Paper Trading** (simulado)
- No uses keys de cuenta real hasta estar 100% seguro
- Las keys de papel tienen el prefijo `PK` (Paper Key)
- Nunca compartas tus keys
- El archivo `.env` está en `.gitignore` y no se subirá a Git

#### Paso 4: Probar la Conexión

Puedes probar que la conexión con Alpaca funciona ejecutando:

```python
from src.broker_connection import test_conexion_alpaca
test_conexion_alpaca()
```

Si todo está configurado correctamente, verás:
- ✅ Conexión establecida con alpaca-py (librería moderna)
- Balance de tu cuenta paper
- Precio actual de BTC

### Configuración para Producción (Futuro)

Para ejecutar el bot en modo producción con operaciones reales, necesitarás:

- ✅ API de Alpaca configurada (ya configurada para paper)
- ✅ Sistema de gestión de riesgo (10% por operación)
- ✅ Scheduler para ejecución automática
- ✅ Sistema de gestión de posiciones automático
- [ ] Cambiar a credenciales de cuenta real
- [ ] Validación exhaustiva en paper trading (mínimo 3-6 meses)
- [ ] Plan de contingencia ante errores

Consulta `DEPLOYMENT_CHECKLIST.md` para más detalles.

## 🚀 Uso

El sistema tiene dos modos de operación principales:

### Modo 1: Backtest y Entrenamiento del Modelo

Este modo ejecuta el pipeline completo de backtesting, optimización y entrenamiento del modelo.

#### 📝 Preparación

Antes de ejecutar, asegúrate de que en `main.py` (línea ~705) la función `main()` esté configurada así:

```python
def main() -> None:
    """Punto de entrada principal del sistema BZ Alpha."""
    ejecutar_pipeline_backtest()  # ← Descomentar esta línea
    # ejecutar_bot_en_vivo()      # ← Comentar esta línea
```

#### 🪟 Ejecución en Windows

```powershell
# Asegúrate de estar en el directorio BZ_ALPHA
cd C:\ruta\a\BZ_ALPHA

# Activar el entorno virtual
.\venv\Scripts\activate

# Ejecutar el pipeline de backtest
.\venv\Scripts\python.exe main.py
```

#### 🐧 Ejecución en Linux / Ubuntu

```bash
# Asegúrate de estar en el directorio BZ_ALPHA
cd /ruta/a/BZ_ALPHA

# Activar el entorno virtual
source venv/bin/activate

# Ejecutar el pipeline de backtest
python main.py
```

#### ⏱️ Tiempo de Ejecución

- **Computadora moderna**: 15-30 minutos
- **Computadora antigua**: 45-60 minutos

#### ✅ Lo que Ejecuta este Modo

1. ✅ Descarga de datos históricos desde 2017
2. ✅ Creación de 10 características técnicas
3. ✅ Optimización de hiperparámetros (GridSearch)
4. ✅ Walk-Forward Analysis (entrenamiento sin look-ahead bias)
5. ✅ Análisis de importancia de características
6. ✅ Optimización de Trailing Stop Loss (prueba 5%, 10%, 15%, 20%)
7. ✅ Entrenamiento del modelo final con todos los datos
8. ✅ Guardado del modelo en `models/bz_alpha_model.joblib`
9. ✅ Generación de gráficos en `charts/`
10. ✅ Notificación por Telegram con resultados

**📊 Usa este modo cuando:**
- Es tu primera vez usando el sistema
- Quieras re-entrenar el modelo con nuevos datos
- Necesites actualizar los hiperparámetros
- Quieras evaluar el rendimiento histórico actualizado

---

### Modo 2: Bot en Vivo con Ejecución Automática

Este modo ejecuta el bot en trading en vivo con el modelo pre-entrenado. **El bot ahora ejecuta órdenes automáticamente** basándose en las señales del modelo.

#### 📝 Preparación

Antes de ejecutar, asegúrate de que:
1. ✅ Has ejecutado el **Modo 1** al menos una vez
2. ✅ Existe el archivo `models/bz_alpha_model.joblib`
3. ✅ Las credenciales de Alpaca están configuradas en `.env`
4. ✅ Telegram está configurado (recomendado)

Configura `main.py` (línea ~705) así:

```python
def main() -> None:
    """Punto de entrada principal del sistema BZ Alpha."""
    # ejecutar_pipeline_backtest()  # ← Comentar esta línea
    ejecutar_bot_en_vivo()          # ← Descomentar esta línea
```

#### 🪟 Ejecución en Windows

```powershell
# Asegúrate de estar en el directorio BZ_ALPHA
cd C:\ruta\a\BZ_ALPHA

# Activar el entorno virtual
.\venv\Scripts\activate

# Ejecutar el bot en vivo (una sola vez)
.\venv\Scripts\python.exe main.py
```

#### 🐧 Ejecución en Linux / Ubuntu

```bash
# Asegúrate de estar en el directorio BZ_ALPHA
cd /ruta/a/BZ_ALPHA

# Activar el entorno virtual
source venv/bin/activate

# Ejecutar el bot en vivo (una sola vez)
python main.py
```

#### ⏱️ Tiempo de Ejecución

- **Normal**: 30-60 segundos
- Incluye descarga de datos, cálculo de features y predicción

#### ✅ Lo que Ejecuta este Modo

1. ✅ Carga el modelo pre-entrenado desde `models/`
2. ✅ Conecta con Alpaca (paper trading)
3. ✅ Verifica si tenemos posición abierta en BTC-USD
4. ✅ Obtiene precio actual del mercado
5. ✅ Descarga datos históricos recientes (últimos 365 días)
6. ✅ Genera características técnicas actualizadas
7. ✅ Hace predicción con el modelo (COMPRAR o MANTENER EFECTIVO)
8. ✅ **EJECUTA AUTOMÁTICAMENTE:**
   - 🟢 **Si señal = COMPRAR y sin posición** → Ejecuta orden de compra (10% del efectivo)
   - 🔵 **Si señal = COMPRAR y con posición** → Mantiene posición abierta (HOLD)
   - 🔴 **Si señal = EFECTIVO y con posición** → Cierra posición (vende todo)
   - 🔵 **Si señal = EFECTIVO y sin posición** → Se mantiene fuera del mercado (FLAT)
9. ✅ Notifica la acción por Telegram
10. ✅ Registra todo en los logs

#### 🛡️ Gestión de Riesgo Implementada

- **Tamaño de posición**: 10% del efectivo disponible por operación
- **Máximo en riesgo**: Solo 10% del capital en cualquier momento
- **Sin apalancamiento**: Usa efectivo real, no buying power
- **Capital preservado**: Siempre mantiene 90% del capital disponible

**📊 Usa este modo cuando:**
- Quieras obtener una señal de trading diaria
- Estés probando el bot en paper trading
- Necesites decisiones en tiempo real con ejecución automática

---

### Modo 3: Ejecución Automática con Scheduler (Recomendado para Producción)

Este modo mantiene el bot corriendo continuamente y ejecuta la lógica de trading automáticamente **todos los días a una hora específica**. Es el modo recomendado para operación autónoma.

#### 📝 Preparación

Antes de iniciar el scheduler:
1. ✅ Has ejecutado el **Modo 1** (backtest) al menos una vez
2. ✅ Existe el archivo `models/bz_alpha_model.joblib`
3. ✅ Has probado el **Modo 2** manualmente y funciona correctamente
4. ✅ Las credenciales de Alpaca están configuradas en `.env`
5. ✅ Telegram está configurado para recibir notificaciones

#### ⚙️ Configurar Hora de Ejecución

Abre el archivo `run_bot.py` y ajusta la hora si lo deseas (línea ~38):

```python
# En run_bot.py
HORA_EJECUCION = "17:00"  # Formato 24h - hora LOCAL de tu sistema
```

**Recomendaciones de horario:**
- **17:00** (5:00 PM) - Después del cierre del mercado de Nueva York
- **09:00** (9:00 AM) - Antes de la apertura del mercado
- **21:00** (9:00 PM) - Análisis nocturno para el día siguiente

> **💡 Nota:** La hora es en la zona horaria LOCAL de tu sistema.

#### 🪟 Iniciar Scheduler en Windows

```powershell
# Asegúrate de estar en el directorio BZ_ALPHA
cd C:\ruta\a\BZ_ALPHA

# Activar el entorno virtual
.\venv\Scripts\activate

# Iniciar el scheduler (permanecerá activo indefinidamente)
.\venv\Scripts\python.exe run_bot.py
./venv/Scripts/python.exe run_bot.py #En gitBash
```

**Para mantenerlo corriendo en Windows:**
- **Opción A (desarrollo)**: Deja la ventana de PowerShell abierta
- **Opción B (producción)**: Usa el **Programador de Tareas de Windows**
  1. Abre "Programador de tareas"
  2. Crear tarea básica
  3. Desencadenador: Al iniciar el sistema
  4. Acción: `C:\ruta\a\BZ_ALPHA\venv\Scripts\python.exe C:\ruta\a\BZ_ALPHA\run_bot.py`
  5. Configurar para que se ejecute incluso si no hay sesión iniciada

#### 🐧 Iniciar Scheduler en Linux / Ubuntu

```bash
# Asegúrate de estar en el directorio BZ_ALPHA
cd /ruta/a/BZ_ALPHA

# Activar el entorno virtual
source venv/bin/activate

# Iniciar el scheduler (permanecerá activo indefinidamente)
python run_bot.py
./venv/bin/python run_bot.py #En gitBahs
```

**Para mantenerlo corriendo en Linux:**

**Opción A: En background (nohup)**
```bash
# Ejecutar en background
nohup python run_bot.py > scheduler.log 2>&1 &

# Ver el proceso
ps aux | grep run_bot.py

# Detener el proceso
kill [PID]
```

**Opción B: Como servicio systemd (recomendado para producción)**
```bash
# Crear archivo de servicio
sudo nano /etc/systemd/system/bzalpha.service

# Contenido del archivo:
[Unit]
Description=BZ Alpha Trading Bot
After=network.target

[Service]
Type=simple
User=tu_usuario
WorkingDirectory=/ruta/a/BZ_ALPHA
ExecStart=/ruta/a/BZ_ALPHA/venv/bin/python /ruta/a/BZ_ALPHA/run_bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target

# Guardar y activar el servicio
sudo systemctl enable bzalpha
sudo systemctl start bzalpha

# Ver estado
sudo systemctl status bzalpha

# Ver logs
sudo journalctl -u bzalpha -f
```

#### ✅ Características del Scheduler

El scheduler incluye las siguientes características robustas:

- ✅ **Ejecución automática diaria** a la hora programada
- ✅ **Manejo robusto de errores** (si falla una ejecución, continúa al día siguiente)
- ✅ **Logging completo** de todas las operaciones
- ✅ **Heartbeat cada hora** para confirmar que está activo
- ✅ **Notificaciones por Telegram** de inicio, ejecución, y errores
- ✅ **Monitoreo de salud** integrado

#### 📊 Salida Esperada

Al iniciar el scheduler, verás:

```
================================================================================
  BZ ALPHA v2.1-risk-managed - Sistema de Trading Automatizado
================================================================================

  🤖 Iniciando scheduler de ejecución automática...

  ⚙️  Configuración:
     - Ejecución diaria a las 17:00
     - Modo: Paper Trading en Alpaca
     - Notificaciones: Telegram

  ⏰ El bot se ejecutará automáticamente cada día.
  📊 Los resultados se enviarán por Telegram y se guardarán en logs/

  Para detener: Ctrl+C
================================================================================

[2025-10-15 14:30:00] [INFO] [SCHEDULER] ✅ Tarea programada configurada exitosamente
[2025-10-15 14:30:00] [INFO] [SCHEDULER] ⏳ Tiempo hasta próxima ejecución: 2h 30m
[2025-10-15 14:30:00] [INFO] [SCHEDULER] 📅 Próxima ejecución: 2025-10-15 17:00:00
```

#### 🛑 Detener el Scheduler

- **Si está en terminal visible**: Presiona `Ctrl+C`
- **Si está en background (Linux)**: `kill [PID]`
- **Si es un servicio systemd**: `sudo systemctl stop bzalpha`

Recibirás una notificación por Telegram confirmando que el bot se detuvo.

---

### Monitoreo del Bot en Producción

#### Ver los Logs en Tiempo Real

**Windows (PowerShell):**
```powershell
Get-Content logs\bz_alpha.log -Wait -Tail 50
```

**Linux / Ubuntu:**
```bash
tail -f logs/bz_alpha.log
```

#### Verificar que el Scheduler está Activo

**Windows:**
```powershell
Get-Content logs\bz_alpha.log -Tail 50 | Select-String "SCHEDULER"
```

**Linux / Ubuntu:**
```bash
tail -n 50 logs/bz_alpha.log | grep SCHEDULER
```

Deberías ver heartbeats periódicos:
```
[2025-10-15 14:00:00] [INFO] [SCHEDULER] ❤️ Heartbeat: Scheduler activo
[2025-10-15 15:00:00] [INFO] [SCHEDULER] ❤️ Heartbeat: Scheduler activo
```

#### Verificar las Notificaciones de Telegram

Recibirás notificaciones automáticas:
- 🚀 Cuando se inicia el scheduler
- 🤖 Cada vez que se ejecuta el bot diariamente
- 🟢 Cuando se ejecuta una orden de COMPRA
- 🔴 Cuando se ejecuta una orden de VENTA (cierre)
- 🔵 Cuando se mantiene HOLD o FLAT
- 🚨 Si ocurre algún error
- 🛑 Cuando se detiene el scheduler

---

### Resultados Generados

Después de cualquier ejecución, encontrarás:

```
BZ_ALPHA/
├── logs/
│   ├── bz_alpha.log           # Log completo de todas las operaciones
│   └── bz_alpha_errors.log    # Solo errores y warnings críticos
├── models/
│   └── bz_alpha_model.joblib  # Modelo entrenado listo para producción
└── charts/
    └── backtest_final_*.png   # Gráficos de rendimiento (solo Modo 1)
```

---

## 📁 Estructura del Proyecto

```
BZ_ALPHA/
├── main.py                     # Script principal (Modo 1 y 2)
├── run_bot.py                  # Scheduler para ejecución automática (Modo 3)
├── requirements.txt            # Dependencias del proyecto
├── .env                        # Credenciales (no versionado)
├── .gitignore                  # Archivos ignorados por Git
├── README.md                   # Este archivo
├── DEPLOYMENT_CHECKLIST.md     # Lista de verificación para despliegue
├── VERSION.md                  # Historial de versiones
├── src/
│   ├── __init__.py
│   ├── config.py               # Configuración global del sistema
│   ├── logger_config.py        # Sistema de logging profesional
│   ├── notifications.py        # Sistema de notificaciones Telegram
│   ├── data_manager.py         # Descarga de datos de mercado
│   ├── feature_engineering.py  # Creación de características técnicas
│   ├── model_trainer.py        # Entrenamiento de modelos ML
│   ├── backtester.py           # Backtesting y análisis de rendimiento
│   └── broker_connection.py    # Conexión con Alpaca (alpaca-py)
├── logs/                       # Logs (generado automáticamente)
├── models/                     # Modelos entrenados (generado)
├── charts/                     # Gráficos (generado)
└── venv/                       # Entorno virtual (generado)
    ├── Scripts/                # Windows: ejecutables aquí
    └── bin/                    # Linux: ejecutables aquí
```

## 🔬 Características Técnicas

El modelo utiliza 10 características técnicas optimizadas:

1. **SMA_20**: Media móvil simple 20 períodos
2. **SMA_50**: Media móvil simple 50 períodos
3. **Return**: Retorno diario
4. **Volatility**: Volatilidad móvil 20 períodos
5. **RSI**: Relative Strength Index
6. **ADX_14**: Average Directional Index
7. **MACDh_12_26_9**: MACD Histograma
8. **BBP_20_2.0_2.0**: Bollinger Bands %B
9. **STOCHk_14_3_3**: Stochastic Oscillator %K
10. **Dist_SMA200**: Distancia % al SMA 200

## 🎯 Estrategia de Trading

### Características Generales
- **Tipo**: Long-Only (solo compras, sin ventas en corto)
- **Modelo**: XGBoost con hiperparámetros optimizados
- **Trailing Stop Loss**: 20% (optimizado)
- **Costos de Transacción**: 0.1% por operación

### Gestión de Riesgo (v2.1-risk-managed)
- **Tamaño de posición**: 10% del efectivo disponible
- **Capital en riesgo**: Máximo 10% en cualquier momento
- **Base de cálculo**: Efectivo real (`cash`), no apalancamiento (`buying_power`)
- **Capital preservado**: 90% siempre disponible
- **Filosofía**: Conservadora y sostenible a largo plazo

### Lógica de Ejecución Automática

El bot toma decisiones basándose en el estado actual de la cuenta y la señal del modelo:

| Señal del Modelo | Estado Actual | Acción Automática |
|------------------|---------------|-------------------|
| 🟢 COMPRAR | Sin posición | **EJECUTA COMPRA** (10% del efectivo) |
| 🟢 COMPRAR | Con posición | **HOLD** (mantiene posición abierta) |
| 🔴 MANTENER EFECTIVO | Con posición | **EJECUTA VENTA** (cierra posición completa) |
| 🔴 MANTENER EFECTIVO | Sin posición | **FLAT** (se mantiene fuera del mercado) |

### Ejemplo de Operación

**Escenario: Cuenta con $10,000 USD**

1. **Día 1 - Señal COMPRAR (sin posición):**
   - Efectivo: $10,000
   - Acción: COMPRA $1,000 en BTC (10% del efectivo)
   - Cantidad: 0.0166 BTC (si BTC = $60,000)
   - Efectivo restante: $9,000 (90% preservado)

2. **Día 2 - Señal COMPRAR (ya con posición):**
   - Acción: HOLD (mantiene los 0.0166 BTC)
   - No ejecuta nueva compra

3. **Día 3 - Señal MANTENER EFECTIVO (con posición):**
   - Acción: VENDE todos los 0.0166 BTC
   - Realiza P&L
   - Vuelve 100% a efectivo

## 📊 Métricas de Evaluación

- **Rendimiento Total**: Retorno acumulado sobre el período
- **Sharpe Ratio**: Relación riesgo-retorno (anualizado)
- **Max Drawdown**: Máxima pérdida desde un pico
- **Volatilidad**: Desviación estándar de retornos (anualizada)
- **Win Rate**: Porcentaje de operaciones ganadoras
- **Profit Factor**: Ratio ganancias / pérdidas

## 🔒 Seguridad

- ✅ Credenciales almacenadas en variables de entorno (`.env`)
- ✅ Archivo `.env` excluido de Git (`.gitignore`)
- ✅ Modelos binarios no versionados
- ✅ Logs con información sensible protegidos
- ✅ Uso de librería moderna `alpaca-py` (sin vulnerabilidades conocidas)
- ✅ Paper trading por defecto (simulado, sin riesgo real)

## 🐛 Solución de Problemas

### Error: "No module named 'telegram'"

```bash
pip install python-telegram-bot
```

### Error: "No module named 'alpaca'"

La librería nueva es `alpaca-py`:

```bash
pip install alpaca-py
```

### Error: "Credenciales de Telegram no configuradas"

Asegúrate de haber creado el archivo `.env` con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`.

### Error: "No se pudieron descargar datos"

Verifica tu conexión a internet. El sistema usa `yfinance` que requiere conexión activa.

### Error: "No se pudo conectar con Alpaca"

Verifica que:
1. El archivo `.env` contiene `APCA_API_KEY_ID` y `APCA_API_SECRET_KEY`
2. Las credenciales son de **Paper Trading** (prefijo `PK`)
3. Las credenciales están activas en tu cuenta de Alpaca

### El modelo tarda mucho en entrenar

Es normal. El Walk-Forward Analysis entrena múltiples modelos secuencialmente:
- **Computadora moderna**: 15-30 minutos
- **Computadora antigua**: 45-60 minutos
- El sistema debe procesar ~8 años de datos históricos

### El scheduler no se ejecuta a la hora esperada

- Verifica que la hora está en formato 24h: `"17:00"` no `"5:00 PM"`
- Confirma la zona horaria de tu sistema:
  - Windows: `Get-Date` (PowerShell)
  - Linux: `date`
- El scheduler usa la hora LOCAL de tu sistema

### El bot se detuvo inesperadamente

- Revisa `logs/bz_alpha_errors.log` para ver el error específico
- Verifica que el proceso sigue corriendo:
  - Windows: `Get-Process python`
  - Linux: `ps aux | grep run_bot`
- Considera configurarlo como servicio de sistema para auto-reinicio

---

## 🔧 Diferencias entre Windows y Linux

Esta sección explica por qué los comandos son diferentes entre sistemas operativos.

### Estructura del Entorno Virtual

Cuando creas un entorno virtual con `python -m venv venv`, Python crea una estructura de carpetas diferente según el sistema operativo:

**Windows:**
```
venv/
├── Scripts/
│   ├── activate.bat       # Script de activación para CMD
│   ├── Activate.ps1       # Script de activación para PowerShell
│   ├── python.exe         # Ejecutable de Python
│   └── pip.exe            # Ejecutable de pip
└── Lib/
    └── site-packages/     # Paquetes instalados
```

**Linux / Ubuntu:**
```
venv/
├── bin/
│   ├── activate           # Script de activación para bash/zsh
│   ├── python             # Ejecutable de Python (symlink)
│   └── pip                # Ejecutable de pip (symlink)
└── lib/
    └── python3.X/
        └── site-packages/ # Paquetes instalados
```

### Diferencias Clave

| Aspecto | Windows | Linux / Ubuntu |
|---------|---------|----------------|
| **Carpeta de ejecutables** | `Scripts` | `bin` |
| **Extensión de Python** | `python.exe` | `python` (sin extensión) |
| **Script de activación** | `activate.bat` o `Activate.ps1` | `activate` |
| **Comando de activación** | `.\venv\Scripts\activate` | `source venv/bin/activate` |
| **Ruta completa a Python** | `.\venv\Scripts\python.exe` | `venv/bin/python` |
| **Separador de rutas** | `\` (backslash) | `/` (forward slash) |

### ¿Por qué esta diferencia?

Esta diferencia existe porque:

1. **Convenciones históricas**: Unix/Linux siempre ha usado `bin/` (binary) para ejecutables, mientras que Windows usa `Scripts/`
2. **Extensiones de archivo**: Windows requiere `.exe` para identificar ejecutables, Linux no usa extensión
3. **Sistema de archivos**: Windows y Linux tienen sistemas de archivos diferentes con convenciones distintas
4. **Scripts de shell**: Windows usa `.bat` o `.ps1`, Linux usa scripts bash sin extensión

### ¿Afecta esto al funcionamiento del bot?

**No.** El bot funciona exactamente igual en ambos sistemas operativos. Solo cambian los comandos para:
- Activar el entorno virtual
- Ejecutar Python directamente (sin activar el entorno)

Una vez que el entorno está activado o ejecutas con la ruta completa, el código Python es **idéntico** en ambos sistemas.

### Regla General

**Después de activar el entorno virtual**, los comandos son iguales:

```bash
# Ambos sistemas (después de activar venv)
pip install -r requirements.txt
python main.py
python run_bot.py
```

**Sin activar el entorno virtual**, usa rutas completas específicas del sistema:

**Windows:**
```powershell
.\venv\Scripts\python.exe main.py
```

**Linux / Ubuntu:**
```bash
venv/bin/python main.py
```

---

## 📝 Logs

El sistema genera logs detallados en `logs/`:

- **bz_alpha.log**: Log completo de todas las operaciones
  - Inicio y fin de ejecuciones
  - Decisiones del modelo
  - Órdenes ejecutadas
  - Heartbeats del scheduler
  - Información de debug

- **bz_alpha_errors.log**: Solo errores y warnings críticos
  - Errores de conexión
  - Fallos en órdenes
  - Excepciones no esperadas

**Características del sistema de logging:**
- ✅ Rotación automática cuando alcanzan 10MB
- ✅ Mantiene hasta 5 archivos históricos
- ✅ Formato timestamp detallado
- ✅ Niveles de severidad (DEBUG, INFO, WARNING, ERROR, CRITICAL)

**Ver logs en tiempo real:**

**Windows:**
```powershell
Get-Content logs\bz_alpha.log -Wait -Tail 50
```

**Linux:**
```bash
tail -f logs/bz_alpha.log
```

---

## 🚧 Estado del Proyecto

**Versión Actual**: v2.1-risk-managed (Sistema Automático con Gestión de Riesgo)

**Estado**: ✅ ✅ ✅ **Completamente Funcional y Listo para Paper Trading Autónomo**

### Características Implementadas

**Sistema Core:**
- ✅ Sistema de logging profesional con rotación
- ✅ Persistencia de modelos (guardar/cargar)
- ✅ Notificaciones en tiempo real por Telegram
- ✅ Integración con broker Alpaca (librería moderna `alpaca-py`)
- ✅ Sistema de scheduling automático (ejecuta diariamente)
- ✅ Manejo robusto de errores en producción

**Trading Automático (v2.1):**
- ✅ Ejecución automática de órdenes de compra
- ✅ Ejecución automática de órdenes de venta (cierre)
- ✅ Verificación de estado de posiciones
- ✅ Árbol de decisiones completo (4 casos cubiertos)
- ✅ Gestión de riesgo conservadora (10% por operación)
- ✅ Notificaciones detalladas de cada acción

**Gestión de Riesgo:**
- ✅ Tamaño de posición fijo (10% del efectivo)
- ✅ Sin apalancamiento (usa `cash` no `buying_power`)
- ✅ Capital preservado (90% siempre disponible)
- ✅ Prevención de over-trading (no duplica posiciones)

### Próximos Pasos (Opcionales)

- [ ] Gestión de riesgo dinámica (ajustar % según volatilidad)
- [ ] Dashboard web en tiempo real
- [ ] Backtesting multi-activo (ETH, LTC, etc.)
- [ ] Trailing stop loss dinámico en tiempo real
- [ ] Alertas de drawdown
- [ ] Migración a cuenta real (solo después de validación exhaustiva)

Consulta `DEPLOYMENT_CHECKLIST.md` para el plan completo.

---

## 🎓 Mejores Prácticas

### Para Paper Trading
✅ **Monitoreo regular**: Revisa los logs al menos una vez por semana  
✅ **Backups**: Haz backup del modelo y configuraciones regularmente  
✅ **Testing**: Prueba el bot manualmente antes de automatizar  
✅ **Paper Trading extensivo**: Usa paper trading mínimo 3-6 meses  
✅ **Notificaciones activas**: Mantén Telegram configurado para estar al tanto  
✅ **Documentación**: Registra tus observaciones y ajustes  

### Para Migración a Cuenta Real (Futuro)
⚠️ **Validación exhaustiva**: Mínimo 6 meses en paper trading con buenos resultados  
⚠️ **Capital pequeño**: Comienza con 1-5% de tu capital total  
⚠️ **Stop loss global**: Define una pérdida máxima total aceptable  
⚠️ **Monitoreo diario**: Revisa los logs TODOS los días  
⚠️ **Plan de contingencia**: Ten un plan para detener el bot si algo va mal  

---

## 📚 Recursos Adicionales

**Librerías utilizadas:**
- **yfinance**: https://github.com/ranaroussi/yfinance
- **XGBoost**: https://xgboost.readthedocs.io/
- **pandas-ta**: https://github.com/twopirllc/pandas-ta
- **scikit-learn**: https://scikit-learn.org/

**APIs y servicios:**
- **Alpaca Markets**: https://alpaca.markets/docs/
- **alpaca-py (librería oficial)**: https://alpaca.markets/docs/python-sdk/
- **Telegram Bot API**: https://core.telegram.org/bots/api
- **python-telegram-bot**: https://python-telegram-bot.readthedocs.io/

**Trading algorítmico:**
- **QuantConnect**: https://www.quantconnect.com/docs/
- **Backtrader**: https://www.backtrader.com/

---

## ⚠️ Disclaimer

Este sistema es solo para fines **educativos y de investigación**. El trading algorítmico conlleva **riesgos significativos**:

- ⚠️ Puedes perder parte o todo tu capital
- ⚠️ Los resultados pasados **NO garantizan** resultados futuros
- ⚠️ El mercado de criptomonedas es altamente volátil
- ⚠️ Errores de software pueden resultar en pérdidas
- ⚠️ Las condiciones de mercado cambian constantemente

**Recomendaciones:**
- ✅ Usa **SOLO** paper trading hasta estar 100% seguro
- ✅ Nunca inviertas dinero que no puedas permitirte perder
- ✅ Entiende completamente cómo funciona el sistema antes de usar dinero real
- ✅ Consulta con un asesor financiero profesional
- ✅ Empieza con cantidades muy pequeñas si decides usar dinero real

**NO se proporciona ninguna garantía** sobre el rendimiento en trading real.

**Este software se proporciona "tal cual", sin garantías de ningún tipo.**

---

## 👥 Contribuciones

Este es un proyecto privado en desarrollo. Si tienes sugerencias o encuentras bugs, contacta al equipo de desarrollo.

---

## 📄 Licencia

Uso interno - Todos los derechos reservados.

---

**Desarrollado por el equipo BZ Alpha** 🚀

*Última actualización: 2025-10-15*  
*Versión: v2.1-risk-managed*

---

## 📋 Resumen Rápido de Comandos

### Instalación Inicial

**Windows:**
```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

**Linux / Ubuntu:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Flujo de Trabajo Completo

**1. Entrenar el modelo (una sola vez o cuando quieras actualizar):**

**Windows:**
```powershell
.\venv\Scripts\python.exe main.py  # Con ejecutar_pipeline_backtest()
```

**Linux / Ubuntu:**
```bash
python main.py  # Con ejecutar_pipeline_backtest()
```

**2. Probar el bot manualmente (opcional):**

**Windows:**
```powershell
.\venv\Scripts\python.exe main.py  # Con ejecutar_bot_en_vivo()
```

**Linux / Ubuntu:**
```bash
python main.py  # Con ejecutar_bot_en_vivo()
```

**3. Activar el scheduler para operación autónoma (recomendado):**

**Windows:**
```powershell
.\venv\Scripts\python.exe run_bot.py
```

**Linux / Ubuntu:**
```bash
python run_bot.py
# O en background: nohup python run_bot.py > scheduler.log 2>&1 &
```

**4. Monitorear logs:**

**Windows:**
```powershell
Get-Content logs\bz_alpha.log -Wait -Tail 50
```

**Linux / Ubuntu:**
```bash
tail -f logs/bz_alpha.log
```

---

¡Tu bot BZ Alpha está listo para operar de forma autónoma en paper trading! 🎉📈
