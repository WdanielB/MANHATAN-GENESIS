#!/usr/bin/env python
"""
run_demo_tpr.py — Simulación especializada de suelas TPR (Thermoplastic Rubber).

TPR es un material premium con características superiores:
  - Tiempo de ciclo: 40s (más rápido que hule natural)
  - Tasa de defecto: 2% (muy baja, mejor calidad)
  - MTBF: 100h (máquinas muy confiables con TPR)
  - Densidad: 1.1-1.2 g/cm³ (ligero, elástico, durable)
  - Aplicaciones: calzado deportivo, premium comfort

Corre 10 órdenes TPR con demanda variada y visualiza el resultado en R3F.
"""
import json
from datetime import datetime

from app.simulation.simulation_engine import FactorySimulation, STATIONS
from app.simulation.event_logger import EventLogger
from app.ml.scheduler import optimize_schedule
import numpy as np

# ===== Configuración especializada para TPR =====
class TPRStationConfig:
    """Parámetros optimizados para producción de TPR."""

    def __init__(
        self,
        name: str,
        machine_code: str,
        pos: tuple,
        capacity: int,
        cycle_mean_sec: float,  # más rápido para TPR
        cycle_sigma: float,      # sigma baja = consistente
        defect_rate: float,      # baja defectividad
        mtbf_hours: float,       # alta confiabilidad
        mttr_minutes: float,
        material: str | None = None,
        kg_per_unit: float = 0.0,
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


# Línea de producción optimizada para TPR
TPR_STATIONS = [
    TPRStationConfig(
        name="Mezclado", machine_code="MIX-01-TPR", pos=(0, 0, 0),
        capacity=1, cycle_mean_sec=100, cycle_sigma=0.25, defect_rate=0.00,
        mtbf_hours=100, mttr_minutes=20, material="TPR", kg_per_unit=0.20,
    ),
    TPRStationConfig(
        name="Moldeo/Inyeccion", machine_code="INJ-01-TPR", pos=(6, 0, 0),
        capacity=2, cycle_mean_sec=40, cycle_sigma=0.20, defect_rate=0.02,
        mtbf_hours=100, mttr_minutes=25,
    ),
    TPRStationConfig(
        name="Desbarbado", machine_code="DEB-01-TPR", pos=(12, 0, 0),
        capacity=2, cycle_mean_sec=25, cycle_sigma=0.18, defect_rate=0.01,
        mtbf_hours=110, mttr_minutes=18,
    ),
    TPRStationConfig(
        name="Control Calidad", machine_code="QC-01-TPR", pos=(18, 0, 0),
        capacity=1, cycle_mean_sec=20, cycle_sigma=0.15, defect_rate=0.03,
        mtbf_hours=120, mttr_minutes=15,
    ),
    TPRStationConfig(
        name="Empaque", machine_code="PACK-01-TPR", pos=(24, 0, 0),
        capacity=1, cycle_mean_sec=18, cycle_sigma=0.12, defect_rate=0.00,
        mtbf_hours=150, mttr_minutes=10,
    ),
]


class TPRFactorySimulation(FactorySimulation):
    """Motor SimPy personalizado para TPR."""

    def __init__(self, orders, order_sequence=None, event_logger=None, seed=None):
        super().__init__(orders, order_sequence, event_logger, seed)
        # Sobrescribe los recursos con las máquinas TPR
        self.resources = {
            s.name: self.__class__._create_resource(self.env, s.capacity)
            for s in TPR_STATIONS
        }
        self.tpr_stations = {s.name: s for s in TPR_STATIONS}

    @staticmethod
    def _create_resource(env, capacity):
        import simpy
        return simpy.Resource(env, capacity=capacity)

    def _station_op(self, entity: str, station_name: str, order: dict):
        """Operación en una estación TPR."""
        st = self.tpr_stations[station_name]
        res = self.resources[st.name]

        # Consumo de materia prima (Mezclado)
        if st.material:
            need = st.kg_per_unit * order["quantity"]
            container = self.containers.get(st.material)
            if container is not None:
                if container.level < need:
                    self.logger.log(
                        self.env.now, entity, st.name, "BLOCKED",
                        st.machine_code, {"material": st.material, "need_kg": need},
                    )
                yield container.get(need)

        self.logger.log(self.env.now, entity, st.name, "ARRIVE", st.machine_code,
                        {"queue_len": len(res.queue), "material": "TPR"})

        with res.request() as req:
            yield req
            self.logger.log(self.env.now, entity, st.name, "START", st.machine_code)

            op_time = self._cycle_time(st)
            op_time += self._breakdown_delay(st, op_time)
            yield self.env.timeout(op_time)

            if self.rng.random() < st.defect_rate:
                self.logger.log(self.env.now, entity, st.name, "DEFECT",
                                st.machine_code, {"material": "TPR", "defect_rate": st.defect_rate})
                if st.name == "Control Calidad" and self.rng.random() < 0.5:
                    self.logger.log(self.env.now, entity, st.name, "REWORK", st.machine_code)
                    yield self.env.timeout(self._cycle_time(st))

            self.logger.log(self.env.now, entity, st.name, "FINISH", st.machine_code)

    def _order_flow(self, order: dict):
        """Recorre la línea para un pedido TPR."""
        entity = order["order_number"]
        for st in TPR_STATIONS:
            yield self.env.process(self._station_op(entity, st.name, order))

        finish = self.env.now
        self.completion[entity] = finish
        self.tardiness[entity] = max(0.0, finish - order.get("due_date_sec", finish))


# ===== Demo de TPR =====
def main():
    print("=" * 70)
    print("DEMO TPR — Suelas Premium Thermoplastic Rubber")
    print("=" * 70)

    # Órdenes de TPR con variedad de tamaños
    orders = [
        {
            "order_number": f"TPR-{i:03d}",
            "quantity": 150 + 30 * i,                  # lotes grandes de TPR
            "due_date_sec": 900 + 400 * i,            # due dates escalonadas
            "material": "TPR",
            "priority": (i % 3) + 1,
        }
        for i in range(10)
    ]

    print("\n[1] Optimizando secuencia para TPR (CP-SAT + GA)...")
    sched = optimize_schedule(orders)
    opt_seq = sched["optimized_sequence"]
    print(f"    Metodo: {sched['method']}")
    print(f"    Makespan: {sched['expected_makespan_sec']:.1f}s ({sched['expected_makespan_sec']/60:.1f} min)")
    print(f"    Tardiness: {sched['expected_tardiness_sec']:.1f}s")
    print(f"    Orden optimizado: {' -> '.join(opt_seq[:3])}... (10 ordenes TPR)")

    print("\n[2] Simulando produccion de TPR con SimPy...")
    logger = EventLogger(persist=False)
    sim = TPRFactorySimulation(orders, order_sequence=opt_seq, event_logger=logger, seed=42)
    result = sim.run()

    print(f"    Eventos generados: {result['n_events']}")
    print(f"    Makespan final: {result['makespan_sec']:.1f}s ({result['makespan_sec']/60:.1f} min)")
    print(f"    Tardiness promedio: {result['avg_tardiness_sec']:.1f}s")

    # Calidad: cuenta defectos
    n_defects = sum(1 for e in result["events"] if e["event_type"] == "DEFECT")
    n_reworks = sum(1 for e in result["events"] if e["event_type"] == "REWORK")
    print(f"    Defectos: {n_defects} (tasa: {100*n_defects/len(orders):.1f}%)")
    print(f"    Reprocesos: {n_reworks}")

    # Exporta demo_run_tpr.json
    demo_output = {
        "run_id": "tpr-" + datetime.now().isoformat(),
        "product_type": "TPR Premium",
        "makespan_sec": result["makespan_sec"],
        "avg_tardiness_sec": result["avg_tardiness_sec"],
        "n_events": result["n_events"],
        "n_orders": len(orders),
        "optimized_sequence": opt_seq,
        "events": result["events"],
    }

    with open("demo_run_tpr.json", "w") as f:
        json.dump(demo_output, f, indent=2)

    print(f"\nOK - Demo TPR guardada en demo_run_tpr.json")
    print(f"    run_id para frontend: {demo_output['run_id'][:40]}...")
    print(f"\n    Abre http://localhost:3001 y pega este run_id para ver")
    print(f"    las suelas TPR animadas en 3D (10 lotes, 5 estaciones)")


if __name__ == "__main__":
    main()
