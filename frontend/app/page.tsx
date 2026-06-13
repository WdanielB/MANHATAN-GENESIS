"use client";

// page.tsx — Dashboard de control del Gemelo Digital.
// Permite cargar una corrida (run_id), reproducir su línea de tiempo en 3D y
// disparar la optimización + simulación contra el backend.

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { Dashboard } from "../components/Dashboard";
import { FactoryScene } from "../components/FactoryScene";
import { VirtualClock } from "../components/SoleBatch";
import { api, DEFAULT_STATIONS, SimulationRunSummary, StationConfig } from "../lib/api";
import { useSimulationEvents } from "../lib/useSimulationEvents";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export default function Home() {
  return (
    <Suspense fallback={null}>
      <HomeInner />
    </Suspense>
  );
}

function HomeInner() {
  const searchParams = useSearchParams();
  const runFromQuery = searchParams.get("run");

  const [runId, setRunId] = useState<string>(runFromQuery ?? "");
  const [activeRun, setActiveRun] = useState<string | null>(runFromQuery);
  const [timeScale, setTimeScale] = useState(30);
  const [playing, setPlaying] = useState(true);
  const [busy, setBusy] = useState(false);
  const [runs, setRuns] = useState<SimulationRunSummary[]>([]);
  const [initialInventory, setInitialInventory] = useState<Record<string, number>>({});
  const [stations, setStations] = useState<StationConfig[]>([]);
  const clock = useRef<VirtualClock>({ t: 0 }).current;

  const { events, loading, error, keyframesByEntity, entities, duration } =
    useSimulationEvents(activeRun);

  useEffect(() => {
    api.listRuns().then(setRuns).catch(() => {});
  }, []);

  useEffect(() => {
    if (!activeRun) {
      setInitialInventory({});
      setStations([]);
      return;
    }
    api
      .getRun(activeRun)
      .then((r) => {
        setInitialInventory(r.initial_inventory ?? {});
        setStations(r.stations?.length ? r.stations : DEFAULT_STATIONS);
      })
      .catch(() => {
        setInitialInventory({});
        setStations(DEFAULT_STATIONS);
      });
  }, [activeRun]);

  async function runPipeline() {
    setBusy(true);
    try {
      // 1) Optimizar secuencia (CP-SAT + GA)
      const sched = await fetch(`${API_BASE}/api/optimize/schedule`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ order_numbers: [] }),
      }).then((r) => r.json());

      // 2) Simular y persistir el Event Log
      const sim = await fetch(`${API_BASE}/api/simulate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          order_sequence: sched.optimized_sequence,
          label: "ui-run",
          persist: true,
        }),
      }).then((r) => r.json());

      if (sim.run_id) {
        setRunId(sim.run_id);
        setActiveRun(sim.run_id);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="flex h-screen flex-col bg-slate-950 text-slate-100">
      <header className="flex items-center gap-4 border-b border-slate-800 px-6 py-3">
        <h1 className="text-lg font-semibold">
          Digital Twin · Fábrica de Suelas
        </h1>
        <div className="ml-auto flex items-center gap-2">
          <select
            value=""
            onChange={(e) => {
              if (e.target.value) {
                setRunId(e.target.value);
                setActiveRun(e.target.value);
              }
            }}
            className="rounded bg-slate-800 px-3 py-1.5 text-sm outline-none"
          >
            <option value="">Catálogo de corridas…</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {(r.label ?? r.id.slice(0, 8)) +
                  (r.scenario_name ? ` · ${r.scenario_name}` : "")}
              </option>
            ))}
          </select>
          <input
            value={runId}
            onChange={(e) => setRunId(e.target.value)}
            placeholder="run_id"
            className="w-72 rounded bg-slate-800 px-3 py-1.5 text-sm outline-none"
          />
          <button
            onClick={() => setActiveRun(runId || null)}
            className="rounded bg-slate-700 px-3 py-1.5 text-sm hover:bg-slate-600"
          >
            Cargar
          </button>
          <button
            onClick={runPipeline}
            disabled={busy}
            className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium hover:bg-blue-500 disabled:opacity-50"
          >
            {busy ? "Optimizando…" : "Optimizar + Simular"}
          </button>
          <Link
            href="/escenarios"
            className="rounded bg-slate-800 px-3 py-1.5 text-sm hover:bg-slate-700"
          >
            Escenarios
          </Link>
        </div>
      </header>

      <section className="flex items-center gap-4 border-b border-slate-800 px-6 py-2 text-sm">
        <button
          onClick={() => setPlaying((p) => !p)}
          className="rounded bg-slate-800 px-3 py-1 hover:bg-slate-700"
        >
          {playing ? "⏸ Pausa" : "▶ Reproducir"}
        </button>
        <label className="flex items-center gap-2">
          Velocidad ×{timeScale}
          <input
            type="range"
            min={1}
            max={120}
            value={timeScale}
            onChange={(e) => setTimeScale(Number(e.target.value))}
          />
        </label>
        <span className="text-slate-400">
          Lotes: {entities.length} · Duración virtual: {duration.toFixed(0)}s
          {loading && " · cargando…"}
          {error && <span className="text-red-400"> · {error}</span>}
        </span>
      </section>

      <div className="relative flex-1">
        {activeRun ? (
          <>
            <FactoryScene
              keyframesByEntity={keyframesByEntity}
              entities={entities}
              duration={duration}
              timeScale={timeScale}
              playing={playing}
              clock={clock}
              stations={stations}
              events={events}
              initialInventory={initialInventory}
            />
            <Dashboard events={events} clock={clock} initialInventory={initialInventory} />
          </>
        ) : (
          <div className="flex h-full items-center justify-center text-slate-500">
            Carga un run_id o ejecuta “Optimizar + Simular” para visualizar la planta.
          </div>
        )}
      </div>
    </main>
  );
}
