"""
BZ Alpha - Script de Purga de Activos
Elimina definitivamente los activos que no superaron los estándares de calidad.

Uso:
    python src/utils/purge_assets.py

Este script elimina:
- Archivos de configuración en src/config/assets/
- Modelos .joblib en models/
- Reportes .csv en reports/
- Gráficos .png en charts/
"""

import os
import glob
from pathlib import Path
from typing import List, Tuple, Dict


# Mapeo de nombres de activos a sus formatos en diferentes archivos
ASSET_MAPPING: Dict[str, Dict[str, str]] = {
    'pltr': {
        'config_name': 'pltr',
        'ticker': 'PLTR',
        'model_name': 'pltr'
    },
    'amzn': {
        'config_name': 'amzn',
        'ticker': 'AMZN',
        'model_name': 'amzn'
    },
    'coin': {
        'config_name': 'coin',
        'ticker': 'COIN',
        'model_name': 'coin'
    },
    'xrp_usd': {
        'config_name': 'xrp_usd',
        'ticker': 'XRP-USD',
        'model_name': 'xrp_usd'
    },
    'meta': {
        'config_name': 'meta',
        'ticker': 'META',
        'model_name': 'meta'
    },
    'googl': {
        'config_name': 'googl',
        'ticker': 'GOOGL',
        'model_name': 'googl'
    },
    'msft': {
        'config_name': 'msft',
        'ticker': 'MSFT',
        'model_name': 'msft'
    },
    'nflx': {
        'config_name': 'nflx',
        'ticker': 'NFLX',
        'model_name': 'nflx'
    },
    'amd': {
        'config_name': 'amd',
        'ticker': 'AMD',
        'model_name': 'amd'
    },
    'ada_usd': {
        'config_name': 'ada_usd',
        'ticker': 'ADA-USD',
        'model_name': 'ada_usd'
    }
}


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
            return True
    except Exception as e:
        print(f"  ⚠️  Error eliminando {file_path}: {str(e)}")
        return False
    return False


def purge_config_files(assets: List[str], base_path: str) -> Tuple[int, List[str]]:
    """
    Elimina archivos de configuración de activos.
    
    Args:
        assets: Lista de nombres de activos a purgar
        base_path: Ruta base del proyecto
    
    Returns:
        Tupla (número de archivos eliminados, lista de archivos eliminados)
    """
    print("\n📝 Purgando archivos de configuración...")
    deleted = []
    config_dir = os.path.join(base_path, "src", "config", "assets")
    
    if not os.path.exists(config_dir):
        print(f"  ℹ️  Directorio 'src/config/assets/' no existe.")
        return 0, []
    
    for asset_key in assets:
        if asset_key not in ASSET_MAPPING:
            print(f"  ⚠️  Activo '{asset_key}' no encontrado en mapeo. Saltando...")
            continue
        
        config_name = ASSET_MAPPING[asset_key]['config_name']
        config_file = os.path.join(config_dir, f"{config_name}.py")
        
        if delete_file_safe(config_file):
            deleted.append(config_file)
            print(f"  ✅ Eliminado: {config_file}")
    
    if not deleted:
        print("  ℹ️  No se encontraron archivos de configuración para eliminar.")
    
    return len(deleted), deleted


def purge_models(assets: List[str], base_path: str) -> Tuple[int, List[str]]:
    """
    Elimina modelos .joblib de activos.
    
    Args:
        assets: Lista de nombres de activos a purgar
        base_path: Ruta base del proyecto
    
    Returns:
        Tupla (número de archivos eliminados, lista de archivos eliminados)
    """
    print("\n🤖 Purgando modelos entrenados...")
    deleted = []
    models_dir = os.path.join(base_path, "models")
    
    if not os.path.exists(models_dir):
        print(f"  ℹ️  Directorio 'models/' no existe.")
        return 0, []
    
    for asset_key in assets:
        if asset_key not in ASSET_MAPPING:
            print(f"  ⚠️  Activo '{asset_key}' no encontrado en mapeo. Saltando...")
            continue
        
        model_name = ASSET_MAPPING[asset_key]['model_name']
        model_file = os.path.join(models_dir, f"bz_alpha_model_{model_name}.joblib")
        
        if delete_file_safe(model_file):
            deleted.append(model_file)
            print(f"  ✅ Eliminado: {model_file}")
    
    if not deleted:
        print("  ℹ️  No se encontraron modelos para eliminar.")
    
    return len(deleted), deleted


def purge_reports(assets: List[str], base_path: str) -> Tuple[int, List[str]]:
    """
    Elimina reportes CSV de activos.
    
    Args:
        assets: Lista de nombres de activos a purgar
        base_path: Ruta base del proyecto
    
    Returns:
        Tupla (número de archivos eliminados, lista de archivos eliminados)
    """
    print("\n📊 Purgando reportes CSV...")
    deleted = []
    reports_dir = os.path.join(base_path, "reports")
    
    if not os.path.exists(reports_dir):
        print(f"  ℹ️  Directorio 'reports/' no existe.")
        return 0, []
    
    for asset_key in assets:
        if asset_key not in ASSET_MAPPING:
            print(f"  ⚠️  Activo '{asset_key}' no encontrado en mapeo. Saltando...")
            continue
        
        ticker = ASSET_MAPPING[asset_key]['ticker']
        report_file = os.path.join(reports_dir, f"trade_log_{ticker}.csv")
        
        if delete_file_safe(report_file):
            deleted.append(report_file)
            print(f"  ✅ Eliminado: {report_file}")
    
    if not deleted:
        print("  ℹ️  No se encontraron reportes CSV para eliminar.")
    
    return len(deleted), deleted


def purge_charts(assets: List[str], base_path: str) -> Tuple[int, List[str]]:
    """
    Elimina gráficos PNG de activos.
    
    Args:
        assets: Lista de nombres de activos a purgar
        base_path: Ruta base del proyecto
    
    Returns:
        Tupla (número de archivos eliminados, lista de archivos eliminados)
    """
    print("\n📈 Purgando gráficos PNG...")
    deleted = []
    charts_dir = os.path.join(base_path, "charts")
    
    if not os.path.exists(charts_dir):
        print(f"  ℹ️  Directorio 'charts/' no existe.")
        return 0, []
    
    for asset_key in assets:
        if asset_key not in ASSET_MAPPING:
            print(f"  ⚠️  Activo '{asset_key}' no encontrado en mapeo. Saltando...")
            continue
        
        ticker = ASSET_MAPPING[asset_key]['ticker']
        # Buscar todos los gráficos que coincidan con el patrón
        pattern = os.path.join(charts_dir, f"backtest_final_{ticker}_*.png")
        chart_files = glob.glob(pattern)
        
        for chart_file in chart_files:
            if delete_file_safe(chart_file):
                deleted.append(chart_file)
                print(f"  ✅ Eliminado: {chart_file}")
    
    if not deleted:
        print("  ℹ️  No se encontraron gráficos PNG para eliminar.")
    
    return len(deleted), deleted


def purge_csv_files(assets: List[str], base_path: str) -> Tuple[int, List[str]]:
    """
    Elimina archivos CSV de activos en data/ y en la raíz del proyecto.
    
    Busca archivos CSV que contengan los nombres de los activos descartados:
    ['PLTR', 'AMZN', 'COIN', 'XRP', 'META', 'GOOGL', 'MSFT', 'NFLX', 'AMD', 'ADA']
    
    Args:
        assets: Lista de nombres de activos a purgar
        base_path: Ruta base del proyecto
    
    Returns:
        Tupla (número de archivos eliminados, lista de archivos eliminados)
    """
    print("\n📄 Purgando archivos CSV en data/ y raíz del proyecto...")
    deleted = []
    
    # Lista de tickers a buscar (en mayúsculas)
    tickers_to_purge = ['PLTR', 'AMZN', 'COIN', 'XRP', 'META', 'GOOGL', 'MSFT', 'NFLX', 'AMD', 'ADA']
    
    # Buscar en data/
    data_dir = os.path.join(base_path, "data")
    if os.path.exists(data_dir):
        print(f"  🔍 Buscando CSV en {data_dir}...")
        for ticker in tickers_to_purge:
            # Buscar archivos que contengan el ticker (ej: PLTR_data.csv, XRP-USD_data.csv, etc.)
            patterns = [
                os.path.join(data_dir, f"{ticker}_*.csv"),
                os.path.join(data_dir, f"{ticker}-*.csv"),
                os.path.join(data_dir, f"*{ticker}*.csv")
            ]
            
            for pattern in patterns:
                csv_files = glob.glob(pattern)
                for csv_file in csv_files:
                    if delete_file_safe(csv_file):
                        deleted.append(csv_file)
                        print(f"  ✅ Eliminado: {csv_file}")
    else:
        print(f"  ℹ️  Directorio 'data/' no existe.")
    
    # Buscar en la raíz del proyecto
    print(f"  🔍 Buscando CSV en raíz del proyecto ({base_path})...")
    for ticker in tickers_to_purge:
        # Buscar archivos que contengan el ticker en la raíz
        patterns = [
            os.path.join(base_path, f"{ticker}_*.csv"),
            os.path.join(base_path, f"{ticker}-*.csv"),
            os.path.join(base_path, f"*{ticker}*.csv")
        ]
        
        for pattern in patterns:
            csv_files = glob.glob(pattern)
            for csv_file in csv_files:
                if delete_file_safe(csv_file):
                    deleted.append(csv_file)
                    print(f"  ✅ Eliminado: {csv_file}")
    
    if not deleted:
        print("  ℹ️  No se encontraron archivos CSV para eliminar.")
    
    return len(deleted), deleted


def main():
    """
    Función principal que ejecuta la purga de activos.
    """
    # Lista de activos a eliminar (Profit Factor < 2.0 o Rendimiento bajo)
    ASSETS_TO_PURGE = ['pltr', 'amzn', 'coin', 'xrp_usd', 'meta', 'googl', 'msft', 'nflx', 'amd', 'ada_usd']
    
    print("=" * 80)
    print("🗑️  BZ ALPHA - PURGA DE ACTIVOS")
    print("=" * 80)
    print("\nEste script eliminará definitivamente los siguientes activos:")
    for asset in ASSETS_TO_PURGE:
        if asset in ASSET_MAPPING:
            ticker = ASSET_MAPPING[asset]['ticker']
            print(f"  • {ticker} ({asset})")
    print("\nArchivos que se eliminarán:")
    print("  • Archivos de configuración en src/config/assets/")
    print("  • Modelos .joblib en models/")
    print("  • Reportes .csv en reports/")
    print("  • Gráficos .png en charts/")
    print("  • Archivos CSV en data/ y raíz del proyecto")
    print("=" * 80)
    
    # Obtener ruta base del proyecto
    script_path = Path(__file__).resolve()
    base_path = script_path.parent.parent.parent
    
    print(f"\n📁 Directorio base del proyecto: {base_path}")
    
    # Contadores
    total_deleted = 0
    all_deleted_files = []
    
    # 1. Purgar archivos de configuración
    count, files = purge_config_files(ASSETS_TO_PURGE, str(base_path))
    total_deleted += count
    all_deleted_files.extend(files)
    
    # 2. Purgar modelos
    count, files = purge_models(ASSETS_TO_PURGE, str(base_path))
    total_deleted += count
    all_deleted_files.extend(files)
    
    # 3. Purgar reportes
    count, files = purge_reports(ASSETS_TO_PURGE, str(base_path))
    total_deleted += count
    all_deleted_files.extend(files)
    
    # 4. Purgar gráficos
    count, files = purge_charts(ASSETS_TO_PURGE, str(base_path))
    total_deleted += count
    all_deleted_files.extend(files)
    
    # 5. Purgar archivos CSV en data/ y raíz
    count, files = purge_csv_files(ASSETS_TO_PURGE, str(base_path))
    total_deleted += count
    all_deleted_files.extend(files)
    
    # Resumen final
    print("\n" + "=" * 80)
    print("📋 RESUMEN DE PURGA")
    print("=" * 80)
    print(f"Total de archivos eliminados: {total_deleted}")
    
    if all_deleted_files:
        print(f"\nArchivos eliminados ({len(all_deleted_files)}):")
        for file in all_deleted_files:
            print(f"  • {file}")
    
    print("\n" + "=" * 80)
    print("✅ Purga completada exitosamente.")
    print("=" * 80)


if __name__ == "__main__":
    main()


