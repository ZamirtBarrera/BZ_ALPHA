"""
Script de depuración para diagnosticar problemas con descarga de datos de criptomonedas.
Diagnostica por qué fallan ADA-USD y BNB-USD comparándolos con BTC-USD.
"""

import yfinance as yf
import pandas as pd
from datetime import datetime


def intentar_descargar(ticker: str, period: str = "5d", interval: str = "1h") -> pd.DataFrame:
    """
    Intenta descargar datos de un ticker usando yfinance.
    
    Args:
        ticker: Símbolo del ticker a descargar
        period: Período de datos (default: "5d")
        interval: Intervalo de datos (default: "1h")
    
    Returns:
        DataFrame con los datos o DataFrame vacío si falla
    """
    try:
        print(f"\n{'='*70}")
        print(f"🔍 Intentando descargar: {ticker}")
        print(f"   Período: {period}, Intervalo: {interval}")
        print(f"{'='*70}")
        
        df = yf.download(ticker, period=period, interval=interval, progress=False)
        
        if df.empty:
            print(f"❌ DataFrame VACÍO para {ticker}")
            return df
        
        # Si yfinance devuelve un MultiIndex, aplanarlo
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.droplevel(1)
        
        print(f"✅ DataFrame obtenido para {ticker}")
        print(f"   Forma: {df.shape}")
        print(f"   Columnas: {list(df.columns)}")
        print(f"   Rango de fechas: {df.index[0]} a {df.index[-1]}")
        print(f"   Primeras filas:")
        print(df.head(3).to_string())
        print(f"   Últimas filas:")
        print(df.tail(3).to_string())
        
        return df
        
    except Exception as e:
        print(f"❌ EXCEPCIÓN al descargar {ticker}:")
        print(f"   Tipo: {type(e).__name__}")
        print(f"   Mensaje: {str(e)}")
        import traceback
        print(f"   Traceback:")
        traceback.print_exc()
        return pd.DataFrame()


def probar_variaciones_ticker(base_ticker: str) -> dict:
    """
    Prueba diferentes variaciones de un ticker (USD, USDT, CAD, etc.).
    
    Args:
        base_ticker: Ticker base (ej: "ADA")
    
    Returns:
        Diccionario con resultados de cada variación
    """
    variaciones = [
        f"{base_ticker}-USD",
        f"{base_ticker}USDT",
        f"{base_ticker}-USDT",
        f"{base_ticker}USD",
        f"{base_ticker}-CAD",
        f"{base_ticker}CAD",
    ]
    
    resultados = {}
    
    print(f"\n{'#'*70}")
    print(f"🧪 PROBANDO VARIACIONES PARA: {base_ticker}")
    print(f"{'#'*70}")
    
    for variacion in variaciones:
        df = intentar_descargar(variacion)
        resultados[variacion] = {
            'exito': not df.empty,
            'filas': len(df),
            'columnas': len(df.columns) if not df.empty else 0
        }
        
        if not df.empty:
            print(f"✅ {variacion}: ÉXITO - {len(df)} filas")
        else:
            print(f"❌ {variacion}: FALLÓ - DataFrame vacío")
    
    return resultados


def main():
    """Función principal del script de depuración."""
    print("\n" + "="*70)
    print("🐛 SCRIPT DE DEPURACIÓN DE CRIPTOMONEDAS")
    print("="*70)
    print(f"Fecha/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Versión yfinance: {yf.__version__}")
    
    # Tickers a probar
    tickers_principales = ["ADA-USD", "BNB-USD", "BTC-USD"]
    
    print(f"\n{'='*70}")
    print("📊 PRUEBA 1: TICKERS PRINCIPALES (5 días, 1 hora)")
    print(f"{'='*70}")
    
    resultados_principales = {}
    
    for ticker in tickers_principales:
        df = intentar_descargar(ticker, period="5d", interval="1h")
        resultados_principales[ticker] = {
            'exito': not df.empty,
            'filas': len(df),
            'columnas': len(df.columns) if not df.empty else 0
        }
    
    # Resumen de resultados principales
    print(f"\n{'='*70}")
    print("📋 RESUMEN DE RESULTADOS PRINCIPALES")
    print(f"{'='*70}")
    for ticker, resultado in resultados_principales.items():
        estado = "✅ ÉXITO" if resultado['exito'] else "❌ FALLÓ"
        print(f"{ticker:15s} → {estado:10s} ({resultado['filas']} filas)")
    
    # Si ADA-USD falló, probar variaciones
    if not resultados_principales.get("ADA-USD", {}).get('exito', False):
        print(f"\n{'='*70}")
        print("🔬 ADA-USD falló, probando variaciones...")
        print(f"{'='*70}")
        resultados_ada = probar_variaciones_ticker("ADA")
        
        print(f"\n📋 RESUMEN VARIACIONES ADA:")
        for variacion, resultado in resultados_ada.items():
            estado = "✅" if resultado['exito'] else "❌"
            print(f"  {estado} {variacion:15s} → {resultado['filas']} filas")
    
    # Si BNB-USD falló, probar variaciones
    if not resultados_principales.get("BNB-USD", {}).get('exito', False):
        print(f"\n{'='*70}")
        print("🔬 BNB-USD falló, probando variaciones...")
        print(f"{'='*70}")
        resultados_bnb = probar_variaciones_ticker("BNB")
        
        print(f"\n📋 RESUMEN VARIACIONES BNB:")
        for variacion, resultado in resultados_bnb.items():
            estado = "✅" if resultado['exito'] else "❌"
            print(f"  {estado} {variacion:15s} → {resultado['filas']} filas")
    
    # Prueba adicional: intentar con diferentes períodos e intervalos
    print(f"\n{'='*70}")
    print("🔬 PRUEBA 2: DIFERENTES PERÍODOS E INTERVALOS")
    print(f"{'='*70}")
    
    tickers_fallidos = [
        ticker for ticker, resultado in resultados_principales.items()
        if not resultado['exito']
    ]
    
    if tickers_fallidos:
        print(f"Probando diferentes configuraciones para: {', '.join(tickers_fallidos)}")
        
        configuraciones = [
            ("1d", "15m"),
            ("2d", "1h"),
            ("7d", "1d"),
            ("1mo", "1d"),
        ]
        
        for ticker in tickers_fallidos:
            print(f"\n--- Probando {ticker} con diferentes configuraciones ---")
            for period, interval in configuraciones:
                print(f"\n  Configuración: period='{period}', interval='{interval}'")
                df = intentar_descargar(ticker, period=period, interval=interval)
                if not df.empty:
                    print(f"  ✅ ¡ÉXITO con esta configuración!")
                    break
                else:
                    print(f"  ❌ Falló con esta configuración")
    
    # Diagnóstico final
    print(f"\n{'='*70}")
    print("🎯 DIAGNÓSTICO FINAL")
    print(f"{'='*70}")
    
    if resultados_principales.get("BTC-USD", {}).get('exito', False):
        print("✅ BTC-USD funciona correctamente (referencia)")
    else:
        print("❌ BTC-USD también falla - problema general con yfinance")
    
    if resultados_principales.get("ADA-USD", {}).get('exito', False):
        print("✅ ADA-USD funciona correctamente")
    else:
        print("❌ ADA-USD NO funciona con el formato estándar")
        print("   → Verificar si necesita formato diferente (ej: ADAUSDT)")
    
    if resultados_principales.get("BNB-USD", {}).get('exito', False):
        print("✅ BNB-USD funciona correctamente")
    else:
        print("❌ BNB-USD NO funciona con el formato estándar")
        print("   → Verificar si necesita formato diferente (ej: BNBUSDT)")
    
    print(f"\n{'='*70}")
    print("✅ Script de depuración completado")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    main()
