"""
BZ Alpha - Paquete Principal
Sistema de trading algorítmico modular y profesional.
"""

__version__ = "1.0.0"
__author__ = "BZ Alpha Team"
__description__ = "Sistema de trading algorítmico con Walk-Forward Analysis"

# Importaciones principales para facilitar el uso del paquete
from .config import TICKER, FECHA_INICIO, FECHA_FIN, FEATURES, TARGET
from .data_manager import descargar_datos
from .feature_engineering import crear_caracteristicas
from .model_trainer import entrenar_modelo_ventana, predecir_ventana
from .backtester import ejecutar_walk_forward_analysis, ejecutar_backtesting