# 🧹 PLAN DE LIMPIEZA - BZ ALPHA

**Fecha de Auditoría:** 2025-01-XX  
**Auditor:** Senior Software Architect & Code Auditor  
**Objetivo:** Eliminar archivos no esenciales para la ejecución actual del bot (Train → Predict → Trade → Report)

---

## 📊 RESUMEN EJECUTIVO

- **Total de archivos identificados para revisión:** 15
- **Seguro de eliminar:** 5 archivos + 1 carpeta
- **Revisión manual:** 9 archivos

---

## ✅ SEGURO DE ELIMINAR

Estos archivos **NO están siendo importados** por ningún punto de entrada activo y pueden eliminarse de forma segura.

### Scripts de Prueba Viejos (Raíz del Proyecto)

- [ ] `test_connection.py`
  - **Razón:** Script de prueba que usa imports antiguos (`src.broker_connection` en lugar de `src.core.broker_connection`)
  - **Estado:** Obsoleto, no se usa en el flujo de producción
  - **Riesgo:** ⚠️ Bajo - Solo script de prueba

- [ ] `test_market_open.py`
  - **Razón:** Script de prueba para verificar `is_market_open`
  - **Estado:** Útil para desarrollo pero no esencial para producción
  - **Riesgo:** ⚠️ Bajo - Solo script de prueba

- [ ] `test_save_logic.py`
  - **Razón:** Script de prueba para verificar lógica de guardado de modelos
  - **Estado:** Útil para desarrollo pero no esencial para producción
  - **Riesgo:** ⚠️ Bajo - Solo script de prueba

- [ ] `debug_crypto.py`
  - **Razón:** Script de depuración que menciona activos eliminados (ADA, SOL, BNB)
  - **Estado:** Obsoleto, referencias a activos que ya no están en el proyecto
  - **Riesgo:** ⚠️ Bajo - Script de depuración obsoleto

### Carpeta Antigua de Configuración

- [ ] `config/assets/` (carpeta completa)
  - **Contenido actual:** Solo contiene `btc_usd.py` y `eth_usd.py`
  - **Razón:** Carpeta antigua de configuración. El sistema ahora usa `src/config/assets/` como prioridad
  - **Estado:** Se mantiene como fallback en el código, pero todos los activos activos están en `src/config/assets/`
  - **Riesgo:** ⚠️ Medio - Se usa como fallback, pero los 17 activos activos están en la nueva ubicación
  - **Nota:** Si decides mantenerla, solo necesitas `btc_usd.py` y `eth_usd.py` como fallback mínimo

### Scripts Duplicados/Obsoletos

- [ ] `run_bot.py`
  - **Propósito:** Script de trading en vivo para un solo activo
  - **Estado:** Parece ser una versión anterior de `run_portfolio.py` (que es más completo y maneja múltiples activos)
  - **Recomendación:** ⚠️ **REVISAR** - Si `run_portfolio.py` cubre todas las funcionalidades, este puede eliminarse
  - **Nota:** `run_portfolio.py` es más robusto y maneja portafolio completo

---

## 🔍 REVISIÓN MANUAL, NO ELINIMAR

Estos archivos **podrían ser útiles en el futuro** o son **utilidades que no se ejecutan automáticamente**. Revisa cada uno antes de eliminar.

### Scripts de Laboratorio (Para Pruebas Aisladas)

- [ ] `train_lab.py`
  - **Propósito:** Entrenador de laboratorio para activos de prueba (ej: 'nflx')
  - **Uso:** Permite pruebas quirúrgicas sin afectar la flota completa
  - **Recomendación:** ⚠️ **MANTENER** si planeas hacer pruebas con nuevos activos antes de agregarlos a la flota
  - **Alternativa:** Si no planeas hacer pruebas aisladas, puede eliminarse

- [ ] `audit_lab.py`
  - **Propósito:** Auditor de laboratorio para activos de prueba
  - **Uso:** Permite auditar activos específicos del laboratorio
  - **Recomendación:** ⚠️ **MANTENER** si usas `train_lab.py`, si no, puede eliminarse

### Utilidades (No Esenciales pero Útiles)

- [ ] `generate_configs.py`
  - **Propósito:** Generador masivo de configuraciones de activos
  - **Uso:** Útil cuando necesitas agregar muchos activos nuevos
  - **Recomendación:** ⚠️ **MANTENER** - Útil para onboarding rápido de nuevos activos
  - **Nota:** No se ejecuta en el flujo normal, solo cuando se necesitan nuevas configuraciones

- [ ] `src/utils/clean_project.py`
  - **Propósito:** Script de limpieza de artefactos (modelos, reportes, DB de Optuna)
  - **Uso:** Útil para limpiar antes de re-entrenar
  - **Recomendación:** ⚠️ **MANTENER** - Útil para mantenimiento del proyecto
  - **Nota:** No se ejecuta automáticamente, solo cuando se necesita limpiar

- [ ] `src/utils/purge_assets.py`
  - **Propósito:** Script de purga de activos que no superaron estándares de calidad
  - **Uso:** Útil para eliminar activos con bajo rendimiento
  - **Recomendación:** ⚠️ **REVISAR** - El script menciona activos eliminados (ADA, AMZN, COIN, etc.)
  - **Nota:** Podría necesitar actualización si planeas usarlo en el futuro

- [ ] `src/analysis/forensic_tool.py`
  - **Propósito:** Herramienta de análisis forense para identificar patrones de pérdidas
  - **Uso:** Útil para análisis profundo de operaciones y mejora de estrategias
  - **Recomendación:** ⚠️ **MANTENER** - Herramienta valiosa para análisis, aunque no se ejecuta automáticamente
  - **Nota:** Se ejecuta manualmente cuando se necesita análisis forense

---

## 📋 ACTIVOS ACTIVOS (17 Total)

Los siguientes activos están en `src/config/assets/` y son parte del sistema activo:

1. `aapl.py` - Apple Inc.
2. `amd.py` - Advanced Micro Devices
3. `btc_usd.py` - Bitcoin
4. `coin.py` - Coinbase
5. `doge_usd.py` - Dogecoin
6. `dot_usd.py` - Polkadot
7. `eth_usd.py` - Ethereum
8. `googl.py` - Alphabet (Google)
9. `link_usd.py` - Chainlink
10. `mara.py` - Marathon Digital Holdings
11. `meta.py` - Meta Platforms
12. `mstr.py` - MicroStrategy
13. `nvda.py` - NVIDIA
14. `pltr.py` - Palantir Technologies
15. `smci.py` - Super Micro Computer
16. `tsla.py` - Tesla
17. `xrp_usd.py` - Ripple

**Nota:** Todos estos activos están presentes y activos. No hay activos eliminados en la carpeta actual.

---

## 🎯 PUNTOS DE ENTRADA ACTIVOS

Los siguientes archivos son los puntos de entrada del sistema y **NO deben eliminarse**:

1. `main.py` - Entrenamiento/backtest de un activo
2. `run_portfolio.py` - Trading en vivo para múltiples activos
3. `train_fleet.py` - Entrenamiento de flota completa
4. `audit_fleet.py` - Auditoría de flota completa

---

## 📝 RECOMENDACIONES FINALES

### Eliminación Inmediata (Seguro)
1. Eliminar scripts de prueba viejos: `test_connection.py`, `test_market_open.py`, `test_save_logic.py`, `debug_crypto.py`
2. Evaluar eliminar carpeta `config/assets/` si todos los activos están en `src/config/assets/` (verificar que el fallback no sea crítico)

### Revisión Manual
1. **Mantener** `train_lab.py` y `audit_lab.py` si planeas hacer pruebas aisladas
2. **Revisar** `run_bot.py` - Si `run_portfolio.py` cubre todas las necesidades, eliminar
3. **Mantener** utilidades (`generate_configs.py`, `clean_project.py`, `forensic_tool.py`) - Son útiles para mantenimiento
4. **Actualizar o eliminar** `purge_assets.py` - Menciona activos que ya no existen

### Archivos a NO Eliminar
- Cualquier archivo en `src/core/` - Core del sistema
- Cualquier archivo en `src/live_bot/` - Sistema de trading en vivo
- Cualquier archivo en `src/strategies/` - Estrategias de trading
- Cualquier archivo en `src/config/assets/` - Configuraciones de activos activos
- Archivos de puntos de entrada: `main.py`, `run_portfolio.py`, `train_fleet.py`, `audit_fleet.py`

---

## ⚠️ ADVERTENCIAS

1. **Backup antes de eliminar:** Asegúrate de tener un backup del proyecto antes de eliminar archivos
2. **Verificar fallback:** Si eliminas `config/assets/`, verifica que el sistema funcione correctamente sin el fallback
3. **Scripts de laboratorio:** Si eliminas `train_lab.py` y `audit_lab.py`, perderás la capacidad de hacer pruebas aisladas
4. **Utilidades:** Las utilidades no se ejecutan automáticamente, pero son útiles para mantenimiento

---

## 📊 ESTADÍSTICAS

- **Archivos Python en `src/`:** 51 archivos
- **Archivos Python en raíz:** 16 archivos
- **Total de archivos analizados:** 67 archivos
- **Archivos esenciales (core):** ~35 archivos
- **Archivos para eliminar (seguro):** 5 archivos + 1 carpeta
- **Archivos para revisar:** 9 archivos

---

**Generado por:** Senior Software Architect & Code Auditor  
**Fecha:** 2025-01-XX  
**Versión del Proyecto:** BZ ALPHA
