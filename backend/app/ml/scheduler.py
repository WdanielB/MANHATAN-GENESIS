"""
scheduler.py — Secuenciación de pedidos (Job-Shop) HÍBRIDA: CP-SAT + GA.

Objetivo: ordenar la cola de producción para minimizar el Makespan y la
tardanza (tardiness) frente a las fechas de entrega, considerando la
variabilidad estocástica real de la planta.

Estrategia en dos etapas:
  1) CP-SAT (OR-Tools): resuelve el job-shop DETERMINISTA (tiempos = medias)
     y produce una secuencia warm-start de alta calidad muy rápido.
  2) GA (DEAP): refina esa secuencia. El FITNESS ejecuta el motor SimPy
     ESTOCÁSTICO con N réplicas y promedia (makespan + w·tardiness). Así el
     orden final es robusto ante averías, defectos y quiebres de stock —no
     solo óptimo en el caso teórico.

Ambas dependencias (ortools, deap) se importan de forma perezosa: si faltan,
el optimizador degrada a un heurístico EDD (Earliest Due Date) para no romper.
"""
from __future__ import annotations

import random
from typing import Any

import numpy as np

from ..config import STATIONS, settings
from ..simulation.event_logger import EventLogger
from ..simulation.simulation_engine import FactorySimulation


# --------------------------------------------------------------------------- #
#  Fitness: evalúa una secuencia contra el SimPy estocástico (sin DB)
# --------------------------------------------------------------------------- #
def _evaluate_sequence(
    sequence: list[str], orders: list[dict[str, Any]], replications: int
) -> tuple[float, float]:
    """Promedia makespan y tardanza sobre N réplicas estocásticas."""
    makespans, tards = [], []
    for r in range(replications):
        sim = FactorySimulation(
            orders, order_sequence=sequence,
            event_logger=EventLogger(persist=False),
            seed=settings.RANDOM_SEED + r,   # semilla distinta por réplica
        )
        res = sim.run()
        makespans.append(res["makespan_sec"])
        tards.append(res["avg_tardiness_sec"])
    return float(np.mean(makespans)), float(np.mean(tards))


# --------------------------------------------------------------------------- #
#  Etapa 1 — CP-SAT (warm-start determinista)
# --------------------------------------------------------------------------- #
def cp_sat_warmstart(orders: list[dict[str, Any]]) -> list[str]:
    """Resuelve el job-shop determinista y devuelve la secuencia de liberación.

    Cada pedido (job) visita las 5 estaciones en orden; cada estación (machine)
    no puede solapar operaciones. Se minimiza el makespan y se deriva la
    secuencia ordenando los jobs por su tiempo de inicio en la 1ª estación.
    """
    try:
        from ortools.sat.python import cp_model
    except ImportError:
        # Fallback: Earliest Due Date
        return [o["order_number"] for o in sorted(orders, key=lambda o: o["due_date_sec"])]

    model = cp_model.CpModel()
    horizon = int(sum(s.cycle_mean_sec for s in STATIONS) * len(orders) * 2) + 1
    durations = [int(s.cycle_mean_sec) for s in STATIONS]

    starts: dict[tuple[int, int], Any] = {}
    ends: dict[tuple[int, int], Any] = {}
    machine_intervals: dict[int, list] = {m: [] for m in range(len(STATIONS))}

    for j, _order in enumerate(orders):
        for m in range(len(STATIONS)):
            s = model.NewIntVar(0, horizon, f"s_{j}_{m}")
            e = model.NewIntVar(0, horizon, f"e_{j}_{m}")
            iv = model.NewIntervalVar(s, durations[m], e, f"iv_{j}_{m}")
            starts[(j, m)], ends[(j, m)] = s, e
            machine_intervals[m].append(iv)
            if m > 0:  # precedencia: estación m empieza tras terminar m-1
                model.Add(s >= ends[(j, m - 1)])

    for m in range(len(STATIONS)):
        model.AddNoOverlap(machine_intervals[m])

    makespan = model.NewIntVar(0, horizon, "makespan")
    model.AddMaxEquality(makespan, [ends[(j, len(STATIONS) - 1)] for j in range(len(orders))])
    model.Minimize(makespan)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5.0
    solver.Solve(model)

    first_starts = [(solver.Value(starts[(j, 0)]), orders[j]["order_number"])
                    for j in range(len(orders))]
    first_starts.sort()
    return [num for _, num in first_starts]


# --------------------------------------------------------------------------- #
#  Etapa 2 — GA (DEAP) sobre fitness estocástico
# --------------------------------------------------------------------------- #
def genetic_refine(
    orders: list[dict[str, Any]], seed_sequence: list[str]
) -> tuple[list[str], float, float]:
    """Refina la secuencia con un GA cuyo fitness es el SimPy estocástico."""
    order_numbers = [o["order_number"] for o in orders]

    try:
        from deap import base, creator, tools
    except ImportError:
        ms, td = _evaluate_sequence(seed_sequence, orders, settings.SIM_REPLICATIONS)
        return seed_sequence, ms, td

    # Definición de tipos DEAP (idempotente entre llamadas)
    if not hasattr(creator, "FitnessMin"):
        creator.create("FitnessMin", base.Fitness, weights=(-1.0,))
    if not hasattr(creator, "Individual"):
        creator.create("Individual", list, fitness=creator.FitnessMin)

    idx_of = {num: i for i, num in enumerate(order_numbers)}

    def decode(ind: list[int]) -> list[str]:
        return [order_numbers[i] for i in ind]

    def eval_ind(ind: list[int]):
        ms, td = _evaluate_sequence(decode(ind), orders, settings.SIM_REPLICATIONS)
        return (ms + settings.GA_TARDINESS_WEIGHT * td,)

    toolbox = base.Toolbox()
    toolbox.register("indices", random.sample, range(len(order_numbers)), len(order_numbers))
    toolbox.register("individual", tools.initIterate, creator.Individual, toolbox.indices)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)
    toolbox.register("mate", tools.cxOrdered)
    toolbox.register("mutate", tools.mutShuffleIndexes, indpb=0.15)
    toolbox.register("select", tools.selTournament, tournsize=3)
    toolbox.register("evaluate", eval_ind)

    random.seed(settings.RANDOM_SEED)
    pop = toolbox.population(n=settings.GA_POPULATION)
    # Sembrar el primer individuo con el warm-start de CP-SAT
    pop[0][:] = [idx_of[num] for num in seed_sequence]

    for ind in pop:
        ind.fitness.values = toolbox.evaluate(ind)

    for _gen in range(settings.GA_GENERATIONS):
        offspring = list(map(toolbox.clone, toolbox.select(pop, len(pop))))
        for c1, c2 in zip(offspring[::2], offspring[1::2]):
            if random.random() < 0.7:
                toolbox.mate(c1, c2)
                del c1.fitness.values, c2.fitness.values
        for m in offspring:
            if random.random() < 0.3:
                toolbox.mutate(m)
                del m.fitness.values
        for ind in (i for i in offspring if not i.fitness.valid):
            ind.fitness.values = toolbox.evaluate(ind)
        pop[:] = offspring

    best = tools.selBest(pop, 1)[0]
    best_seq = decode(best)
    ms, td = _evaluate_sequence(best_seq, orders, settings.SIM_REPLICATIONS)
    return best_seq, ms, td


# --------------------------------------------------------------------------- #
#  API pública del módulo
# --------------------------------------------------------------------------- #
def optimize_schedule(orders: list[dict[str, Any]]) -> dict[str, Any]:
    """Orquesta CP-SAT (warm-start) + GA (refinamiento estocástico)."""
    if len(orders) <= 1:
        seq = [o["order_number"] for o in orders]
        ms, td = (_evaluate_sequence(seq, orders, 1) if orders else (0.0, 0.0))
        return {"optimized_sequence": seq, "expected_makespan_sec": ms,
                "expected_tardiness_sec": td, "method": "trivial"}

    warm = cp_sat_warmstart(orders)
    best_seq, ms, td = genetic_refine(orders, warm)
    return {
        "optimized_sequence": best_seq,
        "expected_makespan_sec": round(ms, 2),
        "expected_tardiness_sec": round(td, 2),
        "method": "cp-sat+ga",
    }
