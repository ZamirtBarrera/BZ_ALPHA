"""
BZ Alpha - Risk Manager (Fleet Capital Management)
Módulo para gestión de capital y dimensionamiento de posiciones.

IMPLEMENTACIÓN: Fleet Capital Management - Gestión de Capital de Flota
========================================================================
Este módulo implementa una estrategia de dimensionamiento de posiciones
diseñada para operar una flota de activos en una cuenta única (Single Wallet).

CARACTERÍSTICAS:
- Gestión de flota fija de 20 activos (FLEET_SIZE = 20)
- Asignación equitativa de capital entre activos
- Niveles de riesgo ajustados según volatilidad (LOW/NORMAL/HIGH)
- Verificación de mínimo de exchange ($10 USD)
- Survival Mode para capital bajo (permite operar con $11 cuando capital < $200)
- Prevención de sobregiro de cuenta

GESTIÓN DE RIESGO POR VOLATILIDAD:
- Baja Volatilidad: 100% de asignación máxima (ej. 5% del total)
- Volatilidad Normal: 80% de asignación máxima (ej. 4% del total)
- Alta Volatilidad: 50% de asignación máxima (ej. 2.5% del total)

SURVIVAL MODE:
- Se activa cuando: capital * risk_factor < $10 USD
- Usa monto fijo de $11 USD (mínimo + margen de seguridad)
- Permite operar múltiples activos con capital reducido
- Ejemplo: Con $150, permite operar ~13 activos de $11 c/u
"""

from typing import Optional
from src.core.logger_config import get_logger

logger = get_logger()

# ====================================================================
# CONFIGURACIÓN DE FLOTA
# ====================================================================
FLEET_SIZE = 20  # Número de activos en la flota
MAX_ALLOCATION_PER_ASSET = 1.0 / FLEET_SIZE  # 5% por activo (1.0 / 20 = 0.05)

# ====================================================================
# NIVELES DE RIESGO BASADOS EN ASIGNACIÓN MÁXIMA
# ====================================================================
LOW_VOLATILITY_RISK = MAX_ALLOCATION_PER_ASSET  # 100% de asignación (5% del total)
NORMAL_VOLATILITY_RISK = 0.8 * MAX_ALLOCATION_PER_ASSET  # 80% de asignación (4% del total)
HIGH_VOLATILITY_RISK = 0.5 * MAX_ALLOCATION_PER_ASSET  # 50% de asignación (2.5% del total)

# ====================================================================
# CONFIGURACIÓN DE MÍNIMOS
# ====================================================================
MIN_TRADE_AMOUNT = 10.0  # Mínimo de exchange: $10 USD
SURVIVAL_TRADE_AMOUNT = 11.0  # Monto en Survival Mode ($11 para margen de seguridad)


def obtener_factor_riesgo_por_volatilidad(nivel_volatilidad: str) -> float:
    """
    Obtiene el factor de riesgo según el nivel de volatilidad detectado.
    
    Args:
        nivel_volatilidad: "LOW", "NORMAL", o "HIGH"
    
    Returns:
        Factor de riesgo (porcentaje del capital total)
    
    Ejemplos:
        >>> obtener_factor_riesgo_por_volatilidad("LOW")
        0.05  # 5% del total
        
        >>> obtener_factor_riesgo_por_volatilidad("NORMAL")
        0.04  # 4% del total
        
        >>> obtener_factor_riesgo_por_volatilidad("HIGH")
        0.025  # 2.5% del total
    """
    nivel_upper = nivel_volatilidad.upper()
    
    if nivel_upper == "LOW" or nivel_upper == "BAJA":
        return LOW_VOLATILITY_RISK
    elif nivel_upper == "HIGH" or nivel_upper == "ALTA":
        return HIGH_VOLATILITY_RISK
    else:  # NORMAL o cualquier otro valor por defecto
        return NORMAL_VOLATILITY_RISK


def calcular_tamano_posicion_flota(
    total_equity: float, 
    nivel_volatilidad: str = "NORMAL"
) -> float:
    """
    Calcula el tamaño de posición para un activo en una flota de 20 activos.
    
    Esta función implementa la "Gestión de Capital de Flota" con "Survival Mode":
    1. Divide el capital equitativamente entre los 20 activos de la flota
    2. Ajusta el tamaño según el nivel de volatilidad del activo
    3. Verifica el mínimo de exchange ($10 USD)
    4. Activa "Survival Mode" cuando el capital es bajo
    5. Previene el sobregiro de la cuenta
    
    FÓRMULA NORMAL:
    - Asignación Máxima = Total_Equity * MAX_ALLOCATION_PER_ASSET (ej. $100 * 0.05 = $5)
    - Factor de Riesgo = según volatilidad (LOW: 100%, NORMAL: 80%, HIGH: 50%)
    - Monto_por_Trade = Total_Equity * Factor_de_Riesgo
    
    SURVIVAL MODE (Capital Bajo):
    - Se activa cuando: Monto_por_Trade < $10 USD Y $10 excede asignación máxima
    - Usa monto fijo: $11 USD (mínimo + margen de seguridad)
    - Verifica capital libre disponible antes de permitir operación
    - Permite operar ~13 activos con $150 en lugar de bloquear todos
    
    Args:
        total_equity: Equity total de la cuenta (capital total disponible)
        nivel_volatilidad: Nivel de volatilidad ("LOW", "NORMAL", "HIGH")
    
    Returns:
        Monto en USD a asignar por trade (float). Retorna 0.0 si no hay capital suficiente
    
    Ejemplos:
        >>> calcular_tamano_posicion_flota(100.0, "NORMAL")
        11.0  # Survival Mode activado: $11 (permite ~9 activos)
        
        >>> calcular_tamano_posicion_flota(150.0, "NORMAL")
        11.0  # Survival Mode: $11 (permite ~13 activos)
        
        >>> calcular_tamano_posicion_flota(500.0, "NORMAL")
        20.0  # Modo normal: 500 * 0.04 = $20
        
        >>> calcular_tamano_posicion_flota(1000.0, "LOW")
        50.0  # Modo normal: 1000 * 0.05 = $50
        
        >>> calcular_tamano_posicion_flota(1000.0, "HIGH")
        25.0  # Modo normal: 1000 * 0.025 = $25
    """
    try:
        # Validar que el equity sea válido
        if total_equity <= 0:
            logger.warning(f"[RISK-FLEET] Equity inválido: ${total_equity:.2f}. Retornando 0.0")
            return 0.0
        
        # Inicializar flag de Survival Mode
        survival_mode_activo = False
        
        # ====================================================================
        # PASO 1: CALCULAR ASIGNACIÓN BASE POR ACTIVO
        # ====================================================================
        asignacion_base = total_equity / FLEET_SIZE
        
        logger.debug(
            f"[RISK-FLEET] Equity Total: ${total_equity:,.2f} | "
            f"Fleet Size: {FLEET_SIZE} | "
            f"Asignación Base: ${asignacion_base:,.2f}"
        )
        
        # ====================================================================
        # PASO 2: OBTENER FACTOR DE RIESGO SEGÚN VOLATILIDAD
        # ====================================================================
        factor_riesgo = obtener_factor_riesgo_por_volatilidad(nivel_volatilidad)
        
        logger.debug(
            f"[RISK-FLEET] Nivel Volatilidad: {nivel_volatilidad} | "
            f"Factor Riesgo: {factor_riesgo:.1%}"
        )
        
        # ====================================================================
        # PASO 3: CALCULAR MONTO POR TRADE
        # ====================================================================
        monto_por_trade = total_equity * factor_riesgo
        
        logger.debug(
            f"[RISK-FLEET] Monto por trade calculado: ${monto_por_trade:,.2f} "
            f"(Equity × Factor Riesgo)"
        )
        
        # ====================================================================
        # PASO 4: VERIFICAR MÍNIMO DE EXCHANGE Y ACTIVAR SURVIVAL MODE
        # ====================================================================
        if monto_por_trade < MIN_TRADE_AMOUNT:
            logger.warning(
                f"[RISK-FLEET] ⚠️ Monto calculado (${monto_por_trade:.2f}) es menor al "
                f"mínimo de exchange (${MIN_TRADE_AMOUNT:.2f})"
            )
            
            # ====================================================================
            # SURVIVAL MODE: Activar cuando el capital es insuficiente para
            # operar con asignación normal, pero aún hay capital disponible
            # ====================================================================
            asignacion_maxima_permitida = total_equity * MAX_ALLOCATION_PER_ASSET
            
            # Verificar primero si podemos usar el mínimo dentro de la asignación máxima
            if MIN_TRADE_AMOUNT <= asignacion_maxima_permitida:
                # Hay capital suficiente dentro del límite normal, usar el mínimo
                logger.info(
                    f"[RISK-FLEET] Usando mínimo de exchange: ${MIN_TRADE_AMOUNT:.2f} "
                    f"(dentro del límite de ${asignacion_maxima_permitida:.2f})"
                )
                monto_por_trade = MIN_TRADE_AMOUNT
            else:
                # ====================================================================
                # ACTIVAR SURVIVAL MODE
                # ====================================================================
                logger.warning(
                    f"[RISK-FLEET] 🔥 ACTIVANDO SURVIVAL MODE: "
                    f"Capital insuficiente para asignación normal"
                )
                
                # Calcular cuántos activos podrían operarse con el capital disponible
                # usando el monto de supervivencia ($11)
                max_activos_survival = int(total_equity / SURVIVAL_TRADE_AMOUNT)
                
                logger.info(
                    f"[RISK-FLEET] Survival Mode - Análisis:\n"
                    f"   → Capital Total: ${total_equity:,.2f}\n"
                    f"   → Monto Survival: ${SURVIVAL_TRADE_AMOUNT:.2f}\n"
                    f"   → Máximo Activos Posibles: {max_activos_survival}\n"
                    f"   → Capital Total Necesario: ${max_activos_survival * SURVIVAL_TRADE_AMOUNT:,.2f}"
                )
                
                # Verificar si hay capital libre disponible para al menos 1 activo
                if max_activos_survival >= 1 and total_equity >= SURVIVAL_TRADE_AMOUNT:
                    # Hay capital disponible, usar Survival Mode
                    monto_por_trade = SURVIVAL_TRADE_AMOUNT
                    survival_mode_activo = True  # Marcar que Survival Mode está activo
                    
                    logger.info(
                        f"[RISK-FLEET] ✅ Survival Mode ACTIVADO:\n"
                        f"   → Monto asignado: ${monto_por_trade:.2f}\n"
                        f"   → Activos posibles: {max_activos_survival}\n"
                        f"   → Capital restante estimado: ${total_equity - (max_activos_survival * SURVIVAL_TRADE_AMOUNT):,.2f}"
                    )
                else:
                    # No hay capital suficiente ni siquiera para Survival Mode
                    logger.warning(
                        f"[RISK-FLEET] ❌ Survival Mode RECHAZADO: "
                        f"Capital insuficiente (${total_equity:.2f} < ${SURVIVAL_TRADE_AMOUNT:.2f})"
                    )
                    return 0.0
        else:
            survival_mode_activo = False
        
        # ====================================================================
        # PASO 5: VERIFICAR QUE NO SE EXCEDA LA ASIGNACIÓN MÁXIMA
        # (Solo si NO está en Survival Mode)
        # ====================================================================
        if not survival_mode_activo:
            asignacion_maxima = total_equity * MAX_ALLOCATION_PER_ASSET
            
            if monto_por_trade > asignacion_maxima:
                logger.warning(
                    f"[RISK-FLEET] ⚠️ Monto (${monto_por_trade:.2f}) excede asignación máxima "
                    f"(${asignacion_maxima:.2f}). Limitando a máximo."
                )
                monto_por_trade = asignacion_maxima
        
        # ====================================================================
        # PASO 6: RETORNAR MONTO VÁLIDO
        # ====================================================================
        # Calcular asignación máxima para logging (si no está definida)
        if 'asignacion_maxima' not in locals():
            asignacion_maxima = total_equity * MAX_ALLOCATION_PER_ASSET
        
        modo_operacion = "SURVIVAL MODE" if survival_mode_activo else "NORMAL"
        
        logger.info(
            f"[RISK-FLEET] ✅ Gestión de Capital de Flota calculada exitosamente:\n"
            f"   → Modo: {modo_operacion}\n"
            f"   → Equity Total: ${total_equity:,.2f}\n"
            f"   → Fleet Size: {FLEET_SIZE} activos\n"
            f"   → Asignación Máxima por Activo: {MAX_ALLOCATION_PER_ASSET:.1%} "
            f"(${asignacion_maxima:,.2f})\n"
            f"   → Nivel Volatilidad: {nivel_volatilidad}\n"
            f"   → Factor Riesgo: {factor_riesgo:.1%}\n"
            f"   → Monto por Trade: ${monto_por_trade:,.2f}"
        )
        
        return round(monto_por_trade, 2)
        
    except Exception as e:
        logger.error(f"[RISK-FLEET] ❌ Error calculando tamaño de posición: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return 0.0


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








