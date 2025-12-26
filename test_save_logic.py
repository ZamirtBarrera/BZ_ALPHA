import os
import joblib
import pandas as pd
from pathlib import Path

# --- SIMULACIÓN DE DATOS (Para no descargar nada) ---
print("1. Creando datos falsos...")
X = pd.DataFrame({'feature1': range(10), 'feature2': range(10)})
y = [0, 1] * 5
modelo_fake = {"modelo": "Soy un modelo de prueba", "score": 0.99}

# --- PROBAR RUTA ---
# Esta es la lógica estándar que debería tener tu proyecto.
# Al ejecutarlo desde la raíz BZ_ALPHA, esto debe funcionar nativamente.
ROOT_DIR = Path.cwd() # Donde estás parado ahora
MODELS_DIR = ROOT_DIR / "models"

print(f"2. Ruta detectada: {MODELS_DIR}")

if not MODELS_DIR.exists():
    print("   [AVISO] La carpeta models no existía, intentando crearla...")
    MODELS_DIR.mkdir(exist_ok=True)

ruta_destino = MODELS_DIR / "TEST_MODEL_V2.joblib"

# --- GUARDAR ---
print(f"3. Guardando en: {ruta_destino}")
try:
    joblib.dump(modelo_fake, ruta_destino)
    print("   ✅ joblib.dump ejecutado.")
except Exception as e:
    print(f"   ❌ ERROR al guardar: {e}")

# --- VERIFICACIÓN FÍSICA ---
if ruta_destino.exists():
    print("\nRESULTADO FINAL:")
    print("✅ EL SISTEMA DE GUARDADO FUNCIONA.")
    print(f"✅ Archivo creado en: {os.path.abspath(ruta_destino)}")
    print("Puedes borrar 'models/TEST_MODEL_V2.joblib' y continuar.")
else:
    print("\nRESULTADO FINAL:")
    print("❌ EL ARCHIVO NO APARECE. Hay un problema de permisos o ruta en Windows.")