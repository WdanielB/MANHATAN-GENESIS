"""
inventory_optimizer.py — Stock de seguridad dinámico.

Calcula el safety stock y el reorder point por material balanceando el riesgo
de quiebre contra el sobrecosto de inventario. La clave es que la variabilidad
del Lead Time (sigma_LT) NO se asume: se ESTIMA a partir de las corridas
estocásticas de SimPy, capturando averías y colas reales.

Fórmula (demanda y lead time variables):
    safety_stock = z * sqrt( LT * sigma_d^2  +  d^2 * sigma_LT^2 )
    reorder_point = d * LT + safety_stock

donde d = demanda media por unidad de tiempo, sigma_d su desviación,
LT = lead time medio, sigma_LT su desviación (de SimPy).
"""
from __future__ import annotations

import math
from typing import Any

from ..config import settings


def compute_safety_stock(
    demand_mean: float,
    demand_std: float,
    lead_time_mean: float,
    lead_time_std: float,
    z: float | None = None,
) -> dict[str, float]:
    """Devuelve safety_stock y reorder_point para un material."""
    z = settings.SERVICE_LEVEL_Z if z is None else z
    variance = lead_time_mean * demand_std**2 + demand_mean**2 * lead_time_std**2
    safety_stock = z * math.sqrt(max(variance, 0.0))
    reorder_point = demand_mean * lead_time_mean + safety_stock
    return {
        "safety_stock_kg": round(safety_stock, 2),
        "reorder_point_kg": round(reorder_point, 2),
    }


def lead_time_stats_from_runs(makespans: list[float]) -> tuple[float, float]:
    """Media y desviación del lead time a partir de varias corridas SimPy."""
    if not makespans:
        return 0.0, 0.0
    n = len(makespans)
    mean = sum(makespans) / n
    var = sum((m - mean) ** 2 for m in makespans) / n
    return mean, math.sqrt(var)


def optimize_inventory(
    materials: list[dict[str, Any]],
    makespans: list[float],
) -> list[dict[str, Any]]:
    """Calcula stock de seguridad por material usando sigma_LT de SimPy.

    materials: [{material, demand_mean, demand_std, unit_cost}]
    makespans: lista de makespans de corridas recientes (segundos).
    """
    lt_mean, lt_std = lead_time_stats_from_runs(makespans)
    # Convertir LT de segundos a días (base de demanda diaria)
    lt_days = lt_mean / 86400.0
    lt_std_days = lt_std / 86400.0

    out = []
    for m in materials:
        ss = compute_safety_stock(
            demand_mean=m.get("demand_mean", 0.0),
            demand_std=m.get("demand_std", 0.0),
            lead_time_mean=lt_days,
            lead_time_std=lt_std_days,
        )
        out.append({"material": m["material"], **ss})
    return out
