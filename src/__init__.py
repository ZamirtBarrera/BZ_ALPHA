"""
BZ Alpha - Paquete Principal v2.0
Sistema de trading algorítmico modular y profesional con arquitectura multi-activo.

Estructura del Paquete:
- core/: Módulos compartidos (broker, data, logger, notifications)
- strategies/: Estrategias de trading específicas por activo
"""

__version__ = "2.0.0"
__author__ = "BZ Alpha Team"
__description__ = "Sistema de trading algorítmico multi-activo con Walk-Forward Analysis"

# La nueva arquitectura multi-activo no requiere imports automáticos
# Los módulos se cargan dinámicamente según el activo y estrategia seleccionados

__all__ = ['core', 'strategies']