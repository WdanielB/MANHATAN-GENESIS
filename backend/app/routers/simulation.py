"""
simulation.py — Endpoints de simulación.

POST /api/simulate                     -> corre SimPy y persiste el Event Log (o carga demo)
GET  /api/simulations/{run_id}/events  -> eventos cronológicos (consumidos por R3F)
"""
from __future__ import annotations

import json
import os
from fastapi import APIRouter, HTTPException

from ..config import STATIONS, stations_to_dicts
from ..db import get_supabase
from ..schemas import SimulateRequest, SimulateResponse, SimEvent
from ..services import load_inventory_levels, load_orders
from ..simulation.event_logger import EventLogger
from ..simulation.simulation_engine import FactorySimulation

router = APIRouter(prefix="/api", tags=["simulation"])


def _load_demo_data() -> dict | None:
    """Intenta cargar demo_run.json si existe (para dev sin DB)."""
    path = os.path.join(os.path.dirname(__file__), "..", "..", "demo_run.json")
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            return None
    return None


@router.post("/simulate", response_model=SimulateResponse)
def simulate(req: SimulateRequest) -> SimulateResponse:
    # Fallback a demo si no hay DB disponible
    demo = _load_demo_data()
    if demo and req.persist:
        return SimulateResponse(**demo)

    orders = load_orders(req.order_sequence)
    if not orders:
        raise HTTPException(404, "No se encontraron pedidos para la secuencia dada.")

    try:
        initial_inventory = load_inventory_levels()
    except Exception:
        initial_inventory = {}
    if not initial_inventory:
        initial_inventory = FactorySimulation._initial_inventory()

    run_id = None
    logger = EventLogger(persist=req.persist)

    if req.persist:
        try:
            client = get_supabase()
            run = (
                client.table("simulation_runs")
                .insert({"label": req.label, "status": "running",
                         "scenario": {
                             "order_sequence": req.order_sequence,
                             "initial_inventory": initial_inventory,
                             "stations": stations_to_dicts(STATIONS),
                         }})
                .execute()
            )
            run_id = run.data[0]["id"]
            logger.run_id = run_id
        except Exception as e:
            # Si falla Supabase, retorna el demo si existe
            if demo:
                return SimulateResponse(**demo)
            raise HTTPException(500, f"DB error: {e}")

    sim = FactorySimulation(
        orders,
        order_sequence=req.order_sequence,
        event_logger=logger,
        initial_inventory=initial_inventory,
    )
    result = sim.run()

    if req.persist and run_id:
        try:
            client.table("simulation_runs").update(
                {
                    "status": "completed",
                    "makespan_sec": result["makespan_sec"],
                    "avg_tardiness_sec": result["avg_tardiness_sec"],
                }
            ).eq("id", run_id).execute()
        except Exception:
            pass  # no-op si falla la actualización

    return SimulateResponse(
        run_id=run_id,
        makespan_sec=result["makespan_sec"],
        avg_tardiness_sec=result["avg_tardiness_sec"],
        n_events=result["n_events"],
        events=[] if req.persist else [SimEvent(**e) for e in result["events"]],
        initial_inventory=initial_inventory,
        stations=stations_to_dicts(STATIONS),
    )


@router.get("/simulations/{run_id}/events", response_model=list[SimEvent])
def get_events(run_id: str) -> list[SimEvent]:
    # Primero intenta demo local
    demo = _load_demo_data()
    if demo and run_id.startswith("demo"):
        return [SimEvent(**e) for e in demo.get("events", [])]

    # Sino, trae de Supabase
    try:
        client = get_supabase()
        rows = (
            client.table("simulation_event_logs")
            .select("sim_timestamp, entity_id, process_name, event_type, resource_id, payload")
            .eq("run_id", run_id)
            .order("sim_timestamp")
            .execute()
            .data
            or []
        )
        return [SimEvent(**r) for r in rows]
    except Exception:
        # Fallback a demo si no hay DB
        if demo:
            return [SimEvent(**e) for e in demo.get("events", [])]
        raise HTTPException(404, "Run no encontrado (sin DB disponible)")
