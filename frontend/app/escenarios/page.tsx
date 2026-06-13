"use client";

// escenarios/page.tsx — Editor de escenarios de simulación (estilo Arena).
//
// Permite definir/editar la línea de producción (operarios, tiempos de ciclo,
// variabilidad, % de pérdidas/defectos, fallos MTBF/MTTR y tiempos de espera
// por estación), guardar el escenario, ejecutarlo contra una secuencia de
// pedidos y consultar el catálogo de corridas (run_id) generadas.

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  api,
  DEFAULT_STATIONS,
  Order,
  Product,
  Scenario,
  SimulationRunSummary,
  StationConfig,
} from "../../lib/api";

// Materias primas conocidas (espejo del inventario en Supabase)
const MATERIALS = ["rubber", "EVA", "polyurethane", "TPR"];

function emptyConfig(): { name: string; description: string; rework_probability: number; stations: StationConfig[] } {
  return {
    name: "",
    description: "",
    rework_probability: 0.5,
    stations: DEFAULT_STATIONS.map((s) => ({ ...s })),
  };
}

export default function EscenariosPage() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [runs, setRuns] = useState<SimulationRunSummary[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [draft, setDraft] = useState(emptyConfig());
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Fórmulas de producto (BOM): productId -> { material: kg/unidad }
  const [products, setProducts] = useState<Product[]>([]);
  const [recipes, setRecipes] = useState<Record<string, Record<string, number>>>({});
  const [savingRecipe, setSavingRecipe] = useState<string | null>(null);

  // Estado del panel "Ejecutar"
  const [runningScenarioId, setRunningScenarioId] = useState<string | null>(null);
  const [sequence, setSequence] = useState<string[]>([]);
  const [runLabel, setRunLabel] = useState("");
  const [running, setRunning] = useState(false);

  async function refresh() {
    try {
      const [s, r, o, p] = await Promise.all([
        api.listScenarios(),
        api.listRuns(),
        api.listOrders(),
        api.listProducts(),
      ]);
      setScenarios(s);
      setRuns(r);
      setOrders(o);
      setProducts(p);
      setRecipes(Object.fromEntries(p.map((prod) => [prod.id, { ...prod.recipe }])));
    } catch (e) {
      setError(String(e));
    }
  }

  function updateRecipeQty(productId: string, material: string, kg: number) {
    setRecipes((r) => ({
      ...r,
      [productId]: { ...r[productId], [material]: kg },
    }));
  }

  async function saveRecipe(productId: string) {
    setSavingRecipe(productId);
    setError(null);
    try {
      const recipe = Object.fromEntries(
        Object.entries(recipes[productId] ?? {}).filter(([, kg]) => kg > 0)
      );
      const updated = await api.updateProductRecipe(productId, recipe);
      setProducts((ps) => ps.map((p) => (p.id === productId ? updated : p)));
      setRecipes((r) => ({ ...r, [productId]: { ...updated.recipe } }));
    } catch (e) {
      setError(String(e));
    } finally {
      setSavingRecipe(null);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  function updateStation(idx: number, patch: Partial<StationConfig>) {
    setDraft((d) => ({
      ...d,
      stations: d.stations.map((s, i) => (i === idx ? { ...s, ...patch } : s)),
    }));
  }

  async function saveScenario() {
    if (!draft.name.trim()) {
      setError("El escenario necesita un nombre.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await api.createScenario({
        name: draft.name,
        description: draft.description || undefined,
        config: { stations: draft.stations, rework_probability: draft.rework_probability },
      });
      setDraft(emptyConfig());
      await refresh();
    } catch (e) {
      setError(String(e));
    } finally {
      setSaving(false);
    }
  }

  async function deleteScenario(id: string) {
    if (!confirm("¿Eliminar este escenario?")) return;
    try {
      await api.deleteScenario(id);
      await refresh();
    } catch (e) {
      setError(String(e));
    }
  }

  function loadIntoBuilder(s: Scenario) {
    setDraft({
      name: `${s.name} (copia)`,
      description: s.description ?? "",
      rework_probability: s.config.rework_probability,
      stations: s.config.stations.map((st) => ({ ...st })),
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openRunPanel(id: string) {
    setRunningScenarioId(id);
    setSequence([]);
    setRunLabel("");
  }

  function toggleOrder(orderNumber: string) {
    setSequence((seq) =>
      seq.includes(orderNumber) ? seq.filter((o) => o !== orderNumber) : [...seq, orderNumber]
    );
  }

  async function executeRun() {
    if (!runningScenarioId || sequence.length === 0) return;
    setRunning(true);
    setError(null);
    try {
      await api.runScenario(runningScenarioId, {
        order_sequence: sequence,
        label: runLabel || undefined,
        persist: true,
      });
      setRunningScenarioId(null);
      await refresh();
    } catch (e) {
      setError(String(e));
    } finally {
      setRunning(false);
    }
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <header className="flex items-center gap-4 border-b border-slate-800 px-6 py-3">
        <h1 className="text-lg font-semibold">Digital Twin · Escenarios de Simulación</h1>
        <nav className="ml-auto flex gap-2 text-sm">
          <Link href="/" className="rounded px-3 py-1.5 hover:bg-slate-800">
            Vista 3D
          </Link>
          <span className="rounded bg-slate-800 px-3 py-1.5 font-medium">Escenarios</span>
        </nav>
      </header>

      {error && (
        <div className="mx-6 mt-4 rounded border border-red-800 bg-red-950/50 px-4 py-2 text-sm text-red-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 p-6 xl:grid-cols-2">
        {/* ------------------------------------------------------------ */}
        {/* Builder de estaciones (estilo Arena)                          */}
        {/* ------------------------------------------------------------ */}
        <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <h2 className="mb-3 text-base font-semibold">Construir escenario</h2>

          <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-sm">
              Nombre
              <input
                value={draft.name}
                onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))}
                placeholder="Ej. Turno reducido + 1 inyectora extra"
                className="rounded bg-slate-800 px-3 py-1.5 outline-none"
              />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              % Reproceso en QC (rework)
              <input
                type="number"
                min={0}
                max={100}
                step={1}
                value={Math.round(draft.rework_probability * 100)}
                onChange={(e) =>
                  setDraft((d) => ({ ...d, rework_probability: Number(e.target.value) / 100 }))
                }
                className="rounded bg-slate-800 px-3 py-1.5 outline-none"
              />
            </label>
            <label className="col-span-full flex flex-col gap-1 text-sm">
              Descripción
              <textarea
                value={draft.description}
                onChange={(e) => setDraft((d) => ({ ...d, description: e.target.value }))}
                rows={2}
                placeholder="Notas sobre el escenario (qué cambia respecto a la línea base)…"
                className="rounded bg-slate-800 px-3 py-1.5 outline-none"
              />
            </label>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] text-xs">
              <thead className="text-slate-400">
                <tr className="text-left">
                  <th className="py-1 pr-2">Estación</th>
                  <th className="px-2">Operarios/Máquinas</th>
                  <th className="px-2">T. ciclo (s)</th>
                  <th className="px-2">Variabilidad σ</th>
                  <th className="px-2">% Pérdidas</th>
                  <th className="px-2">MTBF (h)</th>
                  <th className="px-2">MTTR (min)</th>
                  <th className="px-2">Espera/Setup (s)</th>
                </tr>
              </thead>
              <tbody>
                {draft.stations.map((st, idx) => (
                  <tr key={st.name} className="border-t border-slate-800">
                    <td className="py-1.5 pr-2 font-medium">{st.name}</td>
                    <td className="px-2">
                      <input
                        type="number" min={1} max={20}
                        value={st.capacity}
                        onChange={(e) => updateStation(idx, { capacity: Number(e.target.value) })}
                        className="w-16 rounded bg-slate-800 px-2 py-1 outline-none"
                      />
                    </td>
                    <td className="px-2">
                      <input
                        type="number" min={1} step="0.1"
                        value={st.cycle_mean_sec}
                        onChange={(e) => updateStation(idx, { cycle_mean_sec: Number(e.target.value) })}
                        className="w-20 rounded bg-slate-800 px-2 py-1 outline-none"
                      />
                    </td>
                    <td className="px-2">
                      <input
                        type="number" min={0} max={2} step="0.05"
                        value={st.cycle_sigma}
                        onChange={(e) => updateStation(idx, { cycle_sigma: Number(e.target.value) })}
                        className="w-16 rounded bg-slate-800 px-2 py-1 outline-none"
                      />
                    </td>
                    <td className="px-2">
                      <input
                        type="number" min={0} max={100} step="0.5"
                        value={Math.round(st.defect_rate * 1000) / 10}
                        onChange={(e) => updateStation(idx, { defect_rate: Number(e.target.value) / 100 })}
                        className="w-16 rounded bg-slate-800 px-2 py-1 outline-none"
                      />
                    </td>
                    <td className="px-2">
                      <input
                        type="number" min={0} step="1"
                        value={st.mtbf_hours}
                        onChange={(e) => updateStation(idx, { mtbf_hours: Number(e.target.value) })}
                        className="w-16 rounded bg-slate-800 px-2 py-1 outline-none"
                      />
                    </td>
                    <td className="px-2">
                      <input
                        type="number" min={0} step="1"
                        value={st.mttr_minutes}
                        onChange={(e) => updateStation(idx, { mttr_minutes: Number(e.target.value) })}
                        className="w-16 rounded bg-slate-800 px-2 py-1 outline-none"
                      />
                    </td>
                    <td className="px-2">
                      <input
                        type="number" min={0} step="1"
                        value={st.wait_time_sec}
                        onChange={(e) => updateStation(idx, { wait_time_sec: Number(e.target.value) })}
                        className="w-20 rounded bg-slate-800 px-2 py-1 outline-none"
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="mt-2 text-xs text-slate-500">
            Operarios/Máquinas = recursos en paralelo (capacidad). % Pérdidas = probabilidad de
            defecto/descarte por lote. MTBF/MTTR modelan averías estocásticas. Espera/Setup es un
            tiempo fijo adicional antes de procesar (cambio de molde, ajuste, etc.).
          </p>

          <button
            onClick={saveScenario}
            disabled={saving}
            className="mt-4 rounded bg-blue-600 px-4 py-2 text-sm font-medium hover:bg-blue-500 disabled:opacity-50"
          >
            {saving ? "Guardando…" : "Guardar escenario"}
          </button>
        </section>

        {/* ------------------------------------------------------------ */}
        {/* Escenarios guardados + ejecución                              */}
        {/* ------------------------------------------------------------ */}
        <section className="rounded-lg border border-slate-800 bg-slate-900 p-4">
          <h2 className="mb-3 text-base font-semibold">Escenarios guardados</h2>
          <div className="flex flex-col gap-3">
            {scenarios.length === 0 && (
              <p className="text-sm text-slate-500">Aún no hay escenarios guardados.</p>
            )}
            {scenarios.map((s) => (
              <div key={s.id} className="rounded border border-slate-800 bg-slate-950 p-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold">{s.name}</h3>
                    {s.description && (
                      <p className="text-xs text-slate-400">{s.description}</p>
                    )}
                    <p className="mt-1 text-xs text-slate-500">
                      {s.config.stations.length} estaciones · rework{" "}
                      {Math.round(s.config.rework_probability * 100)}%
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    <button
                      onClick={() => loadIntoBuilder(s)}
                      className="rounded bg-slate-800 px-2 py-1 text-xs hover:bg-slate-700"
                    >
                      Editar/Copiar
                    </button>
                    <button
                      onClick={() => openRunPanel(s.id)}
                      className="rounded bg-emerald-700 px-2 py-1 text-xs hover:bg-emerald-600"
                    >
                      Ejecutar
                    </button>
                    <button
                      onClick={() => deleteScenario(s.id)}
                      className="rounded bg-red-900 px-2 py-1 text-xs hover:bg-red-800"
                    >
                      Eliminar
                    </button>
                  </div>
                </div>

                {runningScenarioId === s.id && (
                  <div className="mt-3 rounded border border-slate-700 bg-slate-900 p-3">
                    <p className="mb-2 text-xs font-medium text-slate-300">
                      Selecciona los pedidos y el orden de inyección a la línea (haz clic en
                      orden):
                    </p>
                    <div className="mb-2 flex flex-wrap gap-2">
                      {orders.map((o) => {
                        const pos = sequence.indexOf(o.order_number);
                        return (
                          <button
                            key={o.id}
                            onClick={() => toggleOrder(o.order_number)}
                            className={`rounded px-2 py-1 text-xs ${
                              pos >= 0
                                ? "bg-blue-600 text-white"
                                : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                            }`}
                          >
                            {o.order_number}
                            {pos >= 0 ? ` (#${pos + 1})` : ""}
                          </button>
                        );
                      })}
                      {orders.length === 0 && (
                        <span className="text-xs text-slate-500">No hay pedidos cargados.</span>
                      )}
                    </div>
                    <div className="mb-2 flex items-center gap-2">
                      <input
                        value={runLabel}
                        onChange={(e) => setRunLabel(e.target.value)}
                        placeholder={`Run · ${s.name}`}
                        className="flex-1 rounded bg-slate-800 px-2 py-1 text-xs outline-none"
                      />
                      <button
                        onClick={executeRun}
                        disabled={running || sequence.length === 0}
                        className="rounded bg-blue-600 px-3 py-1 text-xs font-medium hover:bg-blue-500 disabled:opacity-50"
                      >
                        {running ? "Corriendo…" : "Correr simulación"}
                      </button>
                      <button
                        onClick={() => setRunningScenarioId(null)}
                        className="rounded bg-slate-800 px-2 py-1 text-xs hover:bg-slate-700"
                      >
                        Cancelar
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>

          <h2 className="mb-2 mt-6 text-base font-semibold">Catálogo de corridas (run_id)</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="text-slate-400">
                <tr className="text-left">
                  <th className="py-1 pr-2">Fecha</th>
                  <th className="px-2">Etiqueta</th>
                  <th className="px-2">Escenario</th>
                  <th className="px-2">Estado</th>
                  <th className="px-2">Makespan (s)</th>
                  <th className="px-2">Tardanza media (s)</th>
                  <th className="px-2"></th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id} className="border-t border-slate-800">
                    <td className="py-1.5 pr-2 text-slate-400">
                      {new Date(r.created_at).toLocaleString()}
                    </td>
                    <td className="px-2">{r.label ?? "—"}</td>
                    <td className="px-2">{r.scenario_name ?? "—"}</td>
                    <td className="px-2">{r.status}</td>
                    <td className="px-2">{r.makespan_sec?.toFixed(1) ?? "—"}</td>
                    <td className="px-2">{r.avg_tardiness_sec?.toFixed(1) ?? "—"}</td>
                    <td className="px-2">
                      <Link
                        href={`/?run=${r.id}`}
                        className="rounded bg-slate-800 px-2 py-1 text-xs hover:bg-slate-700"
                      >
                        Ver en 3D
                      </Link>
                    </td>
                  </tr>
                ))}
                {runs.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-2 text-center text-slate-500">
                      Sin corridas todavía.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* ------------------------------------------------------------ */}
        {/* Fórmula de producto (BOM): materia prima por unidad           */}
        {/* ------------------------------------------------------------ */}
        <section className="rounded-lg border border-slate-800 bg-slate-900 p-4 xl:col-span-2">
          <h2 className="mb-1 text-base font-semibold">Fórmula del producto (BOM)</h2>
          <p className="mb-3 text-xs text-slate-500">
            Kg de cada materia prima que consume Mezclado por unidad producida. Algunos
            productos requieren varias materias primas a la vez (p. ej. TPR + caucho).
          </p>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] text-xs">
              <thead className="text-slate-400">
                <tr className="text-left">
                  <th className="py-1 pr-2">Producto</th>
                  <th className="px-2">SKU</th>
                  {MATERIALS.map((m) => (
                    <th key={m} className="px-2">{m} (kg/u)</th>
                  ))}
                  <th className="px-2"></th>
                </tr>
              </thead>
              <tbody>
                {products.map((p) => (
                  <tr key={p.id} className="border-t border-slate-800">
                    <td className="py-1.5 pr-2 font-medium">{p.name}</td>
                    <td className="px-2 text-slate-400">{p.sku}</td>
                    {MATERIALS.map((m) => (
                      <td key={m} className="px-2">
                        <input
                          type="number" min={0} step="0.01"
                          value={recipes[p.id]?.[m] ?? 0}
                          onChange={(e) => updateRecipeQty(p.id, m, Number(e.target.value))}
                          className="w-20 rounded bg-slate-800 px-2 py-1 outline-none"
                        />
                      </td>
                    ))}
                    <td className="px-2">
                      <button
                        onClick={() => saveRecipe(p.id)}
                        disabled={savingRecipe === p.id}
                        className="rounded bg-blue-600 px-2 py-1 text-xs font-medium hover:bg-blue-500 disabled:opacity-50"
                      >
                        {savingRecipe === p.id ? "Guardando…" : "Guardar"}
                      </button>
                    </td>
                  </tr>
                ))}
                {products.length === 0 && (
                  <tr>
                    <td colSpan={MATERIALS.length + 3} className="py-2 text-center text-slate-500">
                      Sin productos cargados.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </main>
  );
}
