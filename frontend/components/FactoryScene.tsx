// FactoryScene.tsx — Canvas R3F del Gemelo Digital.
//
// Renderiza las estaciones en sus coordenadas fijas y reproduce los lotes
// (SoleBatch) recorriendo la línea cronológicamente. Un reloj virtual compartido
// avanza con useFrame escalado por `timeScale`; al alcanzar `duration` se reinicia.

import { useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { OrbitControls, Grid } from "@react-three/drei";
import { StationConfig } from "../lib/api";
import { STATIONS } from "../lib/stations";
import { Keyframe, SimEvent } from "../lib/useSimulationEvents";
import { MaterialTank } from "./MaterialTank";
import { SoleBatch, VirtualClock } from "./SoleBatch";
import { Workstation } from "./Workstation";

// Avanza el reloj virtual dentro del Canvas (requiere estar bajo <Canvas/>).
function ClockDriver({
  clock,
  duration,
  timeScale,
  playing,
}: {
  clock: VirtualClock;
  duration: number;
  timeScale: number;
  playing: boolean;
}) {
  useFrame((_, delta) => {
    if (!playing || duration <= 0) return;
    clock.t = (clock.t + delta * timeScale) % duration;
  });
  return null;
}

export function FactoryScene({
  keyframesByEntity,
  entities,
  duration,
  timeScale = 30,
  playing = true,
  clock: externalClock,
  stations = [],
  events = [],
  initialInventory = {},
}: {
  keyframesByEntity: Record<string, Keyframe[]>;
  entities: string[];
  duration: number;
  timeScale?: number;
  playing?: boolean;
  clock?: VirtualClock;
  stations?: StationConfig[];
  events?: SimEvent[];
  initialInventory?: Record<string, number>;
}) {
  // Reloj mutable compartido por todos los lotes (evita re-renders por frame)
  const ownClock = useRef<VirtualClock>({ t: 0 }).current;
  const clock = externalClock ?? ownClock;
  const center = useMemo<[number, number, number]>(() => [12, 0, 0], []);
  const capacityByName: Record<string, number> = {};
  for (const s of stations) capacityByName[s.name] = s.capacity;

  const materials = Object.keys(initialInventory);
  const mixerPos = STATIONS[0].pos; // Mezclado: punto de consumo de materia prima

  return (
    <Canvas shadows camera={{ position: [12, 14, 22], fov: 50 }}>
      <color attach="background" args={["#0f172a"]} />
      <ambientLight intensity={0.5} />
      <directionalLight position={[15, 20, 10]} intensity={1.1} castShadow />

      {/* Piso */}
      <Grid
        position={[12, -0.01, 0]}
        args={[60, 30]}
        cellColor="#1e293b"
        sectionColor="#334155"
        infiniteGrid
        fadeDistance={60}
      />

      {/* Estaciones */}
      {STATIONS.map((s) => (
        <Workstation
          key={s.code}
          name={s.name}
          pos={s.pos}
          code={s.code}
          capacity={capacityByName[s.name] ?? 1}
        />
      ))}

      {/* Tanques de materia prima junto a Mezclado */}
      {materials.map((mat, i) => (
        <MaterialTank
          key={mat}
          pos={[mixerPos[0] - 1.5, 0, mixerPos[2] + 2 + i * 1.4]}
          material={mat}
          initialLevel={initialInventory[mat] ?? 0}
          events={events}
          clock={clock}
        />
      ))}

      {/* Lotes en movimiento */}
      {entities.map((id) => (
        <SoleBatch key={id} label={id} frames={keyframesByEntity[id]} clock={clock} />
      ))}

      <ClockDriver clock={clock} duration={duration} timeScale={timeScale} playing={playing} />
      <OrbitControls target={center} />
    </Canvas>
  );
}
