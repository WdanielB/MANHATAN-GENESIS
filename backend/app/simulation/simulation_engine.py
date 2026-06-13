"""
simulation_engine.py — Motor de simulación de eventos discretos (SimPy).

Reproduce la planta de suelas como un Gemelo Digital estocástico:
  Mezclado -> Moldeo/Inyeccion -> Desbarbado -> Control Calidad -> Empaque

Cada estación es un `simpy.Resource` con capacidad finita. Los tiempos de ciclo
son LOGNORMALES, las averías se modelan vía MTBF/MTTR, los defectos producen
descarte o REWORK en QC, y la materia prima es un `simpy.Container` que puede
bloquear (BLOCKED) la línea ante un quiebre de stock.

Doble modo de operación:
  * persist=True  -> vuelca el Event Log a Supabase y devuelve KPIs.
  * persist=False -> NO toca la DB; devuelve los eventos en JSON. Lo usa el GA
                     para evaluar fitness miles de veces sin coste de I/O.

Ejecutable de forma aislada:
    python -m app.simulation.simulation_engine
"""
from __future__ import annotations

import json
from typing import Any, Optional

import numpy as np
import simpy

from ..config import STATIONS, StationConfig, settings
from .event_logger import EventLogger


class FactorySimulation:
    def __init__(
        self,
        orders: list[dict[str, Any]],
        order_sequence: Optional[list[str]] = None,
        event_logger: Optional[EventLogger] = None,
        seed: Optional[int] = None,
        stations: Optional[list[StationConfig]] = None,
        rework_probability: Optional[float] = None,
        initial_inventory: Optional[dict[str, float]] = None,
    ):
        """
        orders: lista de dicts con al menos:
            {order_number, quantity, due_date_sec, material}
        order_sequence: order_numbers en el orden de inyección a la línea.
            Si None, se usa el orden de `orders` tal cual.
        stations: lista de StationConfig a usar (por defecto, la línea base
            definida en config.STATIONS). Permite simular escenarios con
            distinta cantidad de operarios, tiempos de ciclo, % de pérdidas,
            fallos (MTBF/MTTR) y tiempos de espera/setup.
        rework_probability: prob. de reproceso en QC (por defecto, settings).
        """
        self.env = simpy.Environment()
        self.rng = np.random.default_rng(
            settings.RANDOM_SEED if seed is None else seed
        )
        self.logger = event_logger or EventLogger(persist=False)
        self.stations = stations or STATIONS
        self.rework_probability = (
            settings.REWORK_PROBABILITY if rework_probability is None else rework_probability
        )

        # Recursos: una estación = un Resource con `capacity` máquinas/operarios
        self.resources: dict[str, simpy.Resource] = {
            s.name: simpy.Resource(self.env, capacity=s.capacity) for s in self.stations
        }

        # Materia prima como contenedores (nivel inicial alto por defecto; el
        # router puede sobrescribir con el inventario real de Supabase)
        self.containers: dict[str, simpy.Container] = {}
        for mat, level in (initial_inventory or self._initial_inventory()).items():
            self.containers[mat] = simpy.Container(
                self.env, init=level, capacity=level * 10
            )

        # Ordenar pedidos según la secuencia optimizada
        by_num = {o["order_number"]: o for o in orders}
        seq = order_sequence or [o["order_number"] for o in orders]
        self.ordered: list[dict[str, Any]] = [by_num[n] for n in seq if n in by_num]

        self.completion: dict[str, float] = {}   # order_number -> finish sim_time
        self.tardiness: dict[str, float] = {}     # order_number -> tardanza (s)

    # ------------------------------------------------------------------ #
    #  Distribuciones estocásticas
    # ------------------------------------------------------------------ #
    @staticmethod
    def _initial_inventory() -> dict[str, float]:
        # Niveles generosos por defecto para correr sin DB (en kg)
        return {"rubber": 5000.0, "EVA": 3500.0, "polyurethane": 2800.0, "TPR": 4200.0}

    def _cycle_time(self, st: StationConfig) -> float:
        """Tiempo de ciclo lognormal con mediana = cycle_mean_sec."""
        return float(self.rng.lognormal(np.log(st.cycle_mean_sec), st.cycle_sigma))

    def _breakdown_delay(self, st: StationConfig, op_time: float) -> float:
        """Avería estocástica durante la operación (aprox. basada en MTBF/MTTR).

        Prob. de falla en esta operación ~ op_time / MTBF. Si ocurre, se añade
        un tiempo de reparación exponencial con media MTTR.
        """
        if st.mtbf_hours <= 0:
            return 0.0
        p_fail = min(1.0, op_time / (st.mtbf_hours * 3600.0))
        if self.rng.random() < p_fail:
            return float(self.rng.exponential(st.mttr_minutes * 60.0))
        return 0.0

    # ------------------------------------------------------------------ #
    #  Procesos SimPy
    # ------------------------------------------------------------------ #
    def _station_op(self, entity: str, st: StationConfig, order: dict[str, Any]):
        """Operación genérica en una estación (generador SimPy)."""
        res = self.resources[st.name]

        # Consumo de materia prima (receta del producto, solo en la estación
        # marcada como punto de consumo, p.ej. Mezclado)
        if st.material:
            recipe: dict[str, float] = order.get("recipe") or {}
            if not recipe:
                recipe = {st.material: st.kg_per_unit}
            for mat, kg_per_unit in recipe.items():
                need = kg_per_unit * order["quantity"]
                if need <= 0:
                    continue
                container = self.containers.get(mat)
                if container is not None:
                    if container.level < need:
                        self.logger.log(
                            self.env.now, entity, st.name, "BLOCKED",
                            st.machine_code, {"material": mat, "need_kg": need},
                        )
                    yield container.get(need)   # bloquea hasta reabastecer
                    self.logger.log(
                        self.env.now, entity, st.name, "CONSUME", st.machine_code,
                        {"material": mat, "qty_kg": round(need, 3)},
                    )

        self.logger.log(self.env.now, entity, st.name, "ARRIVE", st.machine_code,
                        {"queue_len": len(res.queue)})

        with res.request() as req:
            yield req

            # Espera/setup adicional (cambio de molde, ajuste de máquina, etc.)
            if st.wait_time_sec > 0:
                yield self.env.timeout(st.wait_time_sec)

            self.logger.log(self.env.now, entity, st.name, "START", st.machine_code)

            op_time = self._cycle_time(st)
            op_time += self._breakdown_delay(st, op_time)
            yield self.env.timeout(op_time)

            # ¿Defecto en esta estación?
            if self.rng.random() < st.defect_rate:
                self.logger.log(self.env.now, entity, st.name, "DEFECT",
                                st.machine_code, {"defect_rate": st.defect_rate})
                # En QC un defecto puede reprocesarse; en otras estaciones se descarta el lote
                if st.name == "Control Calidad" and self.rng.random() < self.rework_probability:
                    self.logger.log(self.env.now, entity, st.name, "REWORK", st.machine_code)
                    yield self.env.timeout(self._cycle_time(st))

            self.logger.log(self.env.now, entity, st.name, "FINISH", st.machine_code)

    def _order_flow(self, order: dict[str, Any]):
        """Recorre la línea secuencial completa para un pedido."""
        entity = order["order_number"]
        for st in self.stations:
            yield self.env.process(self._station_op(entity, st, order))

        finish = self.env.now
        self.completion[entity] = finish
        self.tardiness[entity] = max(0.0, finish - order.get("due_date_sec", finish))

    def _source(self):
        """Inyecta los pedidos a la línea en el orden optimizado.

        Pequeño headway entre lanzamientos para evitar avalancha instantánea
        (modela el ritmo de liberación de órdenes al piso).
        """
        for order in self.ordered:
            self.env.process(self._order_flow(order))
            yield self.env.timeout(5.0)

    # ------------------------------------------------------------------ #
    #  Ejecución
    # ------------------------------------------------------------------ #
    def run(self) -> dict[str, Any]:
        self.env.process(self._source())
        self.env.run()

        makespan = max(self.completion.values(), default=0.0)
        avg_tard = (
            sum(self.tardiness.values()) / len(self.tardiness)
            if self.tardiness else 0.0
        )

        self.logger.flush()  # no-op si persist=False

        return {
            "run_id": self.logger.run_id,
            "makespan_sec": round(makespan, 2),
            "avg_tardiness_sec": round(avg_tard, 2),
            "n_events": len(self.logger.buffer),
            "completion": self.completion,
            "events": self.logger.to_json(),
        }


# --------------------------------------------------------------------------- #
#  Demo aislada (sin DB) — verificación rápida del motor
# --------------------------------------------------------------------------- #
def _demo_orders(n: int = 6) -> list[dict[str, Any]]:
    mats = ["rubber", "EVA", "polyurethane"]
    return [
        {
            "order_number": f"ORD-{i:03d}",
            "quantity": 100 + 20 * i,
            "due_date_sec": 1800 + 600 * i,   # due dates escalonados
            "material": mats[i % 3],
        }
        for i in range(n)
    ]


if __name__ == "__main__":
    orders = _demo_orders()
    sim = FactorySimulation(orders, event_logger=EventLogger(persist=False))
    result = sim.run()
    summary = {k: v for k, v in result.items() if k != "events"}
    print(json.dumps(summary, indent=2, default=str))
    print(f"\nPrimeros 8 eventos de {result['n_events']}:")
    for e in result["events"][:8]:
        print(f"  t={e['sim_timestamp']:>8.1f}  {e['entity_id']:<8} "
              f"{e['process_name']:<18} {e['event_type']:<8} {e.get('resource_id')}")
