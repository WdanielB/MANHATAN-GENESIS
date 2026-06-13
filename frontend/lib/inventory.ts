// inventory.ts — Cálculo de inventario restante a partir del Event Log.
//
// El motor SimPy emite un evento CONSUME por cada material consumido
// (payload: {material, qty_kg}). El nivel restante en el instante `t` es el
// inicial menos lo consumido hasta ese momento — lo usan tanto el HUD como
// los tanques 3D.

import { SimEvent } from "./useSimulationEvents";

export function remainingInventory(
  events: SimEvent[],
  t: number,
  initial: Record<string, number>
): Record<string, number> {
  const consumed: Record<string, number> = {};
  for (const ev of events) {
    if (ev.sim_timestamp > t || ev.event_type !== "CONSUME" || !ev.payload) continue;
    const mat = ev.payload.material as string;
    const qty = (ev.payload.qty_kg as number) ?? 0;
    consumed[mat] = (consumed[mat] ?? 0) + qty;
  }
  const out: Record<string, number> = {};
  for (const mat of Object.keys(initial)) {
    out[mat] = Math.max(0, (initial[mat] ?? 0) - (consumed[mat] ?? 0));
  }
  return out;
}

// Color por tipo de materia prima (tanques 3D y HUD)
export const MATERIAL_COLORS: Record<string, string> = {
  rubber: "#3f3f46",
  EVA: "#60a5fa",
  polyurethane: "#fbbf24",
  TPR: "#34d399",
};
