"""
BZ Alpha - Script de Limpieza de Artefactos
Script de utilidad para limpiar artefactos generados y forzar un re-entrenamiento limpio.

Uso:
    python src/utils/clean_project.py

Este script elimina:
- Modelos entrenados (models/*.joblib)
- Base de datos de Optuna (optuna.db si existe)
- Reportes CSV anteriores (reports/*.csv)
- NO elimina datos descargados (data/) para ahorrar tiempo
"""

import os
import glob
from pathlib import Path
from typing import List, Tuple


def find_and_delete_files(pattern: str, base_path: str = ".") -> List[str]:
    """
    Busca archivos que coincidan con un patrón y los elimina.
    
    Args:
        pattern: Patrón glob para buscar archivos (ej: 'models/*.joblib')
        base_path: Ruta base desde donde buscar (default: directorio actual)
    
    Returns:
        Lista de rutas de archivos eliminados
    """
    deleted = []
    search_path = os.path.join(base_path, pattern)
    files = glob.glob(search_path, recursive=False)
    
    for file_path in files:
        try:
            if os.path.isfile(file_path):
                os.remove(file_path)
                deleted.append(file_path)
                print(f"  ✅ Eliminado: {file_path}")
        except Exception as e:
            print(f"  ⚠️  Error eliminando {file_path}: {str(e)}")
    
    return deleted


def find_and_delete_db_files(base_path: str = ".") -> List[str]:
    """
    Busca archivos de base de datos de Optuna (.db) en la raíz y src/.
    
    Args:
        base_path: Ruta base del proyecto
    
    Returns:
        Lista de rutas de archivos .db eliminados
    """
    deleted = []
    
    # Buscar en la raíz del proyecto
    root_db_files = glob.glob(os.path.join(base_path, "*.db"))
    
    # Buscar en src/
    src_db_files = glob.glob(os.path.join(base_path, "src", "*.db"))
    
    all_db_files = root_db_files + src_db_files
    
    for db_file in all_db_files:
        try:
            if os.path.isfile(db_file):
                os.remove(db_file)
                deleted.append(db_file)
                print(f"  ✅ Eliminado: {db_file}")
        except Exception as e:
            print(f"  ⚠️  Error eliminando {db_file}: {str(e)}")
    
    return deleted


def clean_models(base_path: str = ".") -> Tuple[int, List[str]]:
    """
    Limpia modelos entrenados.
    
    Args:
        base_path: Ruta base del proyecto
    
    Returns:
        Tupla (número de archivos eliminados, lista de archivos eliminados)
    """
    print("\n📦 Limpiando modelos entrenados...")
    models_dir = os.path.join(base_path, "models")
    
    if not os.path.exists(models_dir):
        print(f"  ℹ️  Directorio 'models/' no existe. Nada que limpiar.")
        return 0, []
    
    # Buscar todos los archivos .joblib en models/
    deleted = find_and_delete_files("*.joblib", models_dir)
    
    if not deleted:
        print("  ℹ️  No se encontraron modelos para eliminar.")
    
    return len(deleted), deleted


def clean_optuna_db(base_path: str = ".") -> Tuple[int, List[str]]:
    """
    Limpia archivos de base de datos de Optuna.
    
    Args:
        base_path: Ruta base del proyecto
    
    Returns:
        Tupla (número de archivos eliminados, lista de archivos eliminados)
    """
    print("\n🗄️  Limpiando base de datos de Optuna...")
    
    deleted = find_and_delete_db_files(base_path)
    
    if not deleted:
        print("  ℹ️  No se encontraron archivos .db de Optuna (probablemente usa almacenamiento en memoria).")
    
    return len(deleted), deleted


def clean_reports(base_path: str = ".") -> Tuple[int, List[str]]:
    """
    Limpia reportes CSV anteriores.
    
    Args:
        base_path: Ruta base del proyecto
    
    Returns:
        Tupla (número de archivos eliminados, lista de archivos eliminados)
    """
    print("\n📊 Limpiando reportes CSV...")
    reports_dir = os.path.join(base_path, "reports")
    
    if not os.path.exists(reports_dir):
        print(f"  ℹ️  Directorio 'reports/' no existe. Nada que limpiar.")
        return 0, []
    
    # Buscar todos los archivos .csv en reports/
    deleted = find_and_delete_files("*.csv", reports_dir)
    
    if not deleted:
        print("  ℹ️  No se encontraron reportes CSV para eliminar.")
    
    return len(deleted), deleted


def main():
    """
    Función principal que ejecuta la limpieza completa del proyecto.
    """
    print("=" * 80)
    print("🧹 BZ ALPHA - LIMPIEZA DE ARTEFACTOS")
    print("=" * 80)
    print("\nEste script eliminará:")
    print("  • Modelos entrenados (models/*.joblib)")
    print("  • Base de datos de Optuna (optuna.db si existe)")
    print("  • Reportes CSV anteriores (reports/*.csv)")
    print("\n⚠️  NOTA: Los datos descargados en 'data/' NO se eliminarán.")
    print("=" * 80)
    
    # Obtener ruta base del proyecto (directorio donde está este script, subir dos niveles)
    script_path = Path(__file__).resolve()
    base_path = script_path.parent.parent.parent
    
    print(f"\n📁 Directorio base del proyecto: {base_path}")
    
    # Contadores
    total_deleted = 0
    all_deleted_files = []
    
    # 1. Limpiar modelos
    count, files = clean_models(str(base_path))
    total_deleted += count
    all_deleted_files.extend(files)
    
    # 2. Limpiar base de datos de Optuna
    count, files = clean_optuna_db(str(base_path))
    total_deleted += count
    all_deleted_files.extend(files)
    
    # 3. Limpiar reportes
    count, files = clean_reports(str(base_path))
    total_deleted += count
    all_deleted_files.extend(files)
    
    # Resumen final
    print("\n" + "=" * 80)
    print("📋 RESUMEN DE LIMPIEZA")
    print("=" * 80)
    print(f"Total de archivos eliminados: {total_deleted}")
    
    if all_deleted_files:
        print("\nArchivos eliminados:")
        for file in all_deleted_files:
            print(f"  • {file}")
    
    print("\n" + "=" * 80)
    print("✅ Limpieza completada. Listo para entrenamiento fresco.")
    print("=" * 80)


if __name__ == "__main__":
    main()














