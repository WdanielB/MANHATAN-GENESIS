// api.ts — Tipos y helpers compartidos para hablar con el backend FastAPI.

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export interface StationConfig {
  name: string;
  machine_code: string;
  capacity: number;          // operarios/máquinas en paralelo
  cycle_mean_sec: number;    // tiempo de ciclo medio (s)
  cycle_sigma: number;       // variabilidad (sigma lognormal)
  defect_rate: number;       // % de pérdidas/defectos [0..1]
  mtbf_hours: number;        // tiempo medio entre fallos (h)
  mttr_minutes: number;      // tiempo medio de reparación (min)
  wait_time_sec: number;     // espera/setup adicional (s)
  material?: string | null;
  kg_per_unit?: number;
}

export interface ScenarioConfig {
  stations: StationConfig[];
  rework_probability: number;
}

export interface Scenario {
  id: string;
  name: string;
  description?: string | null;
  config: ScenarioConfig;
  created_at: string;
  updated_at: string;
}

export interface SimulationRunSummary {
  id: string;
  label?: string | null;
  status: string;
  scenario_id?: string | null;
  scenario_name?: string | null;
  makespan_sec?: number | null;
  avg_tardiness_sec?: number | null;
  created_at: string;
}

export interface SimulationRunDetail extends SimulationRunSummary {
  order_sequence: string[];
  initial_inventory: Record<string, number>;
  stations: StationConfig[];
}

export interface Product {
  id: string;
  sku: string;
  name: string;
  material: string;
  cycle_time_base_sec: number;
  units_per_batch: number;
  recipe: Record<string, number>; // material -> kg por unidad
}

export interface Order {
  id: string;
  order_number: string;
  product_id?: string | null;
  quantity: number;
  due_date: string;
  priority: number;
  status: string;
}

// Línea base por defecto (espejo de backend/app/config.py STATIONS) para
// armar escenarios nuevos desde cero en el builder.
export const DEFAULT_STATIONS: StationConfig[] = [
  {
    name: "Mezclado", machine_code: "MIX-01", capacity: 1,
    cycle_mean_sec: 120, cycle_sigma: 0.30, defect_rate: 0.01,
    mtbf_hours: 80, mttr_minutes: 25, wait_time_sec: 0,
    material: "rubber", kg_per_unit: 0.25,
  },
  {
    name: "Moldeo/Inyeccion", machine_code: "INJ-01", capacity: 2,
    cycle_mean_sec: 45, cycle_sigma: 0.40, defect_rate: 0.05,
    mtbf_hours: 60, mttr_minutes: 40, wait_time_sec: 0,
  },
  {
    name: "Desbarbado", machine_code: "DEB-01", capacity: 2,
    cycle_mean_sec: 30, cycle_sigma: 0.25, defect_rate: 0.02,
    mtbf_hours: 90, mttr_minutes: 20, wait_time_sec: 0,
  },
  {
    name: "Control Calidad", machine_code: "QC-01", capacity: 1,
    cycle_mean_sec: 25, cycle_sigma: 0.20, defect_rate: 0.08,
    mtbf_hours: 120, mttr_minutes: 15, wait_time_sec: 0,
  },
  {
    name: "Empaque", machine_code: "PACK-01", capacity: 1,
    cycle_mean_sec: 20, cycle_sigma: 0.15, defect_rate: 0.00,
    mtbf_hours: 150, mttr_minutes: 10, wait_time_sec: 0,
  },
];

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status} ${path}: ${text}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  listScenarios: () => fetchJSON<Scenario[]>("/api/scenarios"),
  createScenario: (body: { name: string; description?: string; config: ScenarioConfig }) =>
    fetchJSON<Scenario>("/api/scenarios", { method: "POST", body: JSON.stringify(body) }),
  deleteScenario: (id: string) =>
    fetchJSON<void>(`/api/scenarios/${id}`, { method: "DELETE" }),
  runScenario: (
    id: string,
    body: { order_sequence: string[]; label?: string; persist?: boolean; seed?: number }
  ) =>
    fetchJSON<{ run_id: string | null; makespan_sec: number; avg_tardiness_sec: number; n_events: number }>(
      `/api/scenarios/${id}/simulate`,
      { method: "POST", body: JSON.stringify(body) }
    ),
  listRuns: () => fetchJSON<SimulationRunSummary[]>("/api/simulations?limit=50"),
  getRun: (id: string) => fetchJSON<SimulationRunDetail>(`/api/simulations/${id}`),
  listProducts: () => fetchJSON<Product[]>("/api/products"),
  updateProductRecipe: (id: string, recipe: Record<string, number>) =>
    fetchJSON<Product>(`/api/products/${id}/recipe`, {
      method: "PATCH",
      body: JSON.stringify({ recipe }),
    }),
  listOrders: () => fetchJSON<Order[]>("/api/orders"),
};
