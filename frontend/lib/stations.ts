// stations.ts — Coordenadas fijas de las estaciones (espejo de backend/app/config.py).
// El motor SimPy emite eventos por `process_name`; aquí mapeamos cada estación a
// su posición 3D para que React Three Fiber ubique los lotes en la planta.

export type Vec3 = [number, number, number];

export interface Station {
  name: string;
  code: string;
  pos: Vec3;
}

// Línea recta a lo largo del eje X: Mezclado -> Empaque
export const STATIONS: Station[] = [
  { name: "Mezclado", code: "MIX-01", pos: [0, 0, 0] },
  { name: "Moldeo/Inyeccion", code: "INJ-01", pos: [6, 0, 0] },
  { name: "Desbarbado", code: "DEB-01", pos: [12, 0, 0] },
  { name: "Control Calidad", code: "QC-01", pos: [18, 0, 0] },
  { name: "Empaque", code: "PACK-01", pos: [24, 0, 0] },
];

export const STATION_POS: Record<string, Vec3> = Object.fromEntries(
  STATIONS.map((s) => [s.name, s.pos])
);

// Color del lote según el tipo de evento (feedback visual del estado del proceso)
export const EVENT_COLORS: Record<string, string> = {
  ARRIVE: "#94a3b8",
  START: "#3b82f6",
  FINISH: "#22c55e",
  BLOCKED: "#f59e0b",
  DEFECT: "#ef4444",
  REWORK: "#a855f7",
};
