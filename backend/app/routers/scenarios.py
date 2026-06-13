"""
scenarios.py — CRUD de escenarios de simulación (estilo Arena) y ejecución.

GET    /api/scenarios            -> lista escenarios guardados
POST   /api/scenarios            -> crea/guarda un escenario (config de planta)
GET    /api/scenarios/{id}       -> detalle de un escenario
DELETE /api/scenarios/{id}       -> elimina un escenario
POST   /api/scenarios/{id}/simulate -> corre la simulación con la config del escenario
GET    /api/simulations          -> catálogo de corridas (run_id) con sus KPIs
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..config import stations_from_dicts, stations_to_dicts
from ..db import get_supabase
from ..schemas import (
    Scenario,
    ScenarioIn,
    ScenarioRunRequest,
    SimEvent,
    SimulateResponse,
    SimulationRunDetail,
    SimulationRunSummary,
)
from ..services import load_inventory_levels, load_orders
from ..simulation.event_logger import EventLogger
from ..simulation.simulation_engine import FactorySimulation

router = APIRouter(prefix="/api", tags=["scenarios"])


@router.get("/scenarios", response_model=list[Scenario])
def list_scenarios() -> list[Scenario]:
    client = get_supabase()
    rows = (
        client.table("scenarios")
        .select("*")
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )
    return [Scenario(**r) for r in rows]


@router.post("/scenarios", response_model=Scenario, status_code=201)
def create_scenario(scenario: ScenarioIn) -> Scenario:
    client = get_supabase()
    payload = scenario.model_dump(mode="json")
    res = client.table("scenarios").insert(payload).execute()
    if not res.data:
        raise HTTPException(400, "No se pudo crear el escenario.")
    return Scenario(**res.data[0])


@router.get("/scenarios/{scenario_id}", response_model=Scenario)
def get_scenario(scenario_id: str) -> Scenario:
    client = get_supabase()
    res = client.table("scenarios").select("*").eq("id", scenario_id).execute()
    if not res.data:
        raise HTTPException(404, "Escenario no encontrado.")
    return Scenario(**res.data[0])


@router.delete("/scenarios/{scenario_id}", status_code=204, response_model=None)
def delete_scenario(scenario_id: str) -> None:
    client = get_supabase()
    client.table("scenarios").delete().eq("id", scenario_id).execute()


@router.post("/scenarios/{scenario_id}/simulate", response_model=SimulateResponse)
def simulate_scenario(scenario_id: str, req: ScenarioRunRequest) -> SimulateResponse:
    client = get_supabase()
    res = client.table("scenarios").select("*").eq("id", scenario_id).execute()
    if not res.data:
        raise HTTPException(404, "Escenario no encontrado.")
    scenario = res.data[0]
    config = scenario["config"]

    orders = load_orders(req.order_sequence)
    if not orders:
        raise HTTPException(404, "No se encontraron pedidos para la secuencia dada.")

    stations = stations_from_dicts(config["stations"])
    rework_probability = config.get("rework_probability", 0.5)

    try:
        initial_inventory = load_inventory_levels()
    except Exception:
        initial_inventory = {}
    if not initial_inventory:
        initial_inventory = FactorySimulation._initial_inventory()

    run_id = None
    logger = EventLogger(persist=req.persist)

    if req.persist:
        run = (
            client.table("simulation_runs")
            .insert(
                {
                    "label": req.label or f"Run · {scenario['name']}",
                    "status": "running",
                    "scenario_id": scenario_id,
                    "scenario": {
                        "order_sequence": req.order_sequence,
                        "initial_inventory": initial_inventory,
                        "stations": stations_to_dicts(stations),
                    },
                }
            )
            .execute()
        )
        run_id = run.data[0]["id"]
        logger.run_id = run_id

    sim = FactorySimulation(
        orders,
        order_sequence=req.order_sequence,
        event_logger=logger,
        seed=req.seed,
        stations=stations,
        rework_probability=rework_probability,
        initial_inventory=initial_inventory,
    )
    result = sim.run()

    if req.persist and run_id:
        client.table("simulation_runs").update(
            {
                "status": "completed",
                "makespan_sec": result["makespan_sec"],
                "avg_tardiness_sec": result["avg_tardiness_sec"],
            }
        ).eq("id", run_id).execute()

    return SimulateResponse(
        run_id=run_id,
        makespan_sec=result["makespan_sec"],
        avg_tardiness_sec=result["avg_tardiness_sec"],
        n_events=result["n_events"],
        events=[] if req.persist else [SimEvent(**e) for e in result["events"]],
        initial_inventory=initial_inventory,
        stations=stations_to_dicts(stations),
    )


@router.get("/simulations", response_model=list[SimulationRunSummary])
def list_simulations(limit: int = 50) -> list[SimulationRunSummary]:
    client = get_supabase()
    rows = (
        client.table("simulation_runs")
        .select("id, label, status, makespan_sec, avg_tardiness_sec, created_at,"
                " scenario_id, scenarios(name)")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
        .data
        or []
    )
    out = []
    for r in rows:
        scenario = r.pop("scenarios", None) or {}
        r["scenario_name"] = scenario.get("name")
        out.append(SimulationRunSummary(**r))
    return out


@router.get("/simulations/{run_id}", response_model=SimulationRunDetail)
def get_simulation(run_id: str) -> SimulationRunDetail:
    client = get_supabase()
    res = (
        client.table("simulation_runs")
        .select("id, label, status, makespan_sec, avg_tardiness_sec, created_at,"
                " scenario_id, scenario, scenarios(name)")
        .eq("id", run_id)
        .execute()
    )
    if not res.data:
        raise HTTPException(404, "Run no encontrado.")
    r = res.data[0]
    scenario_rel = r.pop("scenarios", None) or {}
    r["scenario_name"] = scenario_rel.get("name")
    scenario_jsonb = r.pop("scenario", None) or {}
    r["order_sequence"] = scenario_jsonb.get("order_sequence", [])
    r["initial_inventory"] = scenario_jsonb.get("initial_inventory", {})
    r["stations"] = scenario_jsonb.get("stations", [])
    return SimulationRunDetail(**r)
