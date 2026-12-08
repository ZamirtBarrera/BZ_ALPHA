"""
Análisis de rendimiento a partir del historial de FILLS de Alpaca.

Reconstruye PnL por símbolo usando inventario y flujo de caja cronológico.
"""

import os
from collections import defaultdict

import pandas as pd

# Fecha de corte: solo operaciones del modelo V2 (desplegado el 18-feb-2026)
FECHA_INICIO_ANALISIS = "2026-02-19"

# Umbral para considerar inventario "cerrado" (evita errores de punto flotante)
INVENTARIO_CERO = 1e-5
DECIMALES_INVENTARIO = 5

RUTA_HISTORIAL = os.path.join("history", "alpaca_trades_history.csv")
RUTA_RESUMEN = os.path.join("history", "performance_summary.csv")


def cargar_historial(ruta: str) -> pd.DataFrame:
    """Carga el CSV y normaliza tipos de datos."""
    df = pd.read_csv(ruta)
    df["transaction_time"] = pd.to_datetime(df["transaction_time"], utc=True)
    df["qty"] = df["qty"].astype(float)
    df["price"] = df["price"].astype(float)
    df["total_value"] = df["total_value"].astype(float)
    df["side"] = df["side"].str.lower().str.strip()
    return df.sort_values("transaction_time").reset_index(drop=True)


def reconstruir_pnl_por_simbolo(df: pd.DataFrame) -> pd.DataFrame:
    """
    Recorre el historial en orden cronológico y reconstruye PnL por símbolo.

    Lógica (perspectiva del trader):
      - Compra (buy):  sale dinero  -> cashflow -= total_value, inventario += qty
      - Venta (sell):  entra dinero -> cashflow += total_value, inventario -= qty

    PnL estimado al cerrar posición (inventario ~ 0):
      PnL = cashflow acumulado (equivale a vendido - comprado en ese ciclo).

    Con posición abierta al final:
      PnL estimado = cashflow + inventario * último_precio
      (marca la posición restante al precio del último fill del símbolo).
    """
    # Acumuladores por símbolo
    total_comprado: dict[str, float] = defaultdict(float)
    total_vendido: dict[str, float] = defaultdict(float)
    inventario: dict[str, float] = defaultdict(float)
    cashflow: dict[str, float] = defaultdict(float)
    ultimo_precio: dict[str, float] = defaultdict(float)
    # Costo promedio ponderado (para PnL realizado en ventas parciales)
    costo_promedio: dict[str, float] = defaultdict(float)
    pnl_realizado: dict[str, float] = defaultdict(float)

    for _, fila in df.iterrows():
        simbolo = fila["symbol"]
        lado = fila["side"]
        qty = float(fila["qty"])
        valor = float(fila["total_value"])
        precio = float(fila["price"])

        ultimo_precio[simbolo] = precio

        if lado == "buy":
            total_comprado[simbolo] += valor
            # Actualizar costo promedio antes de sumar inventario
            inv_prev = inventario[simbolo]
            if inv_prev + qty > INVENTARIO_CERO:
                costo_promedio[simbolo] = (
                    (inv_prev * costo_promedio[simbolo] + valor) / (inv_prev + qty)
                    if inv_prev > INVENTARIO_CERO
                    else precio
                )
            else:
                costo_promedio[simbolo] = precio
            inventario[simbolo] = round(inv_prev + qty, DECIMALES_INVENTARIO)
            cashflow[simbolo] -= valor

        elif lado == "sell":
            total_vendido[simbolo] += valor
            inv_prev = inventario[simbolo]
            # PnL realizado en esta venta = (precio venta - costo promedio) * qty
            if inv_prev > INVENTARIO_CERO and costo_promedio[simbolo] > 0:
                qty_cerrada = min(qty, inv_prev)
                pnl_realizado[simbolo] += (precio - costo_promedio[simbolo]) * qty_cerrada
            inventario[simbolo] = round(inv_prev - qty, DECIMALES_INVENTARIO)
            cashflow[simbolo] += valor

            # Si el inventario queda cerca de cero, el cashflow neto es el PnL del ciclo
            if abs(inventario[simbolo]) < INVENTARIO_CERO:
                inventario[simbolo] = 0.0
                costo_promedio[simbolo] = 0.0

    # Construir resumen por símbolo
    simbolos = sorted(set(df["symbol"].unique()))
    filas_resumen = []

    for simbolo in simbolos:
        inv = inventario[simbolo]
        cf = cashflow[simbolo]
        comprado = total_comprado[simbolo]
        vendido = total_vendido[simbolo]

        # PnL estimado: flujo de caja + valor mark-to-market de posición abierta
        if abs(inv) < INVENTARIO_CERO:
            pnl_estimado = cf
        else:
            pnl_estimado = cf + inv * ultimo_precio[simbolo]

        filas_resumen.append(
            {
                "symbol": simbolo,
                "total_comprado": round(comprado, 2),
                "total_vendido": round(vendido, 2),
                "pnl_estimado": round(pnl_estimado, 2),
                "inventario_final": inv,
                "pnl_realizado_ventas": round(pnl_realizado[simbolo], 2),
            }
        )

    return pd.DataFrame(filas_resumen)


def imprimir_metricas_globales(df: pd.DataFrame, resumen: pd.DataFrame) -> None:
    """Imprime métricas agregadas y top/bottom símbolos en consola."""
    volumen_total = df["total_value"].sum()
    compras = (df["side"] == "buy").sum()
    ventas = (df["side"] == "sell").sum()
    pnl_total = resumen["pnl_estimado"].sum()

    print("=" * 70)
    print("BZ Alpha — Análisis de rendimiento (Paper Trading)")
    print("=" * 70)
    print(f"\nVolumen total transado:     ${volumen_total:,.2f}")
    print(f"Operaciones (Fills) BUY:  {compras}")
    print(f"Operaciones (Fills) SELL: {ventas}")
    print(f"Total Fills:              {len(df)}")
    print(f"Símbolos únicos:          {df['symbol'].nunique()}")
    print(f"\nPnL total estimado (todos los símbolos): ${pnl_total:,.2f}")

    # Posiciones abiertas
    abiertas = resumen[resumen["inventario_final"].abs() >= INVENTARIO_CERO]
    if not abiertas.empty:
        print(f"\n[AVISO] {len(abiertas)} símbolo(s) con inventario abierto al final del historial:")
        for _, r in abiertas.iterrows():
            print(
                f"  - {r['symbol']}: inventario={r['inventario_final']:.5f}, "
                f"PnL parcial estimado=${r['pnl_estimado']:,.2f}"
            )

    print("\n--- Top 5 mejores símbolos (PnL estimado) ---")
    top5 = resumen.nlargest(5, "pnl_estimado")
    for _, r in top5.iterrows():
        print(f"  {r['symbol']:12}  PnL: ${r['pnl_estimado']:>12,.2f}  "
              f"(Comprado: ${r['total_comprado']:,.2f} | Vendido: ${r['total_vendido']:,.2f})")

    print("\n--- Top 5 peores símbolos (PnL estimado) ---")
    bottom5 = resumen.nsmallest(5, "pnl_estimado")
    for _, r in bottom5.iterrows():
        print(f"  {r['symbol']:12}  PnL: ${r['pnl_estimado']:>12,.2f}  "
              f"(Comprado: ${r['total_comprado']:,.2f} | Vendido: ${r['total_vendido']:,.2f})")

    print("\n" + "=" * 70)


def exportar_resumen(resumen: pd.DataFrame, ruta: str) -> None:
    """Exporta CSV con columnas solicitadas (sin columnas auxiliares de diagnóstico)."""
    export = resumen[["symbol", "total_comprado", "total_vendido", "pnl_estimado"]].copy()
    export.columns = ["Symbol", "Total Comprado $", "Total Vendido $", "PnL Estimado"]
    export.to_csv(ruta, index=False)


def filtrar_desde_fecha(df: pd.DataFrame, fecha_inicio: str) -> tuple[pd.DataFrame, int]:
    """
    Filtra el historial para analizar solo operaciones desde la fecha de corte (UTC).

    Returns:
        DataFrame filtrado y número de FILLS descartados (modelo anterior).
    """
    fecha_corte = pd.to_datetime(fecha_inicio, utc=True)
    total_antes = len(df)
    df_filtrado = df[df["transaction_time"] >= fecha_corte].reset_index(drop=True)
    descartados = total_antes - len(df_filtrado)
    return df_filtrado, descartados


def main() -> None:
    print("Cargando historial de operaciones...")
    df = cargar_historial(RUTA_HISTORIAL)
    print(f"  -> {len(df)} fills en CSV ({df['transaction_time'].min()} a {df['transaction_time'].max()})")

    print(f"\n[INFO] Filtrando operaciones. Analizando rendimiento desde: {FECHA_INICIO_ANALISIS}")
    df, fills_descartados = filtrar_desde_fecha(df, FECHA_INICIO_ANALISIS)
    print(f"  -> FILLS descartados (modelo anterior): {fills_descartados}")
    print(f"  -> FILLS a analizar (modelo V2):         {len(df)}")

    if df.empty:
        print("\n[AVISO] No hay operaciones en el rango filtrado. No se generará resumen.")
        return

    if len(df) > 0:
        print(
            f"  -> Rango analizado: {df['transaction_time'].min()} "
            f"a {df['transaction_time'].max()}"
        )

    print("\nReconstruyendo PnL por símbolo (inventario + flujo de caja)...")
    resumen = reconstruir_pnl_por_simbolo(df)

    imprimir_metricas_globales(df, resumen)

    os.makedirs("history", exist_ok=True)
    exportar_resumen(resumen, RUTA_RESUMEN)
    print(f"\n[OK] Resumen exportado: {os.path.abspath(RUTA_RESUMEN)}")


if __name__ == "__main__":
    main()
