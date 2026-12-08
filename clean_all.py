import os
import glob

print("☢️  INICIANDO BORRADO NUCLEAR DE MEMORIA ☢️")

# Buscar en TODAS las carpetas (src, data, reports, root)
patrones = [
    "**/*.json",
    "**/*.pkl",
    "**/*.db",
    "src/**/*.json",
    "data/**/*.json"
]

contador = 0

for patron in patrones:
    # recursive=True busca dentro de subcarpetas
    archivos = glob.glob(patron, recursive=True)
    for archivo in archivos:
        # NO borrar configuraciones ni el propio script
        if "settings.py" in archivo or "borrar_todo.py" in archivo or "package" in archivo:
            continue
            
        try:
            os.remove(archivo)
            print(f"🗑️ Eliminado: {archivo}")
            contador += 1
        except Exception as e:
            print(f"⚠️ Error borrando {archivo}: {e}")

print(f"\n✅ LISTO. Se eliminaron {contador} archivos de memoria.")