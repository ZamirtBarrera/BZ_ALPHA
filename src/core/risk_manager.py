"""
BZ Alpha - Risk Manager con Survival Mode
Módulo responsable de gestionar el tamaño de posiciones usando Smart Scale.

Implementa lógica de "Survival Mode" que adapta automáticamente el tamaño de las
posiciones según el capital disponible, previniendo errores de API y optimizando
la diversificación.

Ahora incluye lógica de "Quality-Weighted Portfolio" basada en Tiers.
"""

from src.core.logger_config import get_logger
from src.config.settings import (
    TIER_1_ASSETS, 
    TIER_2_ASSETS, 
    TIER_3_ASSETS, 
    TIER_ALLOCATION
)

logger = get_logger()


class RiskManager:
    """
    Gestor de riesgo con lógica Smart Scale (Survival Mode).
    
    Implementa:
    - Escalado dinámico de slots según equity (3/5/10 activos simultáneos)
    - Buffer de seguridad del 5% (solo invierte 95% del capital)
    - Suelo mínimo de $5.00 USD por operación
    """
    
    # Umbrales para determinación de slots
    UMBRAL_MICRO = 500.0      # < $500 → 3 slots
    UMBRAL_PEQUENO = 2000.0   # $500 - $2,000 → 5 slots
    # ≥ $2,000 → 10 slots
    
    # Configuración de slots por nivel
    SLOTS_MICRO = 3
    SLOTS_PEQUENO = 5
    SLOTS_ESTANDAR = 10
    
    # Buffer de seguridad (5%)
    BUFFER_PCT = 0.95
    
    # Suelo mínimo por operación
    SUELO_MINIMO = 5.00
    
    def __init__(self):
        """Inicializa el Risk Manager."""
        logger.debug("[RISK MANAGER] Inicializado con lógica Smart Scale (Survival Mode)")
    
    def _determinar_slots(self, equity: float) -> int:
        """
        Determina el número de slots (activos simultáneos) según el equity.
        
        Args:
            equity: Equity total de la cuenta
        
        Returns:
            Número de slots (3, 5 o 10)
        """
        if equity < self.UMBRAL_MICRO:
            return self.SLOTS_MICRO
        elif equity < self.UMBRAL_PEQUENO:
            return self.SLOTS_PEQUENO
        else:
            return self.SLOTS_ESTANDAR
    
    def calculate_position_size(self, total_equity: float) -> float:
        """
        Calcula el monto en USD a invertir por trade usando Smart Scale.
        
        Esta función implementa la lógica completa de Smart Scale:
        1. Valida el equity
        2. Determina el número de slots según el equity
        3. Aplica buffer de seguridad (95%)
        4. Calcula monto por trade
        5. Valida suelo mínimo ($5.00)
        
        Args:
            total_equity: Equity total de la cuenta
        
        Returns:
            Monto en USD a invertir por trade, o 0.0 si no es viable operar
        """
        try:
            # Paso 1: Validación de Equity
            if total_equity <= 0:
                logger.warning(f"[RISK MANAGER] ⚠️ Equity inválido: ${total_equity:,.2f}")
                return 0.0
            
            # Paso 2: Determinación de Slots
            slots = self._determinar_slots(total_equity)
            logger.debug(f"[RISK MANAGER] Equity: ${total_equity:,.2f} → Slots: {slots}")
            
            # Paso 3: Aplicación de Buffer
            capital_invertible = total_equity * self.BUFFER_PCT
            logger.debug(f"[RISK MANAGER] Capital invertible (95%): ${capital_invertible:,.2f}")
            
            # Paso 4: Cálculo de Monto por Trade
            monto_por_trade = capital_invertible / slots
            logger.debug(f"[RISK MANAGER] Monto por trade calculado: ${monto_por_trade:,.2f}")
            
            # Paso 5: Validación de Suelo Mínimo
            if monto_por_trade < self.SUELO_MINIMO:
                logger.warning(
                    f"[RISK MANAGER] ⚠️ Monto por trade (${monto_por_trade:,.2f}) "
                    f"menor al suelo mínimo (${self.SUELO_MINIMO:,.2f}). No operar."
                )
                return 0.0
            
            logger.info(
                f"[RISK MANAGER] ✅ Monto por trade calculado: ${monto_por_trade:,.2f} "
                f"(Equity: ${total_equity:,.2f}, Slots: {slots})"
            )
            
            return monto_por_trade
            
        except Exception as e:
            logger.error(f"[RISK MANAGER] ❌ Error calculando tamaño de posición: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            return 0.0
    
    def _determinar_tier(self, ticker: str) -> str:
        """
        Determina a qué Tier pertenece un ticker.
        
        Args:
            ticker: Ticker del activo (ej: 'SOL-USD', 'TSLA')
        
        Returns:
            String con el tier ('TIER_1', 'TIER_2', 'TIER_3') o None si no está en ningún tier
        """
        if ticker in TIER_1_ASSETS:
            return 'TIER_1'
        elif ticker in TIER_2_ASSETS:
            return 'TIER_2'
        elif ticker in TIER_3_ASSETS:
            return 'TIER_3'
        else:
            return None
    
    def calcular_tamano_posicion(self, ticker: str, total_equity: float) -> float:
        """
        Calcula el monto en USD a invertir para un ticker específico usando la lógica
        de Quality-Weighted Portfolio basada en Tiers.
        
        Fórmula:
        1. Determina el Tier del ticker
        2. Calcula el capital asignado al Tier: Capital_Tier = total_equity * TIER_ALLOCATION[tier]
        3. Aplica buffer de seguridad (95%)
        4. Divide entre la cantidad de activos en ese Tier
        5. Valida suelo mínimo ($5.00)
        
        Args:
            ticker: Ticker del activo (ej: 'SOL-USD', 'TSLA')
            total_equity: Equity total de la cuenta
        
        Returns:
            Monto en USD a invertir para este ticker, o 0.0 si no es viable operar
        """
        try:
            # Paso 1: Validación de Equity
            if total_equity <= 0:
                logger.warning(f"[RISK MANAGER] ⚠️ Equity inválido: ${total_equity:,.2f}")
                return 0.0
            
            # Paso 2: Determinar Tier del ticker
            tier = self._determinar_tier(ticker)
            if tier is None:
                logger.warning(
                    f"[RISK MANAGER] ⚠️ Ticker '{ticker}' no está en ningún Tier. "
                    f"No se asignará capital."
                )
                return 0.0
            
            logger.debug(f"[RISK MANAGER] Ticker '{ticker}' pertenece a {tier}")
            
            # Paso 3: Obtener asignación del Tier
            allocation_pct = TIER_ALLOCATION.get(tier, 0.0)
            if allocation_pct <= 0:
                logger.warning(
                    f"[RISK MANAGER] ⚠️ Tier '{tier}' no tiene asignación configurada. "
                    f"No se asignará capital."
                )
                return 0.0
            
            # Paso 4: Calcular capital asignado al Tier
            capital_tier = total_equity * allocation_pct
            logger.debug(
                f"[RISK MANAGER] Capital asignado a {tier}: ${capital_tier:,.2f} "
                f"({allocation_pct*100:.1f}% de ${total_equity:,.2f})"
            )
            
            # Paso 5: Aplicar buffer de seguridad (95%)
            capital_invertible_tier = capital_tier * self.BUFFER_PCT
            logger.debug(
                f"[RISK MANAGER] Capital invertible en {tier} (95%): "
                f"${capital_invertible_tier:,.2f}"
            )
            
            # Paso 6: Contar activos en el Tier
            if tier == 'TIER_1':
                activos_en_tier = len(TIER_1_ASSETS)
            elif tier == 'TIER_2':
                activos_en_tier = len(TIER_2_ASSETS)
            elif tier == 'TIER_3':
                activos_en_tier = len(TIER_3_ASSETS)
            else:
                activos_en_tier = 1  # Fallback
            
            # Paso 7: Calcular monto por activo en el Tier
            monto_por_activo = capital_invertible_tier / activos_en_tier
            logger.debug(
                f"[RISK MANAGER] Monto por activo en {tier} ({activos_en_tier} activos): "
                f"${monto_por_activo:,.2f}"
            )
            
            # Paso 8: Validación de Suelo Mínimo
            if monto_por_activo < self.SUELO_MINIMO:
                logger.warning(
                    f"[RISK MANAGER] ⚠️ Monto por activo (${monto_por_activo:,.2f}) "
                    f"menor al suelo mínimo (${self.SUELO_MINIMO:,.2f}). No operar."
                )
                return 0.0
            
            logger.info(
                f"[RISK MANAGER] ✅ Monto calculado para '{ticker}' ({tier}): "
                f"${monto_por_activo:,.2f} "
                f"(Equity: ${total_equity:,.2f}, Tier Allocation: {allocation_pct*100:.1f}%)"
            )
            
            return monto_por_activo
            
        except Exception as e:
            logger.error(
                f"[RISK MANAGER] ❌ Error calculando tamaño de posición para '{ticker}': {str(e)}"
            )
            import traceback
            logger.error(traceback.format_exc())
            return 0.0
