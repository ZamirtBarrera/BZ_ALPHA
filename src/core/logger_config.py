"""
BZ Alpha - Configuración de Logging
Módulo para configurar el sistema de logging persistente del proyecto.

Este módulo reemplaza todos los print() por un sistema de logging profesional
que escribe simultáneamente a consola y a archivos de log persistentes.
"""

import logging
import os
from logging.handlers import RotatingFileHandler


def setup_logging(log_level: int = logging.INFO) -> logging.Logger:
    """
    Configura y retorna el logger principal de BZ Alpha.
    
    El logger escribe simultáneamente a:
    1. Consola (StreamHandler) - Para seguimiento en tiempo real
    2. Archivo de log (FileHandler) - Para persistencia y auditoría
    
    Args:
        log_level: Nivel de logging (por defecto INFO para salida ejecutiva minimalista)
    
    Returns:
        Logger configurado y listo para usar
    """
    # Crear directorio de logs si no existe
    logs_dir = 'logs'
    if not os.path.exists(logs_dir):
        os.makedirs(logs_dir)
        print(f"[SETUP] Directorio '{logs_dir}/' creado")
    
    # ========================================================================
    # SILENCIAR LIBRERÍAS EXTERNAS (Salida Ejecutiva Minimalista)
    # ========================================================================
    # Configurar librerías externas a nivel WARNING/ERROR para reducir ruido
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('urllib3.connectionpool').setLevel(logging.WARNING)
    logging.getLogger('yfinance').setLevel(logging.WARNING)
    logging.getLogger('peewee').setLevel(logging.WARNING)
    logging.getLogger('matplotlib').setLevel(logging.WARNING)
    logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
    logging.getLogger('faker').setLevel(logging.WARNING)
    logging.getLogger('PIL').setLevel(logging.WARNING)
    
    # Nombre del logger principal
    logger_name = 'BZ_ALPHA'
    
    # Obtener o crear el logger
    logger = logging.getLogger(logger_name)
    
    # Evitar duplicar handlers si ya está configurado
    if logger.handlers:
        return logger
    
    logger.setLevel(log_level)
    
    # ========================================================================
    # FORMATO DE LOG PROFESIONAL
    # ========================================================================
    # Formato: [2025-10-10 14:30:00] [INFO] Mensaje del log
    formato = logging.Formatter(
        fmt='[%(asctime)s] [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # ========================================================================
    # HANDLER 1: CONSOLA (StreamHandler)
    # ========================================================================
    # Para seguir viendo los mensajes en la terminal en tiempo real
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formato)
    logger.addHandler(console_handler)
    
    # ========================================================================
    # HANDLER 2: ARCHIVO (RotatingFileHandler)
    # ========================================================================
    # Para persistencia de logs con rotación automática
    log_filename = os.path.join(logs_dir, 'bz_alpha.log')
    
    # RotatingFileHandler: Rota el archivo cuando alcanza 10MB
    # Mantiene hasta 5 archivos de backup (50MB total máximo)
    file_handler = RotatingFileHandler(
        filename=log_filename,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formato)
    logger.addHandler(file_handler)
    
    # ========================================================================
    # HANDLER 3: ARCHIVO DE ERRORES (opcional)
    # ========================================================================
    # Archivo separado solo para errores críticos
    error_filename = os.path.join(logs_dir, 'bz_alpha_errors.log')
    error_handler = RotatingFileHandler(
        filename=error_filename,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=3,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)  # Solo errores y críticos
    error_handler.setFormatter(formato)
    logger.addHandler(error_handler)
    
    # Evitar que los logs se propaguen al logger raíz
    logger.propagate = False
    
    # Mensaje de inicialización
    logger.info("=" * 70)
    logger.info("SISTEMA DE LOGGING BZ ALPHA INICIALIZADO")
    logger.info("=" * 70)
    logger.info(f"Log principal: {log_filename}")
    logger.info(f"Log de errores: {error_filename}")
    logger.info(f"Nivel de logging: {logging.getLevelName(log_level)}")
    logger.info("=" * 70)
    
    return logger


def get_logger() -> logging.Logger:
    """
    Obtiene el logger ya configurado de BZ Alpha.
    
    Usar esta función en otros módulos para obtener el logger:
    
    Ejemplo:
        from src.logger_config import get_logger
        logger = get_logger()
        logger.info("Mensaje informativo")
    
    Returns:
        Logger de BZ Alpha
    """
    return logging.getLogger('BZ_ALPHA')


# Función de conveniencia para configuración rápida
def inicializar_logging(nivel: str = 'INFO') -> logging.Logger:
    """
    Inicializa el sistema de logging con un nivel específico.
    
    Args:
        nivel: Nivel de logging como string ('DEBUG', 'INFO', 'WARNING', 'ERROR')
    
    Returns:
        Logger configurado
    """
    niveles = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }
    
    nivel_logging = niveles.get(nivel.upper(), logging.INFO)
    return setup_logging(nivel_logging)

