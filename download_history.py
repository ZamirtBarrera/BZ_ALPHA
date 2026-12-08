"""
Descarga el historial de ejecuciones (FILLS) de Alpaca Paper Trading
y lo exporta a CSV en la carpeta history/.
"""

import os
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient
from alpaca.broker.requests import GetAccountActivitiesRequest
from alpaca.trading.enums import ActivityType
from alpaca.common.enums import Sort

# Tamaño máximo de página permitido por la API de Alpaca
PAGE_SIZE = 100


def cargar_credenciales() -> tuple[str, str]:
    """Carga las credenciales de Alpaca desde variables de entorno."""
    api_key = os.getenv("APCA_API_KEY_ID")
    api_secret = os.getenv("APCA_API_SECRET_KEY")

    if not api_key or not api_secret:
        raise ValueError(
            "Credenciales no encontradas. Configure APCA_API_KEY_ID y "
            "APCA_API_SECRET_KEY en el archivo .env"
        )

    return api_key, api_secret


def crear_cliente_paper(api_key: str, api_secret: str) -> TradingClient:
    """Crea un cliente de trading conectado a la cuenta Paper."""
    return TradingClient(
        api_key=api_key,
        secret_key=api_secret,
        paper=True,
    )


def descargar_actividades_fill(client: TradingClient) -> list[dict[str, Any]]:
    """
    Obtiene todas las actividades de tipo FILL usando GetAccountActivitiesRequest.

    TradingClient no expone aún get_account_activities(); se usa el endpoint
    /v2/account/activities del Trading API con el mismo filtro de solicitud.
    """
    filtro = GetAccountActivitiesRequest(
        activity_types=[ActivityType.FILL],
        direction=Sort.ASC,
        page_size=PAGE_SIZE,
    )
    params = filtro.to_request_fields()

    # La API espera activity_types como lista separada por comas en query string
    if "activity_types" in params:
        tipos = params["activity_types"]
        if isinstance(tipos, list):
            params["activity_types"] = ",".join(
                t.value if hasattr(t, "value") else str(t) for t in tipos
            )

    todas_las_actividades: list[dict[str, Any]] = []
    pagina = 1

    print("[1/3] Conectado a Alpaca Paper. Descargando FILLS...")

    while True:
        lote = client.get("/account/activities", params)

        if not lote:
            break

        todas_las_actividades.extend(lote)
        print(f"      Página {pagina}: {len(lote)} registros (acumulado: {len(todas_las_actividades)})")

        if len(lote) < PAGE_SIZE:
            break

        params["page_token"] = lote[-1]["id"]
        pagina += 1

    return todas_las_actividades


def actividades_a_registros(actividades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Convierte las actividades FILL en una lista de diccionarios listos para pandas.
    """
    registros: list[dict[str, Any]] = []

    for act in actividades:
        if act.get("activity_type") != ActivityType.FILL.value:
            continue

        qty = float(act["qty"])
        price = float(act["price"])

        registros.append(
            {
                "transaction_time": act["transaction_time"],
                "symbol": act["symbol"],
                "side": str(act["side"]).lower(),
                "qty": qty,
                "price": price,
                "total_value": round(qty * price, 8),
                "order_id": str(act["order_id"]),
            }
        )

    return registros


def exportar_a_csv(df: pd.DataFrame, ruta: str) -> None:
    """Exporta el DataFrame a CSV sin índice."""
    df.to_csv(ruta, index=False)


def main() -> None:
    """Flujo principal: conectar, descargar, transformar y guardar."""
    print("=" * 60)
    print("BZ Alpha — Descarga de historial de FILLS (Alpaca Paper)")
    print("=" * 60)

    # Cargar variables de entorno desde .env en la raíz del proyecto
    load_dotenv()

    api_key, api_secret = cargar_credenciales()
    client = crear_cliente_paper(api_key, api_secret)

    # Verificar conexión
    cuenta = client.get_account()
    print(f"[OK] Cuenta conectada: {cuenta.account_number} (Paper)")

    actividades = descargar_actividades_fill(client)
    print(f"[2/3] Procesando {len(actividades)} actividades FILL...")

    registros = actividades_a_registros(actividades)

    if not registros:
        print("[AVISO] No se encontraron operaciones FILL en la cuenta.")
        df = pd.DataFrame(
            columns=[
                "transaction_time",
                "symbol",
                "side",
                "qty",
                "price",
                "total_value",
                "order_id",
            ]
        )
    else:
        df = pd.DataFrame(registros)
        df["transaction_time"] = pd.to_datetime(df["transaction_time"], utc=True)
        df = df.sort_values("transaction_time", ascending=True).reset_index(drop=True)

    os.makedirs("history", exist_ok=True)
    ruta_csv = os.path.join("history", "alpaca_trades_history.csv")

    print("[3/3] Exportando a CSV...")
    exportar_a_csv(df, ruta_csv)

    print("-" * 60)
    print(f"[OK] Descarga completada: {len(df)} operaciones exportadas.")
    print(f"   Archivo: {os.path.abspath(ruta_csv)}")
    print("=" * 60)


if __name__ == "__main__":
    main()
