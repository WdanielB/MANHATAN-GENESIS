#!/usr/bin/env python
"""
run_demo.py — Corre la simulación completa sin DB y exporta JSON para el frontend.

Simula 8 órdenes, optimiza con CP-SAT+GA, y guarda el resultado en
`demo_run.json` que el frontend puede consumir directamente vía
POST /api/simulate?demo=true.
"""
import json
from datetime import datetime, timedelta

from app.simulation.simulation_engine import FactorySimulation
from app.simulation.event_logger import EventLogger
from app.ml.scheduler import optimize_schedule

# Órdenes demo con fechas de entrega realistas
orders = [
    {"order_number": f"ORD-{i:03d}", "quantity": 80 + 10*i,
     "due_date_sec": 800 + 300*i, "material": ["rubber", "EVA", "polyurethane"][i % 3],
     "priority": (i % 5) + 1}
    for i in range(8)
]

print("=" * 60)
print("DEMO - Pipeline Completo (sin DB)")
print("=" * 60)

print("\n[1] Optimizando secuencia (CP-SAT + GA)...")
sched = optimize_schedule(orders)
opt_seq = sched["optimized_sequence"]
print(f"   Metodo: {sched['method']}")
print(f"   Makespan: {sched['expected_makespan_sec']:.1f}s")
print(f"   Tardiness promedio: {sched['expected_tardiness_sec']:.1f}s")
print(f"   Orden: {' -> '.join(opt_seq[:3])}... (8 ordenes)")

print("\n[2] Simulando con SimPy (JSON puro)...")
logger = EventLogger(persist=False)
sim = FactorySimulation(orders, order_sequence=opt_seq, event_logger=logger)
result = sim.run()
print(f"   Eventos generados: {result['n_events']}")
print(f"   Makespan final: {result['makespan_sec']:.1f}s")

# Formato que el frontend espera (sin run_id en modo demo)
demo_output = {
    "run_id": "demo-" + datetime.now().isoformat(),
    "makespan_sec": result["makespan_sec"],
    "avg_tardiness_sec": result["avg_tardiness_sec"],
    "n_events": result["n_events"],
    "optimized_sequence": opt_seq,
    "events": result["events"],
}

with open("demo_run.json", "w") as f:
    json.dump(demo_output, f, indent=2)

print(f"\nOK - Demo guardada en demo_run.json")
print(f"   Abre http://localhost:3000 y pega el run_id: {demo_output['run_id'][:30]}...")
print("\n   (El frontend hara mock de la llamada a GET /api/simulations/...)")
