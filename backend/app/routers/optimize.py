"""
optimize.py — Endpoints de optimización y ML.

POST /api/optimize/schedule   -> secuencia óptima (CP-SAT + GA)
POST /api/optimize/inventory  -> safety stock dinámico por material
POST /api/predict/delays      -> riesgo de retraso por pedido (XGBoost)
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..db import get_supabase
from ..ml import delay_predictor, inventory_optimizer, scheduler
from ..schemas import (
    PredictDelaysResponse, ScheduleRequest, ScheduleResponse,
)
from ..services import load_orders

router = APIRouter(prefix="/api", tags=["optimize"])


@router.post("/optimize/schedule", response_model=ScheduleResponse)
def optimize_schedule(req: ScheduleRequest) -> ScheduleResponse:
    orders = load_orders(req.order_numbers or None)
    if not orders:
        raise HTTPException(404, "No hay pedidos para optimizar.")
    result = scheduler.optimize_schedule(orders)

    # Marca los pedidos como 'scheduled' en el orden resultante
    client = get_supabase()
    client.table("orders").update({"status": "scheduled"}).in_(
        "order_number", result["optimized_sequence"]
    ).execute()

    return ScheduleResponse(**result)


@router.post("/predict/delays", response_model=PredictDelaysResponse)
def predict_delays(req: ScheduleRequest) -> PredictDelaysResponse:
    orders = load_orders(req.order_numbers or None)
    if not orders:
        raise HTTPException(404, "No hay pedidos para predecir.")
    preds = delay_predictor.predict(orders)

    # Persiste el riesgo en orders.predicted_delay_risk
    client = get_supabase()
    for order_number, risk in preds.items():
        client.table("orders").update({"predicted_delay_risk": risk}).eq(
            "order_number", order_number
        ).execute()

    return PredictDelaysResponse(predictions=preds)


@router.post("/optimize/inventory")
def optimize_inventory() -> dict:
    """Recalcula safety stock usando la variabilidad de las últimas corridas."""
    client = get_supabase()
    runs = (
        client.table("simulation_runs")
        .select("makespan_sec")
        .eq("status", "completed")
        .order("created_at", desc=True)
        .limit(30)
        .execute()
        .data
        or []
    )
    makespans = [r["makespan_sec"] for r in runs if r.get("makespan_sec")]

    inv = client.table("inventory").select("material, unit_cost").execute().data or []
    materials = [
        # Demanda placeholder: en producción se deriva del histórico de consumo
        {"material": m["material"], "demand_mean": 800.0, "demand_std": 150.0,
         "unit_cost": m["unit_cost"]}
        for m in inv
    ]
    results = inventory_optimizer.optimize_inventory(materials, makespans)

    for r in results:
        client.table("inventory").update(
            {"safety_stock_kg": r["safety_stock_kg"],
             "reorder_point_kg": r["reorder_point_kg"]}
        ).eq("material", r["material"]).execute()

    return {"updated": results, "based_on_runs": len(makespans)}
