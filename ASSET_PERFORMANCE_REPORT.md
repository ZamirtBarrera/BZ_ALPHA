# BZ Alpha - Asset Performance Report

**Estado del Portafolio: Transición y Estabilización Técnica**

---

## 🚨 Actualización Crítica (Enero 2026) - Cuarentena de Activos

Se ha detectado una incompatibilidad persistente entre la estrategia de ejecución y las limitaciones de la API de Alpaca (Paper Trading) para ciertos criptoactivos.

**Activos en Cuarentena / Eliminación:**
1. **SOL-USD (Solana):** Error de sincronización de inventario (`qty must be > 0`). Desincronización entre base de datos local y API.
2. **BNB-USD (Binance Coin):** Error 422 (`Asset not tradeable`). Restricciones regulatorias en el proveedor de datos de Alpaca.
3. **ADA-USD (Cardano):** Error de resolución de símbolos (`ADA-USD` vs `ADA/USD`).

**Acción Inmediata:**
- Estos activos serán retirados del `Fleet` activo en la rama `refactor/asset-replacement`.
- Se inicia proceso de búsqueda ("Lab Search") para encontrar sustitutos con alta liquidez y compatibilidad API (Ej: UNI, LTC, LINK, MATIC).

---

## 📊 Resumen Ejecutivo

BZ Alpha ha evolucionado de un sistema simple de trading de Bitcoin a un sistema institucional multidivisa. Después de una expansión masiva a 20 activos y una purga rigurosa basada en criterios de rendimiento y estabilidad, el sistema se ha consolidado en los **"Elite 7"** activos que cumplen con los estándares de calidad institucional y son técnicamente compatibles con la API de ejecución.

**Criterios de Selección:**
- ✅ Profit Factor > 2.0
- ✅ Rendimiento positivo consistente
- ✅ Estabilidad de parámetros validada
- ✅ Sharpe Ratio positivo en Holdout
- ✅ **NUEVO:** Compatibilidad técnica con API de Alpaca (Paper Trading)

---

## 🏆 Los "Elite 7" - Activos Estables Actuales

El núcleo estable del sistema que se mantiene en ejecución:

### Criptomonedas Operativas

#### 1. **BTC-USD** (Bitcoin)
- **Ticker**: BTC-USD
- **Configuración**: `src/config/assets/btc_usd.py`
- **Razón de Selección**: 
  - Activo fundacional del sistema
  - Profit Factor > 2.0 validado
  - Rendimiento consistente en múltiples períodos
  - Alta liquidez y estabilidad de mercado
  - ✅ **Ejecución técnica correcta sin errores de API**
- **Características**: Mayor capitalización de mercado, referencia del ecosistema crypto. Piedra angular del sistema. Funciona correctamente.

#### 2. **ETH-USD** (Ethereum)
- **Ticker**: ETH-USD
- **Configuración**: `src/config/assets/eth_usd.py`
- **Razón de Selección**:
  - Segunda criptomoneda por capitalización
  - Correlación moderada con BTC (diversificación)
  - Profit Factor > 2.0
  - Volatilidad manejable para el sistema
  - ✅ **Ejecución estable sin problemas de sincronización**
- **Características**: Plataforma de smart contracts líder. Alta correlación, ejecución estable.

#### 3. **DOGE-USD** (Dogecoin)
- **Ticker**: DOGE-USD
- **Configuración**: `src/config/assets/doge_usd.py`
- **Razón de Selección**:
  - Profit Factor > 2.0
  - Alto rendimiento en backtesting
  - Volatilidad adecuada para estrategia swing
  - Correlación moderada con mercado crypto
  - ✅ **Ejecución técnica correcta**
- **Características**: Meme coin con alta adopción, volatilidad característica. Volatilidad alta, pero ejecución técnica correcta.

#### 4. **AVAX-USD** (Avalanche)
- **Ticker**: AVAX-USD
- **Configuración**: `src/config/assets/avax_usd.py`
- **Razón de Selección**:
  - Profit Factor > 2.0
  - Rendimiento alto en validación
  - Volatilidad manejable
  - Tendencia alcista validada
  - ⚠️ **(En observación) Ejecución estable hasta el momento**
- **Características**: Blockchain de capa 1, competidor de Ethereum.

### Acciones Operativas (Sin problemas de API)

#### 5. **AAPL** (Apple Inc.)
- **Ticker**: AAPL
- **Configuración**: `src/config/assets/aapl.py`
- **Razón de Selección**:
  - Profit Factor > 2.0
  - Rendimiento positivo consistente
  - Estabilidad de parámetros validada
  - Alta liquidez y volumen
  - ✅ **Ejecución impecable en horario de mercado**
- **Características**: Acción blue-chip, líder en tecnología, estabilidad institucional. Ejecución impecable en horario de mercado.

#### 6. **NVDA** (NVIDIA Corporation)
- **Ticker**: NVDA
- **Configuración**: `src/config/assets/nvda.py`
- **Razón de Selección**:
  - Profit Factor > 2.0
  - Alto rendimiento en validación
  - Tendencia alcista sostenida (AI/ML)
  - Volatilidad manejable
  - ✅ **Ejecución estable sin errores**
- **Características**: Líder en chips de IA, crecimiento exponencial. Líder de volatilidad positiva en acciones.

#### 7. **TSLA** (Tesla Inc.)
- **Ticker**: TSLA
- **Configuración**: `src/config/assets/tsla.py`
- **Razón de Selección**:
  - Profit Factor > 2.0
  - Rendimiento positivo
  - Volatilidad adecuada para swing trading
  - Correlación baja con mercado tradicional
  - ✅ **Ejecución estable sin errores**
- **Características**: Vehículos eléctricos, energía renovable, alta volatilidad característica. Excelente para Swing Trading.

#### 8. **MSTR** (MicroStrategy Incorporated)
- **Ticker**: MSTR
- **Configuración**: `src/config/assets/mstr.py`
- **Razón de Selección**:
  - Profit Factor > 2.0
  - Alto rendimiento validado
  - Correlación alta con BTC (proxy de Bitcoin)
  - Estabilidad relativa
  - ✅ **Funciona sin errores de API crypto**
- **Características**: Proxy institucional de Bitcoin, alta exposición a BTC. Funciona sin errores de API crypto.

---

## 🚫 Activos en Cuarentena - Problemas Técnicos de API

Los siguientes activos fueron removidos del portafolio activo debido a incompatibilidades técnicas con la API de Alpaca (Paper Trading):

### Criptomonedas en Cuarentena (3 activos)

#### 1. **SOL-USD** (Solana)
- **Ticker**: SOL-USD
- **Configuración**: `src/config/assets/sol_usd.py`
- **Razón de Cuarentena**:
  - ⚠️ Error de sincronización de inventario (`qty must be > 0`)
  - ⚠️ Desincronización entre base de datos local y API
  - ❌ Incompatibilidad persistente con estrategia de ejecución
- **Estado Anterior**: Formaba parte de los "Elite 10" con Profit Factor > 2.0
- **Acción**: Retirado del Fleet activo. Búsqueda de sustituto en proceso.

#### 2. **BNB-USD** (Binance Coin)
- **Ticker**: BNB-USD
- **Configuración**: `src/config/assets/bnb_usd.py`
- **Razón de Cuarentena**:
  - ⚠️ Error 422 (`Asset not tradeable`)
  - ⚠️ Restricciones regulatorias en el proveedor de datos de Alpaca
  - ❌ No disponible para trading en Paper Trading
- **Estado Anterior**: Formaba parte de los "Elite 10" con Profit Factor > 2.0
- **Acción**: Retirado del Fleet activo. Búsqueda de sustituto en proceso.

#### 3. **ADA-USD** (Cardano)
- **Ticker**: ADA-USD
- **Configuración**: `src/config/assets/ada_usd.py`
- **Razón de Cuarentena**:
  - ⚠️ Error de resolución de símbolos (`ADA-USD` vs `ADA/USD`)
  - ⚠️ Inconsistencia en formato de símbolo entre sistema y API
  - ❌ No se puede resolver correctamente el símbolo
- **Estado Anterior**: Fue purgado anteriormente, pero ahora también tiene problemas técnicos
- **Acción**: Retirado del Fleet activo. Búsqueda de sustituto en proceso.

**Nota**: Estos activos pueden tener excelente rendimiento en backtesting, pero las limitaciones técnicas de la API impiden su ejecución en producción. Se está trabajando en encontrar sustitutos con alta liquidez y compatibilidad API (ej: UNI, LTC, LINK, MATIC).

---

## 🗑️ Los "Purgados" - Activos Eliminados

Los siguientes 10 activos fueron eliminados del portafolio después de la purga rigurosa:

### Acciones Purgadas (7 activos)

#### 1. **AMZN** (Amazon.com Inc.)
- **Ticker**: AMZN
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento inconsistente
  - ❌ Inestabilidad de parámetros en validación
- **Observaciones**: Volatilidad alta sin compensación en rendimiento, parámetros inestables

#### 2. **META** (Meta Platforms Inc.)
- **Ticker**: META
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento bajo o negativo
  - ❌ Inestabilidad en validación
- **Observaciones**: Cambios regulatorios y volatilidad del sector tech afectaron rendimiento

#### 3. **GOOGL** (Alphabet Inc.)
- **Ticker**: GOOGL
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento inconsistente
  - ❌ Parámetros inestables
- **Observaciones**: Alta competencia en sector tech, volatilidad sin compensación

#### 4. **MSFT** (Microsoft Corporation)
- **Ticker**: MSFT
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento bajo
  - ❌ Inestabilidad de parámetros
- **Observaciones**: A pesar de ser blue-chip, no cumplió criterios de rendimiento

#### 5. **NFLX** (Netflix Inc.)
- **Ticker**: NFLX
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento negativo o muy bajo
  - ❌ Alta volatilidad sin compensación
- **Observaciones**: Sector streaming competitivo, volatilidad alta

#### 6. **PLTR** (Palantir Technologies Inc.)
- **Ticker**: PLTR
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento inconsistente
  - ❌ Alta volatilidad
- **Observaciones**: Stock de crecimiento volátil, parámetros inestables

#### 7. **AMD** (Advanced Micro Devices Inc.)
- **Ticker**: AMD
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento bajo
  - ❌ Inestabilidad en validación
- **Observaciones**: Competencia intensa con NVDA, volatilidad sin compensación

### Criptomonedas Purgadas (3 activos)

#### 8. **COIN** (Coinbase Global Inc.)
- **Ticker**: COIN
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento negativo o muy bajo
  - ❌ Alta correlación con mercado crypto sin beneficios
- **Observaciones**: Acción de exchange crypto, volatilidad extrema

#### 9. **XRP-USD** (Ripple)
- **Ticker**: XRP-USD
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento inconsistente
  - ❌ Inestabilidad de parámetros
- **Observaciones**: Regulaciones pendientes, volatilidad por noticias

#### 10. **ADA-USD** (Cardano)
- **Ticker**: ADA-USD
- **Razón de Eliminación**:
  - ❌ Profit Factor < 2.0
  - ❌ Rendimiento bajo
  - ❌ Inestabilidad en validación
  - ⚠️ **ACTUALIZACIÓN**: También tiene problemas técnicos de API (ver sección Cuarentena)
- **Observaciones**: Desarrollo lento, volatilidad sin compensación en rendimiento. Además, problemas de resolución de símbolos con API.

---

## 📈 Métricas de Referencia

### Objetivos del Sistema

- **Profit Factor Objetivo**: > 2.0
  - Ratio de ganancias totales / pérdidas totales
  - Indica que las ganancias son al menos el doble de las pérdidas

- **Rendimiento Promedio Esperado**: Variable por activo
  - Depende de condiciones de mercado
  - Objetivo: Rendimiento positivo consistente

- **Sharpe Ratio Objetivo**: > 0
  - Relación riesgo-retorno positiva
  - Indica retorno ajustado por riesgo favorable

- **Max Drawdown Aceptable**: < -70%
  - Máxima caída desde un pico
  - Sistema diseñado para manejar drawdowns grandes

### Criterios de Purga

Un activo fue eliminado si cumplía **cualquiera** de estos criterios:

1. ❌ **Profit Factor < 2.0** en validación
2. ❌ **Rendimiento negativo** en Holdout
3. ❌ **Sharpe Ratio negativo** en Holdout
4. ❌ **Inestabilidad de parámetros** (filtro de vecinos fallido)
5. ❌ **Rendimiento inconsistente** entre Walk-Forward CV y Holdout

### Proceso de Purga

1. **Expansión Inicial**: 20 activos configurados y entrenados
2. **Validación Rigurosa**: Cada activo evaluado con 4 capas de validación
3. **Análisis de Métricas**: Profit Factor, Sharpe Ratio, Rendimiento
4. **Filtro de Estabilidad**: Validación de parámetros mediante vecinos
5. **Decisión Final**: 10 activos seleccionados, 10 eliminados
6. **Limpieza**: Archivos de configuración, modelos y reportes eliminados

---

## 📊 Distribución del Portafolio

### Por Tipo de Activo

- **Criptomonedas**: 4 activos (50%)
  - BTC-USD, ETH-USD, DOGE-USD, AVAX-USD (en observación)

- **Acciones**: 4 activos (50%)
  - AAPL, NVDA, TSLA, MSTR

**Nota**: Total de activos operativos reducido de 10 a 7-8 debido a cuarentena técnica.

### Por Sector

- **Tecnología**: 4 activos (AAPL, NVDA, TSLA, MSTR)
- **Blockchain/Crypto**: 4 activos (BTC-USD, ETH-USD, DOGE-USD, AVAX-USD)
- **Energía/Transporte**: 1 activo (TSLA)
- **Servicios Financieros**: 1 activo (MSTR como proxy BTC)

### Diversificación

El portafolio "Elite 7" ofrece:

- ✅ **Diversificación Geográfica**: Activos globales
- ✅ **Diversificación de Clase de Activo**: Crypto + Acciones
- ✅ **Diversificación de Correlación**: Activos con correlaciones variadas
- ✅ **Diversificación de Volatilidad**: Mix de activos estables y volátiles

---

## 🔄 Mantenimiento del Portafolio

### Re-evaluación Periódica

El portafolio se re-evalúa periódicamente:

1. **Auditoría Mensual**: `audit_fleet.py` evalúa rendimiento de todos los activos
2. **Re-entrenamiento Trimestral**: Modelos re-entrenados con datos actualizados
3. **Purga Anual**: Re-evaluación completa con criterios actualizados

### Criterios de Re-evaluación

Un activo puede ser eliminado en re-evaluación si:

- ❌ Profit Factor cae por debajo de 2.0
- ❌ Rendimiento negativo sostenido (> 3 meses)
- ❌ Sharpe Ratio negativo en validación reciente
- ❌ Inestabilidad de parámetros detectada

### Criterios de Adición

Un nuevo activo puede ser agregado si:

- ✅ Profit Factor > 2.0 en validación inicial
- ✅ Rendimiento positivo en Holdout
- ✅ Sharpe Ratio positivo
- ✅ Pasa filtro de estabilidad
- ✅ Correlación adecuada con portafolio existente

---

## 📝 Notas Finales

### Lecciones Aprendidas

1. **Calidad sobre Cantidad**: 7 activos bien validados y técnicamente estables > 20 activos con rendimiento marginal
2. **Validación Rigurosa**: El proceso de purga identificó activos que parecían prometedores pero fallaron en validación
3. **Compatibilidad Técnica es Crítica**: Un activo puede tener excelente backtesting pero ser inutilizable en producción si no es compatible con la API
4. **Diversificación Efectiva**: Mix de crypto y acciones ofrece mejor diversificación que solo un tipo
5. **Estabilidad Importa**: Profit Factor > 2.0 es un criterio sólido, pero la compatibilidad técnica es igualmente importante

### Próximos Pasos

- ✅ Monitoreo continuo de los "Elite 7"
- ✅ Re-entrenamiento periódico con datos actualizados
- 🔄 **Búsqueda activa de sustitutos** para activos en cuarentena (Lab Search)
- ✅ Evaluación de nuevos activos candidatos con foco en compatibilidad API
- ✅ Optimización de asignación de capital entre activos
- ✅ Resolución de problemas de sincronización de inventario para evitar futuras cuarentenas

---

## 📚 Archivos Relacionados

- **Configuraciones de Activos**: `src/config/assets/`
- **Modelos Entrenados**: `models/bz_alpha_model_*.joblib`
- **Reportes de Rendimiento**: `reports/trade_log_*.csv`
- **Resumen de Flota**: `reports/FLEET_PERFORMANCE_SUMMARY.csv`

---

**Reporte de Rendimiento de Activos v2.0**  
*Última actualización: Enero 2026*  
*Portafolio: Elite 7 Activos Estables (Transición Técnica)*






