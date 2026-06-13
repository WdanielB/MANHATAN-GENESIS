// MaterialTank.tsx — Tanque/silo de materia prima con nivel de llenado animado.
//
// La altura del líquido/granulado interno se actualiza cada frame a partir
// del Event Log (eventos CONSUME) comparado contra el nivel inicial cargado
// desde Supabase, sin pasar por el estado de React (evita re-renders).

import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { Text } from "@react-three/drei";
import { Vec3 } from "../lib/stations";
import { SimEvent } from "../lib/useSimulationEvents";
import { remainingInventory, MATERIAL_COLORS } from "../lib/inventory";
import { VirtualClock } from "./SoleBatch";

const TANK_HEIGHT = 2.2;
const TANK_RADIUS = 0.5;

export function MaterialTank({
  pos,
  material,
  initialLevel,
  events,
  clock,
}: {
  pos: Vec3;
  material: string;
  initialLevel: number;
  events: SimEvent[];
  clock: VirtualClock;
}) {
  const fillRef = useRef<THREE.Mesh>(null);

  useFrame(() => {
    if (!fillRef.current || initialLevel <= 0) return;
    const remaining = remainingInventory(events, clock.t, { [material]: initialLevel })[material];
    const frac = Math.max(0.02, Math.min(1, remaining / initialLevel));
    fillRef.current.scale.y = frac;
    fillRef.current.position.y = (TANK_HEIGHT * frac) / 2;
  });

  return (
    <group position={pos}>
      {/* Carcasa del tanque (translúcida) */}
      <mesh position={[0, TANK_HEIGHT / 2, 0]}>
        <cylinderGeometry args={[TANK_RADIUS, TANK_RADIUS, TANK_HEIGHT, 20, 1, true]} />
        <meshStandardMaterial
          color="#94a3b8"
          transparent
          opacity={0.18}
          side={THREE.DoubleSide}
        />
      </mesh>
      {/* Contenido (escala animada según nivel restante) */}
      <mesh ref={fillRef} position={[0, TANK_HEIGHT / 2, 0]}>
        <cylinderGeometry args={[TANK_RADIUS * 0.92, TANK_RADIUS * 0.92, TANK_HEIGHT, 20]} />
        <meshStandardMaterial color={MATERIAL_COLORS[material] ?? "#64748b"} />
      </mesh>
      {/* Base */}
      <mesh position={[0, 0.05, 0]}>
        <cylinderGeometry args={[TANK_RADIUS * 1.1, TANK_RADIUS * 1.2, 0.1, 20]} />
        <meshStandardMaterial color="#1e293b" />
      </mesh>
      <Text position={[0, TANK_HEIGHT + 0.35, 0]} fontSize={0.32} color="#e2e8f0" anchorX="center">
        {material}
      </Text>
    </group>
  );
}
