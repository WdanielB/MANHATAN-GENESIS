// SoleBatch.tsx — Lote de suelas (objeto 3D animado).
//
// Usa useFrame + lerp para mover el mesh entre las coordenadas de las estaciones
// según el reloj virtual compartido (`clock.t`). El color del material refleja el
// tipo de evento activo (azul=procesando, verde=terminado, rojo=defecto...).

import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { Keyframe, sampleKeyframes } from "../lib/useSimulationEvents";
import { EVENT_COLORS } from "../lib/stations";

export interface VirtualClock {
  t: number; // segundos virtuales
}

export function SoleBatch({
  frames,
  clock,
  label,
}: {
  frames: Keyframe[];
  clock: VirtualClock;
  label: string;
}) {
  const meshRef = useRef<THREE.Mesh>(null);
  const matRef = useRef<THREE.MeshStandardMaterial>(null);
  const target = useRef(new THREE.Vector3());
  const color = useRef(new THREE.Color());

  useFrame(() => {
    if (!meshRef.current) return;
    const { pos, eventType } = sampleKeyframes(frames, clock.t);
    target.current.set(pos[0], pos[1] + 0.6, pos[2]);
    // Suavizado: lerp hacia la posición objetivo
    meshRef.current.position.lerp(target.current, 0.15);

    if (matRef.current) {
      color.current.set(EVENT_COLORS[eventType] ?? "#94a3b8");
      matRef.current.color.lerp(color.current, 0.2);
      matRef.current.emissive.copy(matRef.current.color).multiplyScalar(0.25);
    }
  });

  return (
    <mesh ref={meshRef} castShadow name={label}>
      {/* Caja achatada que evoca una suela */}
      <boxGeometry args={[0.9, 0.25, 1.4]} />
      <meshStandardMaterial ref={matRef} color="#94a3b8" />
    </mesh>
  );
}
