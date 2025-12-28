"""
BZ Alpha - Risk Manager (Smart Scale)
Módulo para gestión de capital y dimensionamiento de posiciones.

IMPLEMENTACIÓN: Smart Scale - Gestión de Capital Dinámica
==========================================================
Este módulo implementa una estrategia de dimensionamiento de posiciones
que adapta el tamaño de las operaciones según el capital disponible,
evitando errores con montos inferiores al mínimo permitido por Alpaca ($1.00)
y mejorando la gestión de riesgo en cuentas pequeñas.

CARACTERÍSTICAS:
- Escalado dinámico de slots (diversificación) según equity
- Buffer de seguridad del 5% (solo invierte 95% del capital)
- Suelo mínimo de $5.00 USD por operación
- Prevención de errores de API de Alpaca para montos pequeños
"""

from typing import Optional
from src.core.logger_config import get_logger

logger = get_logger()


def calcular_tamano_posicion(total_equity: float) -> float:
    """
    Calcula el tamaño de posición (monto por trade) usando la estrategia "Smart Scale".
    
    Esta función implementa un sistema de dimensionamiento dinámico que:
    1. Ajusta la diversificación (número de slots) según el capital disponible
    2. Aplica un buffer de seguridad del 5% (solo invierte 95% del capital)
    3. Garantiza un suelo mínimo de $5.00 USD por operación para evitar errores de API
    
    REGLAS DE ESCALADO DE SLOTS (Diversificación Dinámica):
    - Equity < $500: Máximo 3 activos simultáneos (Slots = 3)
    - Equity entre $500 y $2,000: Máximo 5 activos simultáneos (Slots = 5)
    - Equity > $2,000: Portafolio completo (Slots = 10)
    
    FÓRMULA:
    - Capital_Invertible = Total_Equity * 0.95 (Buffer del 5%)
    - Monto_por_Trade = Capital_Invertible / Slots
    
    SUELO DE SEGURIDAD:
    - Si Monto_por_Trade < $5.00 USD, retorna $0.00 (no operar)
    - Esto previene errores de API de Alpaca ("Order amount must be > 1")
    
    Args:
        total_equity: Equity total de la cuenta (capital total disponible)
    
    Returns:
        Monto en USD a asignar por trade (float). Retorna 0.0 si el monto es menor a $5.00
    
    Ejemplos:
        >>> calcular_tamano_posicion(100.0)
        0.0  # Monto muy pequeño, no operar
        
        >>> calcular_tamano_posicion(500.0)
        158.33  # (500 * 0.95) / 3 = 158.33
        
        >>> calcular_tamano_posicion(2000.0)
        380.0  # (2000 * 0.95) / 5 = 380.0
        
        >>> calcular_tamano_posicion(10000.0)
        950.0  # (10000 * 0.95) / 10 = 950.0
    """
    try:
        # Validar que el equity sea válido
        if total_equity <= 0:
            logger.warning(f"[RISK] Equity inválido: ${total_equity:.2f}. Retornando 0.0")
            return 0.0
        
        # ====================================================================
        # PASO 1: DETERMINAR NÚMERO DE SLOTS (Diversificación Dinámica)
        # ====================================================================
        if total_equity < 500.0:
            slots = 3  # Micro: Máximo 3 activos simultáneos
            nivel = "Micro"
        elif total_equity < 2000.0:
            slots = 5  # Pequeño: Máximo 5 activos simultáneos
            nivel = "Pequeño"
        else:
            slots = 10  # Estándar: Portafolio completo (10 activos)
            nivel = "Estándar"
        
        logger.debug(f"[RISK] Nivel de capital: {nivel} | Equity: ${total_equity:,.2f} | Slots: {slots}")
        
        # ====================================================================
        # PASO 2: APLICAR BUFFER DE SEGURIDAD (5%)
        # ====================================================================
        # Solo invertir el 95% del capital total (reservar 5% para seguridad)
        buffer_pct = 0.95
        capital_invertible = total_equity * buffer_pct
        
        logger.debug(f"[RISK] Capital total: ${total_equity:,.2f} | Capital invertible (95%): ${capital_invertible:,.2f}")
        
        # ====================================================================
        # PASO 3: CALCULAR MONTO POR TRADE
        # ====================================================================
        monto_por_trade = capital_invertible / slots
        
        logger.debug(f"[RISK] Monto por trade calculado: ${monto_por_trade:,.2f} (Capital Invertible / Slots)")
        
        # ====================================================================
        # PASO 4: APLICAR SUELO DE SEGURIDAD (Minimum Floor)
        # ====================================================================
        # Suelo mínimo: $5.00 USD
        # Si el monto es menor, retornar 0.0 para evitar errores de API
        suelo_minimo = 5.0
        
        if monto_por_trade < suelo_minimo:
            logger.warning(
                f"[RISK] ⚠️ Monto por trade (${monto_por_trade:.2f}) es menor al suelo mínimo (${suelo_minimo:.2f})"
            )
            logger.warning(
                f"[RISK] Retornando $0.00 para evitar errores de API de Alpaca (Order amount must be > 1)"
            )
            return 0.0
        
        # ====================================================================
        # PASO 5: RETORNAR MONTO VÁLIDO
        # ====================================================================
        logger.info(
            f"[RISK] ✅ Smart Scale calculado exitosamente:\n"
            f"   → Nivel: {nivel}\n"
            f"   → Equity Total: ${total_equity:,.2f}\n"
            f"   → Slots (Diversificación): {slots}\n"
            f"   → Capital Invertible (95%): ${capital_invertible:,.2f}\n"
            f"   → Monto por Trade: ${monto_por_trade:,.2f}"
        )
        
        return round(monto_por_trade, 2)
        
    except Exception as e:
        logger.error(f"[RISK] ❌ Error calculando tamaño de posición: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return 0.0






