"""
Script de prueba para verificar que is_market_open funciona correctamente.
"""

from datetime import datetime
import pytz
from src.utils.market_utils import is_market_open, obtener_info_mercado

# Zona horaria de Nueva York
TZ_NY = pytz.timezone('America/New_York')

print("=" * 80)
print("🧪 PRUEBA DE is_market_open")
print("=" * 80)

# Casos de prueba
test_cases = [
    # Crypto - siempre debe ser True
    ("BTC-USD", None, True, "Crypto siempre abierto"),
    ("ETH/USD", None, True, "Crypto siempre abierto"),
    ("ADA-USD", None, True, "Crypto siempre abierto"),
    
    # Acciones - depende del horario
    ("AAPL", None, None, "Acción - depende del horario actual"),
    ("TSLA", None, None, "Acción - depende del horario actual"),
]

print("\n📊 RESULTADOS DE PRUEBA:")
print("-" * 80)

for ticker, fecha_utc, resultado_esperado, descripcion in test_cases:
    resultado = is_market_open(ticker, fecha_utc)
    info = obtener_info_mercado(ticker, fecha_utc)
    
    estado = "✅ ABIERTO" if resultado else "❌ CERRADO"
    emoji = "🟢" if resultado else "🔴"
    
    print(f"\n{emoji} {ticker:10s} → {estado:15s}")
    print(f"   Tipo: {info['tipo']}")
    print(f"   Razón: {info['razon']}")
    if info['tipo'] == 'stock':
        print(f"   Fecha NY: {info['fecha_ny'].strftime('%Y-%m-%d %H:%M:%S %Z')}")
        print(f"   Fecha UTC: {info['fecha_utc'].strftime('%Y-%m-%d %H:%M:%S %Z')}")
    
    if resultado_esperado is not None:
        if resultado == resultado_esperado:
            print(f"   ✅ Resultado correcto (esperado: {resultado_esperado})")
        else:
            print(f"   ❌ ERROR: Resultado incorrecto (esperado: {resultado_esperado}, obtenido: {resultado})")

# Prueba con fecha específica (Martes 14:00 ET - debería estar abierto)
print("\n" + "=" * 80)
print("🧪 PRUEBA CON FECHA ESPECÍFICA: Martes 14:00 ET (debería estar ABIERTO)")
print("=" * 80)

# Crear fecha: Martes, 14:00 ET
fecha_ny = TZ_NY.localize(datetime(2025, 1, 7, 14, 0, 0))  # Martes 7 de enero 2025, 14:00 ET
fecha_utc = fecha_ny.astimezone(pytz.UTC)

print(f"Fecha NY: {fecha_ny.strftime('%Y-%m-%d %H:%M:%S %Z')}")
print(f"Fecha UTC: {fecha_utc.strftime('%Y-%m-%d %H:%M:%S %Z')}")

resultado_aapl = is_market_open("AAPL", fecha_utc)
info_aapl = obtener_info_mercado("AAPL", fecha_utc)

print(f"\n📊 AAPL (Acción):")
print(f"   Estado: {'✅ ABIERTO' if resultado_aapl else '❌ CERRADO'}")
print(f"   Razón: {info_aapl['razon']}")

if resultado_aapl:
    print("   ✅ CORRECTO: El mercado debería estar abierto a las 14:00 ET en un martes")
else:
    print("   ❌ ERROR: El mercado debería estar abierto a las 14:00 ET en un martes")

# Prueba con fecha fuera de horario (Martes 20:00 ET - debería estar cerrado)
print("\n" + "=" * 80)
print("🧪 PRUEBA CON FECHA ESPECÍFICA: Martes 20:00 ET (debería estar CERRADO)")
print("=" * 80)

fecha_ny_cerrado = TZ_NY.localize(datetime(2025, 1, 7, 20, 0, 0))  # Martes 7 de enero 2025, 20:00 ET
fecha_utc_cerrado = fecha_ny_cerrado.astimezone(pytz.UTC)

print(f"Fecha NY: {fecha_ny_cerrado.strftime('%Y-%m-%d %H:%M:%S %Z')}")
print(f"Fecha UTC: {fecha_utc_cerrado.strftime('%Y-%m-%d %H:%M:%S %Z')}")

resultado_aapl_cerrado = is_market_open("AAPL", fecha_utc_cerrado)
info_aapl_cerrado = obtener_info_mercado("AAPL", fecha_utc_cerrado)

print(f"\n📊 AAPL (Acción):")
print(f"   Estado: {'✅ ABIERTO' if resultado_aapl_cerrado else '❌ CERRADO'}")
print(f"   Razón: {info_aapl_cerrado['razon']}")

if not resultado_aapl_cerrado:
    print("   ✅ CORRECTO: El mercado debería estar cerrado a las 20:00 ET")
else:
    print("   ❌ ERROR: El mercado debería estar cerrado a las 20:00 ET")

print("\n" + "=" * 80)
print("✅ Pruebas completadas")
print("=" * 80)
