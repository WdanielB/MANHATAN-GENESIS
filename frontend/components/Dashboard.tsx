// Dashboard.tsx — HUD en vivo del Gemelo Digital.
//
// Lee el Event Log ya cargado y, a partir del reloj virtual compartido
// (`clock.t`), calcula en tiempo real: unidades terminadas, defectos,
// reprocesos, bloqueos, colas por estación e inventario de materia prima
// restante (inicial - consumido hasta el instante actual).

import { useEffect, useState } from "react";
import { SimEvent } from "../lib/useSimulationEvents";
import { STATIONS } from "../lib/stations";
import { remainingInventory } from "../lib/inventory";
import { VirtualClock } from "./SoleBatch";

const LAST_STATION = STATIONS[STATIONS.length - 1].name;

export function Dashboard({
  events,
  clock,
  initialInventory,
}: {
  events: SimEvent[];
  clock: VirtualClock;
  initialInventory: Record<string, number>;
}) {
  const [t, setT] = useState(0);

  // El clock vive fuera de React (mutado por useFrame dentro del Canvas);
  // lo muestreamos a ritmo de UI para refrescar el HUD sin saturar renders.
  useEffect(() => {
    const id = setInterval(() => setT(clock.t), 200);
    return () => clearInterval(id);
  }, [clock]);

  const sorted = [...events].sort((a, b) => a.sim_timestamp - b.sim_timestamp);
  const past = sorted.filter((e) => e.sim_timestamp <= t);

  // Contadores globales
  let produced = 0;
  let defects = 0;
  let rework = 0;
  let blocked = 0;

  // Último evento conocido por (entidad, estación) -> estado actual en planta
  const lastByEntity: Record<string, SimEvent> = {};

  for (const ev of past) {
    if (ev.event_type === "FINISH" && ev.process_name === LAST_STATION) produced++;
    if (ev.event_type === "DEFECT") defects++;
    if (ev.event_type === "REWORK") rework++;
    if (ev.event_type === "BLOCKED") blocked++;
    lastByEntity[ev.entity_id] = ev;
  }

  const remaining = remainingInventory(events, t, initialInventory);

  // Colas por estación: cuántas entidades están actualmente esperando (ARRIVE
  // sin START aún) o en proceso (START sin FINISH aún)
  const queues: Record<string, { waiting: number; processing: number }> = {};
  for (const s of STATIONS) queues[s.name] = { waiting: 0, processing: 0 };
  for (const ev of Object.values(lastByEntity)) {
    const q = queues[ev.process_name];
    if (!q) continue;
    if (ev.event_type === "ARRIVE" || ev.event_type === "BLOCKED") q.waiting++;
    else if (ev.event_type === "START" || ev.event_type === "REWORK") q.processing++;
  }

  const materials = Object.keys(initialInventory);

  return (
    <div className="pointer-events-none absolute right-4 top-4 z-10 flex w-72 flex-col gap-3 text-xs">
      {/* Contadores */}
      <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-3 backdrop-blur">
        <div className="mb-2 font-semibold text-slate-300">
          Producción · t = {t.toFixed(0)}s
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Counter label="Terminados" value={produced} color="text-emerald-400" />
          <Counter label="Defectos" value={defects} color="text-red-400" />
          <Counter label="Reprocesos" value={rework} color="text-purple-400" />
          <Counter label="Bloqueos" value={blocked} color="text-amber-400" />
        </div>
      </div>

      {/* Colas por estación */}
      <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-3 backdrop-blur">
        <div className="mb-2 font-semibold text-slate-300">Estaciones</div>
        <div className="flex flex-col gap-1">
          {STATIONS.map((s) => {
            const q = queues[s.name];
            return (
              <div key={s.name} className="flex items-center justify-between">
                <span className="text-slate-400">{s.name}</span>
                <span className="flex gap-2">
                  <span className="text-blue-400">▶ {q.processing}</span>
                  <span className="text-amber-400">⏳ {q.waiting}</span>
                </span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Inventario de materia prima */}
      {materials.length > 0 && (
        <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-3 backdrop-blur">
          <div className="mb-2 font-semibold text-slate-300">Materia prima (kg)</div>
          <div className="flex flex-col gap-1.5">
            {materials.map((mat) => {
              const initial = initialInventory[mat] ?? 0;
              const rem = remaining[mat] ?? 0;
              const pct = initial > 0 ? (rem / initial) * 100 : 0;
              return (
                <div key={mat}>
                  <div className="flex justify-between text-slate-400">
                    <span>{mat}</span>
                    <span>{rem.toFixed(0)} / {initial.toFixed(0)}</span>
                  </div>
                  <div className="h-1.5 w-full rounded bg-slate-800">
                    <div
                      className="h-1.5 rounded bg-cyan-500"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

function Counter({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div className="rounded bg-slate-900 px-2 py-1.5">
      <div className="text-slate-500">{label}</div>
      <div className={`text-lg font-semibold ${color}`}>{value}</div>
    </div>
  );
}
