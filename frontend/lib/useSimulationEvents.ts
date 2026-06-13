// useSimulationEvents.ts — Hook que consume el Event Log y arma la línea de tiempo.
//
// Hace fetch a GET /api/simulations/{runId}/events, ordena por sim_timestamp y
// construye, por cada lote (entity_id), una secuencia de KEYFRAMES
// {t, pos, eventType}. El reloj virtual de la escena interpola la posición X,Y,Z
// del lote entre keyframes para reproducir cronológicamente la corrida.

import { useEffect, useMemo, useState } from "react";
import { STATION_POS, Vec3 } from "./stations";

export interface SimEvent {
  sim_timestamp: number;
  entity_id: string;
  process_name: string;
  event_type: string;
  resource_id?: string | null;
  payload?: Record<string, unknown> | null;
}

export interface Keyframe {
  t: number;
  pos: Vec3;
  eventType: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export function useSimulationEvents(runId: string | null) {
  const [events, setEvents] = useState<SimEvent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) return;
    setLoading(true);
    setError(null);
    fetch(`${API_BASE}/api/simulations/${runId}/events`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((data: SimEvent[]) => setEvents(data))
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [runId]);

  // Keyframes por lote + duración total (segundos virtuales)
  const { keyframesByEntity, duration, entities } = useMemo(() => {
    const byEntity: Record<string, Keyframe[]> = {};
    let maxT = 0;
    for (const ev of [...events].sort((a, b) => a.sim_timestamp - b.sim_timestamp)) {
      const pos = STATION_POS[ev.process_name];
      if (!pos) continue;
      (byEntity[ev.entity_id] ??= []).push({
        t: ev.sim_timestamp,
        pos,
        eventType: ev.event_type,
      });
      if (ev.sim_timestamp > maxT) maxT = ev.sim_timestamp;
    }
    return {
      keyframesByEntity: byEntity,
      duration: maxT,
      entities: Object.keys(byEntity),
    };
  }, [events]);

  return { events, loading, error, keyframesByEntity, duration, entities };
}

// Interpola posición y color de un lote en el tiempo virtual `t`.
export function sampleKeyframes(frames: Keyframe[], t: number): {
  pos: Vec3;
  eventType: string;
} {
  if (frames.length === 0) return { pos: [0, 0, 0], eventType: "ARRIVE" };
  if (t <= frames[0].t) return { pos: frames[0].pos, eventType: frames[0].eventType };
  const last = frames[frames.length - 1];
  if (t >= last.t) return { pos: last.pos, eventType: last.eventType };

  for (let i = 0; i < frames.length - 1; i++) {
    const a = frames[i];
    const b = frames[i + 1];
    if (t >= a.t && t <= b.t) {
      const f = (t - a.t) / Math.max(b.t - a.t, 1e-6);
      const pos: Vec3 = [
        a.pos[0] + (b.pos[0] - a.pos[0]) * f,
        a.pos[1] + (b.pos[1] - a.pos[1]) * f,
        a.pos[2] + (b.pos[2] - a.pos[2]) * f,
      ];
      return { pos, eventType: b.eventType };
    }
  }
  return { pos: last.pos, eventType: last.eventType };
}
