# Gestión de Capital y Riesgo (Smart Scale)

## 📊 Resumen Ejecutivo

El sistema BZ Alpha implementa una estrategia de gestión de capital dinámica llamada **"Smart Scale"** que adapta automáticamente el tamaño de las posiciones según el capital disponible en la cuenta. Esta estrategia está diseñada específicamente para:

1. **Prevenir errores de API** en cuentas pequeñas (Paper Trading con <$100)
2. **Optimizar la diversificación** según el capital disponible
3. **Mantener un buffer de seguridad** para proteger el capital
4. **Evitar operaciones con montos inferiores al mínimo permitido** por Alpaca ($1.00)

---

## 🎯 Lógica Smart Scale: Fundamentos Técnicos

### Escalado de Slots (Diversificación Dinámica)

El sistema ajusta automáticamente el número máximo de activos en los que se puede operar simultáneamente (slots) según el equity total de la cuenta:

| Nivel de Capital | Equity | Slots | Descripción |
|------------------|--------|-------|-------------|
| **Micro** | < $500 | 3 | Cuentas pequeñas: máximo 3 activos simultáneos |
| **Pequeño** | $500 - $2,000 | 5 | Cuentas medianas: máximo 5 activos simultáneos |
| **Estándar** | ≥ $2,000 | 10 | Portafolio completo: 10 activos simultáneos |

**Justificación Técnica:**

- **Cuentas Micro (<$500)**: Con capital limitado, operar muchos activos simultáneos resultaría en montos por trade muy pequeños (<$5), lo que provoca errores de API de Alpaca. Limitar a 3 slots asegura que cada posición tenga un tamaño mínimo viable.

- **Cuentas Pequeñas ($500-$2,000)**: Permite una diversificación moderada (5 activos) sin diluir demasiado el capital por posición.

- **Cuentas Estándar (≥$2,000)**: Capital suficiente para el portafolio completo (10 activos) sin comprometer el tamaño mínimo de posición.

---

## 💰 Buffer de Seguridad (5%)

El sistema **solo invierte el 95% del capital total**, reservando un buffer del 5% para:

1. **Protección contra deslizamiento**: Cubre diferencias entre precio estimado y precio de ejecución
2. **Costos de transacción**: Comisiones y fees de Alpaca
3. **Redondeo de órdenes**: Diferencias mínimas por precisión de decimales
4. **Estabilidad operativa**: Evita que el capital quede completamente comprometido

**Fórmula:**
```
Capital_Invertible = Total_Equity × 0.95
```

---

## 📐 Fórmula de Asignación por Trade

El monto asignado a cada operación se calcula mediante la siguiente fórmula:

```
Monto_por_Trade = Capital_Invertible / Slots
```

**Ejemplo Práctico 1: Cuenta Micro ($100)**
```
Equity Total = $100.00
Capital Invertible = $100.00 × 0.95 = $95.00
Slots = 3 (equity < $500)
Monto por Trade = $95.00 / 3 = $31.67 ✅
```

**Ejemplo Práctico 2: Cuenta Pequeña ($1,000)**
```
Equity Total = $1,000.00
Capital Invertible = $1,000.00 × 0.95 = $950.00
Slots = 5 ($500 ≤ equity < $2,000)
Monto por Trade = $950.00 / 5 = $190.00 ✅
```

**Ejemplo Práctico 3: Cuenta Estándar ($10,000)**
```
Equity Total = $10,000.00
Capital Invertible = $10,000.00 × 0.95 = $9,500.00
Slots = 10 (equity ≥ $2,000)
Monto por Trade = $9,500.00 / 10 = $950.00 ✅
```

---

## 🛡️ Suelo de Seguridad (Minimum Floor)

### Problema Técnico: Error de API de Alpaca

Alpaca requiere que **todas las órdenes tengan un monto mínimo de $1.00 USD**. Sin embargo, en la práctica, operar con montos muy pequeños (<$5.00) resulta problemático debido a:

1. **Costos de transacción**: Las comisiones pueden representar un porcentaje significativo del trade
2. **Precisión de redondeo**: Alpaca redondea cantidades a 8 decimales, lo que puede generar discrepancias
3. **Riesgo operativo**: Pequeñas variaciones de precio pueden resultar en errores de ejecución

### Solución: Suelo Mínimo de $5.00

El sistema implementa un **suelo mínimo de $5.00 USD por operación**:

```python
if Monto_por_Trade < $5.00:
    return $0.00  # No operar
```

**Justificación:**

- **Caso Crítico**: Si una cuenta con $50 intenta operar 10 activos simultáneos:
  ```
  Capital Invertible = $50 × 0.95 = $47.50
  Monto por Trade = $47.50 / 10 = $4.75 ❌ (MENOR A $5.00)
  Resultado: $0.00 (NO OPERAR)
  ```

- **Con Smart Scale (3 slots)**: La misma cuenta operaría correctamente:
  ```
  Capital Invertible = $50 × 0.95 = $47.50
  Slots = 3 (equity < $500) ✅
  Monto por Trade = $47.50 / 3 = $15.83 ✅ (MAYOR A $5.00)
  ```

---

## 🔍 Flujo de Cálculo Completo

El algoritmo de Smart Scale sigue estos pasos secuenciales:

### Paso 1: Validación de Equity
```
IF equity <= 0:
    RETURN $0.00
```

### Paso 2: Determinación de Slots
```
IF equity < $500:
    slots = 3
ELIF equity < $2,000:
    slots = 5
ELSE:
    slots = 10
```

### Paso 3: Aplicación de Buffer
```
capital_invertible = equity × 0.95
```

### Paso 4: Cálculo de Monto por Trade
```
monto_por_trade = capital_invertible / slots
```

### Paso 5: Validación de Suelo Mínimo
```
IF monto_por_trade < $5.00:
    RETURN $0.00
ELSE:
    RETURN monto_por_trade
```

---

## 📈 Tabla de Ejemplos Comparativos

La siguiente tabla muestra cómo Smart Scale ajusta el tamaño de posición según diferentes niveles de capital:

| Equity Total | Slots | Capital Invertible (95%) | Monto por Trade | Estado |
|--------------|-------|-------------------------|-----------------|--------|
| $50 | 3 | $47.50 | $15.83 | ✅ Operable |
| $100 | 3 | $95.00 | $31.67 | ✅ Operable |
| $300 | 3 | $285.00 | $95.00 | ✅ Operable |
| $500 | 5 | $475.00 | $95.00 | ✅ Operable |
| $1,000 | 5 | $950.00 | $190.00 | ✅ Operable |
| $2,000 | 10 | $1,900.00 | $190.00 | ✅ Operable |
| $5,000 | 10 | $4,750.00 | $475.00 | ✅ Operable |
| $10,000 | 10 | $9,500.00 | $950.00 | ✅ Operable |

**Nota:** Todos los ejemplos cumplen con el suelo mínimo de $5.00 USD.

---

## ⚠️ Casos Edge y Manejo de Errores

### Caso 1: Equity Muy Bajo (<$15)

Si el equity es extremadamente bajo, incluso con 3 slots el monto por trade puede ser menor a $5.00:

```
Equity = $10.00
Capital Invertible = $10.00 × 0.95 = $9.50
Monto por Trade = $9.50 / 3 = $3.17 ❌
Resultado: $0.00 (NO OPERAR)
```

**Comportamiento del Sistema:**
- El sistema retorna `$0.00` y no ejecuta la operación
- Se registra un log de advertencia explicando el motivo
- El bot continúa funcionando normalmente, simplemente no abre nuevas posiciones hasta que el capital sea suficiente

### Caso 2: Equity Entre Umbrales

El sistema usa límites inclusivos/exclusivos claros:

```
Equity = $500.00 → slots = 3 (NO 5)
Equity = $500.01 → slots = 5 (NO 3)
Equity = $2,000.00 → slots = 5 (NO 10)
Equity = $2,000.01 → slots = 10
```

---

## 🎓 Beneficios de Smart Scale

### 1. Prevención de Errores de API
- Elimina errores del tipo "Order amount must be > 1" de Alpaca
- Reduce fallos de ejecución por montos insuficientes

### 2. Optimización de Diversificación
- Cuentas pequeñas: Menos slots → Posiciones más grandes → Más estables
- Cuentas grandes: Más slots → Mejor diversificación → Menor riesgo

### 3. Gestión de Riesgo Mejorada
- Buffer del 5% protege contra imprevistos
- Suelo mínimo asegura operaciones viables económicamente

### 4. Escalabilidad
- El sistema se adapta automáticamente cuando el capital crece
- No requiere reconfiguración manual al pasar de un nivel a otro

---

## 🔧 Implementación Técnica

La lógica Smart Scale está implementada en:

- **Módulo**: `src/core/risk_manager.py`
- **Función**: `calcular_tamano_posicion(total_equity: float) -> float`
- **Integración**: `src/live_bot/trader.py` → `calcular_tamaño_posicion()`

### Uso en el Código

```python
from src.core.risk_manager import calcular_tamano_posicion

# Obtener equity de la cuenta
total_equity = info_cuenta['equity']

# Calcular monto por trade usando Smart Scale
monto_usd = calcular_tamano_posicion(total_equity)

# Si monto_usd > 0, convertir a cantidad de activo
if monto_usd > 0:
    cantidad_activo = monto_usd / precio_actual
    # Ejecutar orden...
```

---

## 📚 Referencias y Contexto

- **API de Alpaca**: Requisito mínimo de $1.00 por orden
- **Mejores Prácticas**: Gestión de capital en trading algorítmico
- **Riesgo Operativo**: Prevención de errores en cuentas pequeñas

---

**Última actualización**: 2025-01-21  
**Versión del Sistema**: v1.0 Production Ready  
**Autor**: BZ Alpha Development Team

