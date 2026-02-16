import os
import glob

print("🧹 Iniciando limpieza profunda...")

# Patrones de archivos a eliminar
patrones = [
    "**/*.json", 
    "**/*.db", 
    "**/*.pkl",
    "reports/*.csv"
]

files_deleted = 0

for patron in patrones:
    # Buscar en todas las carpetas y subcarpetas
    for file_path in glob.glob(patron, recursive=True):
        # No borrar archivos de configuración importantes ni el propio script
        if "settings.py" in file_path or "requirements.txt" in file_path or "clean_all.py" in file_path:
            continue
            
        try:
            os.remove(file_path)
            print(f"❌ Eliminado: {file_path}")
            files_deleted += 1
        except Exception as e:
            print(f"⚠️ No se pudo borrar {file_path}: {e}")

print(f"✨ Limpieza completada. {files_deleted} archivos eliminados.")