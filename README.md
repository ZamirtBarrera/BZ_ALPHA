# 🚀 BZ Alpha - Sistema de Trading Algorítmico v1.2

Sistema profesional de trading algorítmico con Machine Learning para Bitcoin (BTC-USD).

## 📊 Características Principales

- ✅ **Walk-Forward Analysis**: Validación robusta sin look-ahead bias
- ✅ **Machine Learning**: XGBoost con optimización de hiperparámetros
- ✅ **Trailing Stop Loss Dinámico**: Optimizado mediante experimentación
- ✅ **Logging Profesional**: Sistema de logs persistentes con rotación automática
- ✅ **Persistencia de Modelos**: Guardado y carga de modelos entrenados
- ✅ **Notificaciones en Tiempo Real**: Alertas por Telegram
- ✅ **Análisis Técnico Avanzado**: 10 características técnicas optimizadas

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

### Paso 1: Clonar el Repositorio

```bash
git clone <url-del-repositorio>
cd BZ_ALPHA
```

### Paso 2: Crear Entorno Virtual

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

### Paso 3: Instalar Dependencias

```bash
pip install -r requirements.txt
```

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
- 📊 Operaciones de trading (en modo producción)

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
- ✅ Conexión establecida
- Balance de tu cuenta paper
- Precio actual de BTC

### Configuración para Producción (Futuro)

Para ejecutar el bot en modo producción con operaciones reales, necesitarás:

- ✅ API de Alpaca configurada (ya configurada para paper)
- [ ] Cambiar a credenciales de cuenta real
- [ ] Configurar parámetros de gestión de riesgo
- [ ] Configurar scheduler para ejecución automática
- [ ] Implementar sistema de gestión de posiciones

Consulta `DEPLOYMENT_CHECKLIST.md` para más detalles.

## 🚀 Uso

El sistema tiene dos modos de operación:

### Modo 1: Backtest y Entrenamiento

Ejecuta el pipeline completo de backtesting y entrenamiento:

```bash
# En main.py, descomentar:
# ejecutar_pipeline_backtest()
python main.py
```

Este comando ejecutará:
1. ✅ Descarga de datos históricos
2. ✅ Creación de características técnicas
3. ✅ Optimización de hiperparámetros
4. ✅ Walk-Forward Analysis
5. ✅ Análisis de importancia de características
6. ✅ Optimización de Trailing Stop Loss
7. ✅ Entrenamiento del modelo final
8. ✅ Guardado del modelo para producción
9. ✅ Generación de gráficos

**Usa este modo cuando:**
- Quieras re-entrenar el modelo con nuevos datos
- Necesites optimizar hiperparámetros
- Quieras evaluar el rendimiento histórico

### Modo 2: Bot en Vivo (Paper Trading)

Ejecuta el bot en modo trading con el modelo pre-entrenado:

```bash
# En main.py, descomentar:
# ejecutar_bot_en_vivo()
python main.py
```

Este comando ejecutará:
1. ✅ Carga el modelo pre-entrenado
2. ✅ Conecta con Alpaca (paper trading)
3. ✅ Obtiene precio actual del mercado
4. ✅ Descarga datos históricos recientes
5. ✅ Genera características técnicas actualizadas
6. ✅ Hace predicción con el modelo
7. ✅ Notifica la decisión por Telegram
8. ✅ Registra todo en los logs

**Usa este modo cuando:**
- Quieras obtener señales de trading diarias
- Estés probando el bot en paper trading
- Necesites decisiones en tiempo real

**Nota:** Para usar el modo en vivo, primero debes:
1. Ejecutar el Modo 1 al menos una vez para entrenar el modelo
2. Configurar las credenciales de Alpaca
3. Configurar Telegram (opcional pero recomendado)

### Resultados Generados

Después de la ejecución, encontrarás:

```
BZ_ALPHA/
├── logs/
│   ├── bz_alpha.log           # Log completo de la ejecución
│   └── bz_alpha_errors.log    # Solo errores
├── models/
│   └── bz_alpha_model.joblib  # Modelo entrenado listo para producción
└── charts/
    └── backtest_final_*.png   # Gráficos de rendimiento
```

## 📁 Estructura del Proyecto

```
BZ_ALPHA/
├── main.py                     # Script principal
├── requirements.txt            # Dependencias
├── .env                        # Credenciales (no versionado)
├── .gitignore                  # Archivos ignorados por Git
├── README.md                   # Este archivo
├── DEPLOYMENT_CHECKLIST.md     # Lista de verificación para despliegue
├── VERSION.md                  # Historial de versiones
├── src/
│   ├── __init__.py
│   ├── config.py               # Configuración global
│   ├── logger_config.py        # Sistema de logging
│   ├── notifications.py        # Sistema de notificaciones
│   ├── data_manager.py         # Descarga de datos
│   ├── feature_engineering.py  # Creación de características
│   ├── model_trainer.py        # Entrenamiento de modelos
│   └── backtester.py           # Backtesting y análisis
├── logs/                       # Logs (generado automáticamente)
├── models/                     # Modelos entrenados (generado)
└── charts/                     # Gráficos (generado)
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

- **Tipo**: Long-Only (solo compras)
- **Modelo**: XGBoost con hiperparámetros optimizados
- **Señal de Entrada**: Predicción del modelo = 1
- **Señal de Salida**: Predicción = 0 o activación del Trailing Stop Loss
- **Trailing Stop Loss**: 20% (optimizado)
- **Costos de Transacción**: 0.1% por operación

## 📊 Métricas de Evaluación

- **Rendimiento Total**: Retorno acumulado sobre el período
- **Sharpe Ratio**: Relación riesgo-retorno (anualizado)
- **Max Drawdown**: Máxima pérdida desde un pico
- **Volatilidad**: Desviación estándar de retornos (anualizada)

## 🔒 Seguridad

- ✅ Credenciales almacenadas en variables de entorno
- ✅ Archivo `.env` excluido de Git
- ✅ Modelos binarios no versionados
- ✅ Logs con información sensible protegidos

## 🐛 Solución de Problemas

### Error: "No module named 'telegram'"

```bash
pip install python-telegram-bot
```

### Error: "Credenciales de Telegram no configuradas"

Asegúrate de haber creado el archivo `.env` con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`.

### Error: "No se pudieron descargar datos"

Verifica tu conexión a internet. El sistema usa `yfinance` que requiere conexión.

### El modelo tarda mucho en entrenar

Es normal. El Walk-Forward Analysis entrena múltiples modelos. En una computadora moderna, puede tomar entre 10-30 minutos.

## 📝 Logs

El sistema genera logs detallados en `logs/`:

- **bz_alpha.log**: Log completo de todas las operaciones
- **bz_alpha_errors.log**: Solo errores y warnings críticos

Los logs rotan automáticamente cuando alcanzan 10MB.

## ⏰ Ejecución Automática (Scheduling)

Una vez que hayas probado el bot manualmente y estés satisfecho con su funcionamiento, puedes ponerlo en modo **totalmente autónomo** usando el sistema de scheduling integrado.

### ¿Qué es el Scheduler?

El scheduler es un script que mantiene el bot en ejecución continua y programa la ejecución automática de la lógica de trading todos los días a una hora específica. El bot permanecerá activo indefinidamente, ejecutándose automáticamente cada día sin intervención manual.

### Configuración del Scheduler

#### Paso 1: Verificar Requisitos Previos

Antes de activar el scheduler, asegúrate de que:
- ✅ Has ejecutado el backtest al menos una vez (`ejecutar_pipeline_backtest()`)
- ✅ Existe el modelo entrenado en `models/bz_alpha_model.joblib`
- ✅ Las credenciales de Alpaca están configuradas en `.env`
- ✅ Las credenciales de Telegram están configuradas (recomendado)
- ✅ Has probado manualmente `ejecutar_bot_en_vivo()` y funciona correctamente

#### Paso 2: Configurar Hora de Ejecución

Abre el archivo `run_bot.py` y ajusta la hora de ejecución si lo deseas:

```python
# En run_bot.py, línea ~25
HORA_EJECUCION = "17:00"  # Formato 24h - hora LOCAL de tu sistema
```

**Recomendaciones de horario:**
- **17:00** (5:00 PM) - Después del cierre del mercado de Nueva York
- **09:00** (9:00 AM) - Antes de la apertura del mercado
- **21:00** (9:00 PM) - Análisis nocturno para el día siguiente

**Nota:** La hora es en la zona horaria LOCAL de tu sistema. Si estás en México y configuras "17:00", el bot se ejecutará a las 5:00 PM hora de México.

#### Paso 3: Iniciar el Scheduler

Para activar el bot en modo autónomo, **ya no ejecutes** `python main.py`. En su lugar:

```bash
python run_bot.py
```

Verás una salida similar a:

```
================================================================================
  BZ ALPHA v1.2 - Sistema de Trading Automatizado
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

[2025-10-10 14:30:00] [INFO] ✅ Tarea programada configurada exitosamente
[2025-10-10 14:30:00] [INFO] ⏳ Tiempo hasta próxima ejecución: 2h 30m
[2025-10-10 14:30:00] [INFO] 📅 Fecha y hora de próxima ejecución: 2025-10-10 17:00:00
```

#### Paso 4: Dejar el Scheduler Corriendo

El scheduler permanecerá activo indefinidamente. Opciones para mantenerlo corriendo:

**Opción A: Terminal Abierta** (Desarrollo/Testing)
- Deja la terminal abierta
- El bot se ejecutará mientras la terminal esté activa
- Para detener: Presiona `Ctrl+C`

**Opción B: Ejecutar en Background** (Linux/Mac)
```bash
# Ejecutar en background
nohup python run_bot.py > scheduler.log 2>&1 &

# Ver el proceso
ps aux | grep run_bot.py

# Detener el proceso
kill [PID]
```

**Opción C: Como Servicio de Sistema** (Producción - Linux)
```bash
# Crear un servicio systemd
sudo nano /etc/systemd/system/bzalpha.service

# Contenido del servicio:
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

# Activar el servicio
sudo systemctl enable bzalpha
sudo systemctl start bzalpha

# Ver estado
sudo systemctl status bzalpha
```

**Opción D: Programador de Tareas** (Windows)
1. Abre "Programador de tareas"
2. Crear tarea básica
3. Desencadenador: Al iniciar el sistema
4. Acción: Ejecutar `C:\ruta\a\python.exe C:\ruta\a\run_bot.py`
5. Configurar para que se ejecute incluso si no hay sesión iniciada

### Características del Scheduler

El scheduler incluye las siguientes características robustas:

#### ✅ Ejecución Automática Diaria
- Se ejecuta exactamente a la hora programada cada día
- No requiere intervención manual

#### ✅ Manejo Robusto de Errores
- Si ocurre un error durante la ejecución, el scheduler NO se detendrá
- Registrará el error en los logs
- Notificará por Telegram
- Continuará activo para la próxima ejecución

#### ✅ Logging Completo
- Registra todos los eventos del scheduler
- Heartbeat cada hora para confirmar que está activo
- Logs en `logs/bz_alpha.log`

#### ✅ Notificaciones por Telegram
- Al iniciar el scheduler
- Al ejecutarse cada día
- Al detener el scheduler
- En caso de errores

#### ✅ Monitoreo de Salud
- El scheduler envía un "heartbeat" cada hora al log
- Puedes confirmar que está vivo revisando `logs/bz_alpha.log`

### Monitoreo del Bot en Producción

Una vez que el scheduler esté corriendo:

#### Ver los Logs en Tiempo Real
```bash
# Linux/Mac
tail -f logs/bz_alpha.log

# Windows PowerShell
Get-Content logs/bz_alpha.log -Wait
```

#### Verificar que el Scheduler está Activo
```bash
# Revisar las últimas líneas del log
tail -n 50 logs/bz_alpha.log | grep SCHEDULER
```

Deberías ver algo como:
```
[2025-10-10 14:00:00] [INFO] [SCHEDULER] ❤️ Heartbeat: Scheduler activo
[2025-10-10 15:00:00] [INFO] [SCHEDULER] ❤️ Heartbeat: Scheduler activo
```

#### Verificar las Notificaciones de Telegram
Recibirás notificaciones automáticas:
- 🚀 Cuando se inicia el scheduler
- 🤖 Cada vez que se ejecuta el bot
- ✅ Cuando se completa exitosamente
- 🚨 Si ocurre algún error
- 🛑 Cuando se detiene el scheduler

### Detener el Bot Autónomo

Para detener el scheduler:

1. **Si está en terminal visible**: Presiona `Ctrl+C`
2. **Si está en background**: `kill [PID]`
3. **Si es un servicio**: `sudo systemctl stop bzalpha`

Recibirás una notificación por Telegram confirmando que el bot se detuvo.

### Solución de Problemas del Scheduler

#### El scheduler no se ejecuta a la hora esperada

- Verifica que la hora está en formato 24h: `"17:00"` no `"5:00 PM"`
- Confirma la zona horaria de tu sistema: `date` (Linux/Mac) o `Get-Date` (Windows)
- El scheduler usa la hora LOCAL de tu sistema

#### El bot se detuvo inesperadamente

- Revisa `logs/bz_alpha_errors.log` para ver el error
- Verifica que el proceso sigue corriendo: `ps aux | grep run_bot`
- Considera configurarlo como servicio de sistema para auto-reinicio

#### No recibo notificaciones de Telegram

- Verifica que `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` están en `.env`
- Prueba enviando una notificación manual desde Python
- El scheduler seguirá funcionando aunque Telegram falle

### Mejores Prácticas

✅ **Monitoreo Regular**: Revisa los logs al menos una vez por semana  
✅ **Backups**: Haz backup del modelo y configuraciones regularmente  
✅ **Testing**: Prueba el bot manualmente antes de automatizar  
✅ **Paper Trading**: Usa paper trading hasta estar 100% seguro  
✅ **Notificaciones**: Mantén Telegram configurado para estar al tanto  

### Resumen Rápido

```bash
# 1. Preparación
python main.py  # Ejecutar backtest (modo 1)

# 2. Prueba manual
python main.py  # Ejecutar bot en vivo una vez (modo 2)

# 3. Automatización
python run_bot.py  # Dejar corriendo indefinidamente
```

Con el scheduler activo, BZ Alpha está completamente automatizado y operará de forma autónoma, generando señales diarias de trading sin intervención manual. 🤖

## 🚧 Estado del Proyecto

**Versión Actual**: v1.2 (Sistema Completamente Automatizado)

**Estado**: ✅ ✅ ✅ **Completamente Funcional y Listo para Paper Trading**

**Características Implementadas:**
- ✅ Sistema de logging profesional con rotación
- ✅ Persistencia de modelos (guardar/cargar)
- ✅ Notificaciones en tiempo real por Telegram
- ✅ Integración con broker Alpaca (paper trading)
- ✅ Modo de trading en vivo funcional
- ✅ Sistema de scheduling automático
- ✅ Manejo robusto de errores en producción

**Próximos Pasos (Opcionales):**
- [ ] Implementar ejecución automática de órdenes
- [ ] Sistema de gestión de riesgo dinámico
- [ ] Dashboard web en tiempo real
- [ ] Backtesting multi-activo
- [ ] Migración a cuenta real (cuando esté validado)

Consulta `DEPLOYMENT_CHECKLIST.md` para el plan completo.

## 📚 Recursos Adicionales

- **Documentación de yfinance**: https://github.com/ranaroussi/yfinance
- **Documentación de XGBoost**: https://xgboost.readthedocs.io/
- **Telegram Bot API**: https://core.telegram.org/bots/api
- **python-telegram-bot**: https://python-telegram-bot.readthedocs.io/

## ⚠️ Disclaimer

Este sistema es solo para fines educativos y de investigación. El trading algorítmico conlleva riesgos significativos. Nunca inviertas dinero que no puedas permitirte perder. Los resultados pasados no garantizan resultados futuros.

**NO se proporciona ninguna garantía** sobre el rendimiento en trading real.

## 👥 Contribuciones

Este es un proyecto privado en desarrollo. Si tienes sugerencias o encuentras bugs, contacta al equipo.

## 📄 Licencia

Uso interno - Todos los derechos reservados.

---

**Desarrollado por el equipo BZ Alpha** 🚀

*Última actualización: 2025-10-10*

