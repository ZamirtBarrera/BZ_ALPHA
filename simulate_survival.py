"""
Script de Simulación: Survival Mode en Escenario de Drawdown
Simula cómo el RiskManager asigna capital cuando hay pérdida de capital
y el presupuesto es insuficiente para operar los 20 activos completos.
"""

import logging
from src.core.risk_manager import (
    FLEET_SIZE,
    calcular_tamano_posicion_flota,
    SURVIVAL_TRADE_AMOUNT
)

# Suprimir logs durante la simulación
logging.getLogger().setLevel(logging.ERROR)


def simular_drawdown(capital_inicial: float, nivel_volatilidad: str = "NORMAL"):
    """
    Simula la asignación de capital a 20 activos en un escenario de drawdown.
    
    Args:
        capital_inicial: Capital inicial disponible (ej. $150)
        nivel_volatilidad: Nivel de volatilidad ("LOW", "NORMAL", "HIGH")
    
    Returns:
        Lista de diccionarios con información de cada asignación
    """
    capital_disponible = capital_inicial
    resultados = []
    
    print("=" * 100)
    print(f"SIMULACIÓN: Drawdown Scenario - Survival Mode")
    print("=" * 100)
    print(f"\nConfiguración:")
    print(f"  - Capital Inicial: ${capital_inicial:,.2f}")
    print(f"  - Nivel Volatilidad: {nivel_volatilidad}")
    print(f"  - Fleet Size: {FLEET_SIZE} activos")
    print(f"  - Survival Trade Amount: ${SURVIVAL_TRADE_AMOUNT:.2f}")
    print()
    print("=" * 100)
    print(f"{'Activo #':<10} | {'Asignación Solicitada':<25} | {'Asignación Real':<20} | {'Capital Restante':<20} | {'Estado':<15}")
    print("=" * 100)
    
    activos_con_presupuesto = 0
    activos_sin_presupuesto = 0
    capital_total_asignado = 0.0
    
    for activo_num in range(1, FLEET_SIZE + 1):
        # Calcular asignación solicitada usando el capital inicial (no el restante)
        # Esto simula que cada activo solicita su parte del capital total
        asignacion_solicitada = calcular_tamano_posicion_flota(capital_inicial, nivel_volatilidad)
        
        # Verificar si hay capital disponible para esta asignación
        if capital_disponible >= asignacion_solicitada:
            # Hay capital suficiente para la asignación solicitada
            asignacion_real = asignacion_solicitada
            capital_disponible -= asignacion_real
            capital_total_asignado += asignacion_real
            estado = "ASIGNADO"
            activos_con_presupuesto += 1
        elif capital_disponible >= SURVIVAL_TRADE_AMOUNT:
            # Capital insuficiente para asignación normal, pero suficiente para Survival Mode
            # Intentar usar Survival Mode con el capital restante
            asignacion_survival = calcular_tamano_posicion_flota(capital_disponible, nivel_volatilidad)
            if asignacion_survival > 0 and capital_disponible >= asignacion_survival:
                asignacion_real = asignacion_survival
                capital_disponible -= asignacion_real
                capital_total_asignado += asignacion_real
                estado = "SURVIVAL"
                activos_con_presupuesto += 1
            else:
                # No hay suficiente capital ni siquiera para Survival Mode
                asignacion_real = 0.0
                estado = "RECHAZADO"
                activos_sin_presupuesto += 1
        else:
            # No hay capital suficiente (menor a $11)
            asignacion_real = 0.0
            estado = "RECHAZADO"
            activos_sin_presupuesto += 1
        
        # Guardar resultado
        resultados.append({
            'activo_num': activo_num,
            'asignacion_solicitada': asignacion_solicitada,
            'asignacion_real': asignacion_real,
            'capital_restante': capital_disponible,
            'estado': estado
        })
        
        # Formatear valores para impresión
        asignacion_sol_str = f"${asignacion_solicitada:,.2f}" if asignacion_solicitada > 0 else "$0.00"
        asignacion_real_str = f"${asignacion_real:,.2f}" if asignacion_real > 0 else "$0.00"
        capital_rest_str = f"${capital_disponible:,.2f}"
        
        print(f"{activo_num:<10} | {asignacion_sol_str:<25} | {asignacion_real_str:<20} | {capital_rest_str:<20} | {estado:<15}")
    
    print("=" * 100)
    print()
    
    # Resumen
    print("=" * 100)
    print("RESUMEN DE ASIGNACIÓN")
    print("=" * 100)
    print(f"Capital Inicial: ${capital_inicial:,.2f}")
    print(f"Capital Total Asignado: ${capital_total_asignado:,.2f}")
    print(f"Capital Restante: ${capital_disponible:,.2f}")
    print(f"Capital No Utilizado: ${capital_inicial - capital_total_asignado:,.2f}")
    print()
    print(f"Activos con Presupuesto: {activos_con_presupuesto}/{FLEET_SIZE} ({activos_con_presupuesto/FLEET_SIZE*100:.1f}%)")
    print(f"Activos Rechazados: {activos_sin_presupuesto}/{FLEET_SIZE} ({activos_sin_presupuesto/FLEET_SIZE*100:.1f}%)")
    print()
    
    # Análisis de distribución
    asignaciones_por_estado = {}
    for resultado in resultados:
        estado = resultado['estado']
        if estado not in asignaciones_por_estado:
            asignaciones_por_estado[estado] = {
                'count': 0,
                'total': 0.0,
                'min': float('inf'),
                'max': 0.0
            }
        asignaciones_por_estado[estado]['count'] += 1
        asignaciones_por_estado[estado]['total'] += resultado['asignacion_real']
        asignaciones_por_estado[estado]['min'] = min(asignaciones_por_estado[estado]['min'], resultado['asignacion_real'])
        asignaciones_por_estado[estado]['max'] = max(asignaciones_por_estado[estado]['max'], resultado['asignacion_real'])
    
    print("=" * 100)
    print("ANÁLISIS POR ESTADO")
    print("=" * 100)
    for estado, stats in asignaciones_por_estado.items():
        if stats['count'] > 0:
            promedio = stats['total'] / stats['count'] if stats['count'] > 0 else 0
            print(f"\n{estado}:")
            print(f"  - Cantidad: {stats['count']} activos")
            print(f"  - Total Asignado: ${stats['total']:,.2f}")
            print(f"  - Promedio: ${promedio:,.2f}")
            if estado != "RECHAZADO":
                print(f"  - Rango: ${stats['min']:,.2f} - ${stats['max']:,.2f}")
    
    print()
    print("=" * 100)
    
    return resultados


if __name__ == "__main__":
    # Escenario principal: Capital inicial de $150
    print("\n" + "=" * 100)
    print("ESCENARIO 1: Capital Inicial $150 (Drawdown Scenario)")
    print("=" * 100)
    resultados_150 = simular_drawdown(150.0, "NORMAL")
    
    # Escenario adicional: Capital inicial de $100
    print("\n\n" + "=" * 100)
    print("ESCENARIO 2: Capital Inicial $100 (Drawdown Severo)")
    print("=" * 100)
    resultados_100 = simular_drawdown(100.0, "NORMAL")
    
    # Escenario adicional: Capital inicial de $200 (límite)
    print("\n\n" + "=" * 100)
    print("ESCENARIO 3: Capital Inicial $200 (Límite de Survival Mode)")
    print("=" * 100)
    resultados_200 = simular_drawdown(200.0, "NORMAL")

