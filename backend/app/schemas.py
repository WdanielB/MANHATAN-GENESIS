"""
schemas.py — Modelos Pydantic (contratos de la API).

Definen la forma de los datos que entran/salen de FastAPI y que consume el
frontend React Three Fiber.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
#  Órdenes
# ---------------------------------------------------------------------------
class OrderIn(BaseModel):
    order_number: str
    product_id: Optional[str] = None
    quantity: int = Field(gt=0)
    due_date: datetime
    priority: int = Field(default=3, ge=1, le=5)


class Order(OrderIn):
    id: str
    status: str = "pending"
    predicted_delay_risk: Optional[float] = None


# ---------------------------------------------------------------------------
#  Simulación
# ---------------------------------------------------------------------------
class SimEvent(BaseModel):
    """Un evento del Event Log — la unidad atómica del Digital Twin."""
    sim_timestamp: float
    entity_id: str
    process_name: str
    event_type: str                 # ARRIVE|START|FINISH|BLOCKED|DEFECT|REWORK
    resource_id: Optional[str] = None
    payload: Optional[dict[str, Any]] = None


class SimulateRequest(BaseModel):
    """Petición a POST /api/simulate."""
    order_sequence: list[str] = Field(
        ..., description="order_numbers en el orden de producción (ya optimizado)."
    )
    label: Optional[str] = None
    persist: bool = True            # False -> solo retorna JSON, no toca DB


class SimulateResponse(BaseModel):
    run_id: Optional[str] = None
    makespan_sec: float
    avg_tardiness_sec: float
    n_events: int
    events: list[SimEvent] = []     # incluido cuando persist=False (para R3F directo)
    initial_inventory: dict[str, float] = {}   # niveles iniciales de materia prima (kg)
    stations: list["StationConfigIn"] = []     # config efectiva de estaciones (para 3D/HUD)


# ---------------------------------------------------------------------------
#  Optimización / ML
# ---------------------------------------------------------------------------
class ScheduleRequest(BaseModel):
    order_numbers: list[str]


class ScheduleResponse(BaseModel):
    optimized_sequence: list[str]
    expected_makespan_sec: float
    expected_tardiness_sec: float
    method: str                     # 'cp-sat+ga'


class PredictDelaysResponse(BaseModel):
    predictions: dict[str, float]   # order_number -> riesgo [0..1]


# ---------------------------------------------------------------------------
#  Escenarios (configuración editable de la línea, estilo Arena)
# ---------------------------------------------------------------------------
class StationConfigIn(BaseModel):
    """Parámetros de una estación configurables desde la UI."""
    name: str
    machine_code: str
    capacity: int = Field(ge=1, le=20, description="Operarios/máquinas en paralelo")
    cycle_mean_sec: float = Field(gt=0, description="Tiempo de ciclo medio (s)")
    cycle_sigma: float = Field(ge=0, le=2, description="Variabilidad (sigma lognormal)")
    defect_rate: float = Field(ge=0, le=1, description="% de pérdidas/defectos")
    mtbf_hours: float = Field(ge=0, description="Tiempo medio entre fallos (h)")
    mttr_minutes: float = Field(ge=0, description="Tiempo medio de reparación (min)")
    wait_time_sec: float = Field(default=0, ge=0, description="Espera/setup adicional (s)")
    material: Optional[str] = None
    kg_per_unit: float = Field(default=0.0, ge=0)


class ScenarioConfig(BaseModel):
    stations: list[StationConfigIn]
    rework_probability: float = Field(default=0.5, ge=0, le=1)


class ScenarioIn(BaseModel):
    name: str
    description: Optional[str] = None
    config: ScenarioConfig


class Scenario(ScenarioIn):
    id: str
    created_at: datetime
    updated_at: datetime


class ScenarioRunRequest(BaseModel):
    order_sequence: list[str]
    label: Optional[str] = None
    persist: bool = True
    seed: Optional[int] = None


class SimulationRunSummary(BaseModel):
    id: str
    label: Optional[str] = None
    status: str
    scenario_id: Optional[str] = None
    scenario_name: Optional[str] = None
    makespan_sec: Optional[float] = None
    avg_tardiness_sec: Optional[float] = None
    created_at: datetime


class SimulationRunDetail(SimulationRunSummary):
    order_sequence: list[str] = []
    initial_inventory: dict[str, float] = {}
    stations: list[StationConfigIn] = []


# ---------------------------------------------------------------------------
#  Productos (fórmula / BOM)
# ---------------------------------------------------------------------------
class Product(BaseModel):
    id: str
    sku: str
    name: str
    material: str
    cycle_time_base_sec: float
    units_per_batch: int
    recipe: dict[str, float] = {}


class ProductRecipeIn(BaseModel):
    recipe: dict[str, float] = Field(
        ..., description="kg de cada materia prima por unidad producida"
    )
