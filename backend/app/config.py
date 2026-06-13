"""
config.py — Parámetros industriales del Digital Twin de la fábrica de suelas.

Centraliza TODA la física de la planta (estaciones, distribuciones de tiempo,
tasas de defecto, turnos) y las credenciales de Supabase. El motor SimPy, el
optimizador de ML y los seeds de la base de datos leen de aquí, garantizando
una única fuente de verdad.
"""
from __future__ import annotations

from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# ---------------------------------------------------------------------------
#  Definición de una estación de trabajo
# ---------------------------------------------------------------------------
class StationConfig:
    """Parámetros físicos de una estación de la línea de producción.

    Los tiempos de ciclo se modelan con distribución LOGNORMAL: positiva por
    definición y con cola derecha (procesos que ocasionalmente tardan mucho),
    lo que captura la variabilidad estocástica que las fórmulas analíticas
    tradicionales ignoran.
    """

    def __init__(
        self,
        name: str,
        machine_code: str,
        pos: tuple[float, float, float],
        capacity: int,            # nº de unidades de recurso en paralelo (máquinas/operarios)
        cycle_mean_sec: float,    # media del tiempo de ciclo (segundos)
        cycle_sigma: float,       # sigma del log (dispersión) de la lognormal
        defect_rate: float,       # prob. de defecto por lote en esta estación [0..1]
        mtbf_hours: float,        # mean time between failures
        mttr_minutes: float,      # mean time to repair
        material: str | None = None,   # materia prima que consume (solo Mezclado)
        kg_per_unit: float = 0.0,      # kg de materia prima por unidad producida
        wait_time_sec: float = 0.0,    # espera/setup adicional antes de operar (cambio de molde, etc.)
    ):
        self.name = name
        self.machine_code = machine_code
        self.pos = pos
        self.capacity = capacity
        self.cycle_mean_sec = cycle_mean_sec
        self.cycle_sigma = cycle_sigma
        self.defect_rate = defect_rate
        self.mtbf_hours = mtbf_hours
        self.mttr_minutes = mttr_minutes
        self.material = material
        self.kg_per_unit = kg_per_unit
        self.wait_time_sec = wait_time_sec


# ---------------------------------------------------------------------------
#  Línea de producción (orden secuencial de procesos)
# ---------------------------------------------------------------------------
STATIONS: List[StationConfig] = [
    StationConfig(
        name="Mezclado", machine_code="MIX-01", pos=(0, 0, 0),
        capacity=1, cycle_mean_sec=120, cycle_sigma=0.30, defect_rate=0.01,
        mtbf_hours=80, mttr_minutes=25, material="rubber", kg_per_unit=0.25,
    ),
    StationConfig(
        name="Moldeo/Inyeccion", machine_code="INJ-01", pos=(6, 0, 0),
        capacity=2, cycle_mean_sec=45, cycle_sigma=0.40, defect_rate=0.05,
        mtbf_hours=60, mttr_minutes=40,
    ),
    StationConfig(
        name="Desbarbado", machine_code="DEB-01", pos=(12, 0, 0),
        capacity=2, cycle_mean_sec=30, cycle_sigma=0.25, defect_rate=0.02,
        mtbf_hours=90, mttr_minutes=20,
    ),
    StationConfig(
        name="Control Calidad", machine_code="QC-01", pos=(18, 0, 0),
        capacity=1, cycle_mean_sec=25, cycle_sigma=0.20, defect_rate=0.08,
        mtbf_hours=120, mttr_minutes=15,
    ),
    StationConfig(
        name="Empaque", machine_code="PACK-01", pos=(24, 0, 0),
        capacity=1, cycle_mean_sec=20, cycle_sigma=0.15, defect_rate=0.00,
        mtbf_hours=150, mttr_minutes=10,
    ),
]

# Índice nombre -> estación para lookups O(1) en motor y frontend
STATION_BY_NAME = {s.name: s for s in STATIONS}


def stations_from_dicts(configs: list[dict]) -> List[StationConfig]:
    """Construye una lista de StationConfig a partir de dicts (config de un escenario).

    La posición 3D se hereda de STATION_BY_NAME por nombre (o (0,0,0) si es una
    estación nueva), ya que el layout de la planta es fijo en el frontend.
    """
    result: List[StationConfig] = []
    for c in configs:
        base = STATION_BY_NAME.get(c["name"])
        result.append(
            StationConfig(
                name=c["name"],
                machine_code=c["machine_code"],
                pos=base.pos if base else (0.0, 0.0, 0.0),
                capacity=c["capacity"],
                cycle_mean_sec=c["cycle_mean_sec"],
                cycle_sigma=c["cycle_sigma"],
                defect_rate=c["defect_rate"],
                mtbf_hours=c["mtbf_hours"],
                mttr_minutes=c["mttr_minutes"],
                material=c.get("material"),
                kg_per_unit=c.get("kg_per_unit", 0.0),
                wait_time_sec=c.get("wait_time_sec", 0.0),
            )
        )
    return result


def stations_to_dicts(stations: List[StationConfig]) -> list[dict]:
    """Serializa una lista de StationConfig a dicts (para el frontend)."""
    return [
        {
            "name": s.name,
            "machine_code": s.machine_code,
            "capacity": s.capacity,
            "cycle_mean_sec": s.cycle_mean_sec,
            "cycle_sigma": s.cycle_sigma,
            "defect_rate": s.defect_rate,
            "mtbf_hours": s.mtbf_hours,
            "mttr_minutes": s.mttr_minutes,
            "wait_time_sec": s.wait_time_sec,
            "material": s.material,
            "kg_per_unit": s.kg_per_unit,
        }
        for s in stations
    ]


# ---------------------------------------------------------------------------
#  Settings globales (env + constantes de planta)
# ---------------------------------------------------------------------------
class Settings(BaseSettings):
    """Configuración cargada desde `.env` (ver `.env.example`)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Supabase ---
    SUPABASE_URL: str = Field(default="")
    SUPABASE_KEY: str = Field(default="")  # service_role para inserts del backend

    # --- Turnos ---
    SHIFT_DURATION_HOURS: float = 8.0
    SHIFTS_PER_DAY: int = 3
    OPERATORS_PER_SHIFT: int = 6

    # --- Simulación ---
    RANDOM_SEED: int = 42
    SIM_REPLICATIONS: int = 5          # réplicas estocásticas para fitness del GA
    REWORK_PROBABILITY: float = 0.5    # prob. de reprocesar (vs descartar) un defecto en QC

    # --- Optimizador genético ---
    GA_POPULATION: int = 24
    GA_GENERATIONS: int = 15
    GA_TARDINESS_WEIGHT: float = 2.0   # peso de la tardanza vs makespan en el fitness

    # --- Inventario ---
    SERVICE_LEVEL_Z: float = 1.65      # z para ~95% nivel de servicio


settings = Settings()
