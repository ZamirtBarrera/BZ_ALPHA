"""
BZ Alpha - Script de Purga de BNB
Elimina BNB del portafolio porque Alpaca Paper Trading no provee datos para este activo.

Uso:
    python src/utils/purge_bnb.py
"""

import os
from pathlib import Path


def delete_file_safe(file_path: str) -> bool:
    """
    Elimina un archivo de forma segura.
    
    Args:
        file_path: Ruta del archivo a eliminar
    
    Returns:
        True si se eliminó exitosamente, False en caso contrario
    """
    try:
        if os.path.isfile(file_path):
            os.remove(file_path)
            print(f"  ✅ Eliminado: {file_path}")
            return True
        else:
            print(f"  ℹ️  No existe: {file_path}")
            return False
    except Exception as e:
        print(f"  ⚠️  Error eliminando {file_path}: {str(e)}")
        return False


def main():
    """
    Función principal que ejecuta la purga de BNB.
    """
    print("=" * 80)
    print("🗑️  BZ ALPHA - PURGA DE BNB")
    print("=" * 80)
    print("\nEliminando BNB del portafolio (Alpaca Paper Trading no provee datos)")
    print("=" * 80)
    
    # Obtener ruta base del proyecto
    script_path = Path(__file__).resolve()
    base_path = script_path.parent.parent.parent
    
    print(f"\n📁 Directorio base del proyecto: {base_path}")
    
    # Archivos a eliminar
    files_to_delete = [
        # Configuración
        os.path.join(base_path, "src", "config", "assets", "bnb_usd.py"),
        # Modelo
        os.path.join(base_path, "models", "bz_alpha_model_bnb_usd.joblib"),
        # Reporte
        os.path.join(base_path, "reports", "trade_log_BNB-USD.csv"),
        # Datos CSV (opcional, pero lo incluimos)
        os.path.join(base_path, "data", "BNB-USD_data.csv"),
    ]
    
    print("\n📋 Archivos a eliminar:")
    for file_path in files_to_delete:
        print(f"  • {file_path}")
    
    print("\n🗑️  Iniciando eliminación...\n")
    
    # Contador
    deleted_count = 0
    deleted_files = []
    
    # Eliminar archivos
    for file_path in files_to_delete:
        if delete_file_safe(file_path):
            deleted_count += 1
            deleted_files.append(file_path)
    
    # Resumen final
    print("\n" + "=" * 80)
    print("📋 RESUMEN DE PURGA")
    print("=" * 80)
    print(f"Total de archivos eliminados: {deleted_count}")
    
    if deleted_files:
        print(f"\nArchivos eliminados ({len(deleted_files)}):")
        for file in deleted_files:
            print(f"  • {file}")
    
    print("\n" + "=" * 80)
    print("✅ Purga de BNB completada exitosamente.")
    print("=" * 80)


if __name__ == "__main__":
    main()

