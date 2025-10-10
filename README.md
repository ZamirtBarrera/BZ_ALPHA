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

### Configuración para Producción (Futuro)

Para ejecutar el bot en modo producción con operaciones reales, necesitarás configurar adicionalmente:

- API del broker (Alpaca, Binance, etc.)
- Parámetros de gestión de riesgo
- Scheduler para ejecución automática

Consulta `DEPLOYMENT_CHECKLIST.md` para más detalles.

## 🚀 Uso

### Ejecutar Backtest Completo

```bash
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

## 🚧 Estado del Proyecto

**Versión Actual**: v1.2 (Backtest Optimizado)

**Estado**: ✅ Listo para Paper Trading

**Próximos Pasos**:
- [ ] Integración con broker (Alpaca/Binance)
- [ ] Modo de trading en vivo
- [ ] Dashboard web en tiempo real
- [ ] Backtesting multi-activo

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

