// Workstation.tsx — Representación 3D de una estación de la planta de suelas.
//
// Cada estación tiene una geometría propia que evoca su función real
// (mezcladora, prensa de inyección, desbarbadora, mesa de control de calidad
// con monitor, línea de empaque) y muestra `capacity` operarios alrededor.

import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import { Text } from "@react-three/drei";
import * as THREE from "three";
import { Vec3 } from "../lib/stations";
import { Operator } from "./Operator";

function Base() {
  return (
    <mesh position={[0, 0.5, 0]} receiveShadow castShadow>
      <boxGeometry args={[2.2, 1, 2.2]} />
      <meshStandardMaterial color="#1e293b" metalness={0.4} roughness={0.6} />
    </mesh>
  );
}

// MIX-01 — Mezclador: tambor cilíndrico giratorio sobre la base
function Mixer() {
  const drumRef = useRef<THREE.Mesh>(null);
  useFrame((_, delta) => {
    if (drumRef.current) drumRef.current.rotation.z += delta * 0.6;
  });
  return (
    <group>
      <Base />
      <mesh ref={drumRef} position={[0, 1.5, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.75, 0.75, 1.6, 16]} />
        <meshStandardMaterial color="#475569" metalness={0.6} roughness={0.4} />
      </mesh>
      <mesh position={[0, 1.5, 0]} rotation={[0, 0, Math.PI / 2]}>
        <torusGeometry args={[0.75, 0.06, 8, 24]} />
        <meshStandardMaterial color="#f59e0b" />
      </mesh>
    </group>
  );
}

// INJ-01 — Inyectora: prensa con dos placas y columnas guía
function InjectionPress() {
  const plateRef = useRef<THREE.Mesh>(null);
  useFrame(({ clock }) => {
    if (plateRef.current) {
      plateRef.current.position.y = 1.95 + Math.sin(clock.elapsedTime * 1.5) * 0.12;
    }
  });
  return (
    <group>
      <Base />
      {/* Columnas guía */}
      {[-0.8, 0.8].map((x) => (
        <mesh key={x} position={[x, 1.6, 0.8]} castShadow>
          <cylinderGeometry args={[0.08, 0.08, 1.6, 12]} />
          <meshStandardMaterial color="#64748b" metalness={0.7} roughness={0.3} />
        </mesh>
      ))}
      {/* Placa fija */}
      <mesh position={[0, 1.1, 0]} castShadow>
        <boxGeometry args={[1.8, 0.2, 1.8]} />
        <meshStandardMaterial color="#0ea5e9" metalness={0.5} roughness={0.4} />
      </mesh>
      {/* Placa móvil (pistón) */}
      <mesh ref={plateRef} position={[0, 1.95, 0]} castShadow>
        <boxGeometry args={[1.8, 0.2, 1.8]} />
        <meshStandardMaterial color="#0284c7" metalness={0.5} roughness={0.4} />
      </mesh>
    </group>
  );
}

// DEB-01 — Desbarbado: disco/muela giratoria sobre la mesa
function Deburring() {
  const wheelRef = useRef<THREE.Mesh>(null);
  useFrame((_, delta) => {
    if (wheelRef.current) wheelRef.current.rotation.y += delta * 8;
  });
  return (
    <group>
      <Base />
      <mesh position={[-0.5, 1.3, 0]} castShadow>
        <cylinderGeometry args={[0.06, 0.06, 0.8, 8]} />
        <meshStandardMaterial color="#64748b" />
      </mesh>
      <mesh ref={wheelRef} position={[-0.5, 1.7, 0]} rotation={[Math.PI / 2, 0, 0]} castShadow>
        <cylinderGeometry args={[0.45, 0.45, 0.12, 24]} />
        <meshStandardMaterial color="#94a3b8" metalness={0.3} roughness={0.8} />
      </mesh>
      <mesh position={[0.5, 1.15, 0]} castShadow>
        <boxGeometry args={[0.9, 0.1, 1.4]} />
        <meshStandardMaterial color="#334155" />
      </mesh>
    </group>
  );
}

// QC-01 — Control de calidad: mesa con monitor estilo dashboard
function QualityControl() {
  const screenRef = useRef<THREE.MeshStandardMaterial>(null);
  useFrame(({ clock }) => {
    if (screenRef.current) {
      screenRef.current.emissiveIntensity = 0.6 + Math.sin(clock.elapsedTime * 2) * 0.2;
    }
  });
  return (
    <group>
      <Base />
      {/* Mástil */}
      <mesh position={[0, 1.6, -0.5]} castShadow>
        <boxGeometry args={[0.1, 1.2, 0.1]} />
        <meshStandardMaterial color="#334155" />
      </mesh>
      {/* Pantalla */}
      <mesh position={[0, 2.2, -0.45]} castShadow>
        <boxGeometry args={[1.3, 0.8, 0.06]} />
        <meshStandardMaterial
          ref={screenRef}
          color="#0f172a"
          emissive="#22d3ee"
          emissiveIntensity={0.6}
        />
      </mesh>
      <Text position={[0, 2.2, -0.41]} fontSize={0.16} color="#bae6fd" anchorX="center">
        QC · OK
      </Text>
    </group>
  );
}

// PACK-01 — Empaque: cinta transportadora con cajas apiladas
function Packing() {
  return (
    <group>
      <Base />
      <mesh position={[0, 1.12, 0]} castShadow>
        <boxGeometry args={[2.0, 0.15, 0.8]} />
        <meshStandardMaterial color="#334155" metalness={0.5} roughness={0.5} />
      </mesh>
      {[-0.5, 0.1, 0.6].map((x, i) => (
        <mesh key={x} position={[x, 1.35 + i * 0.001, 0.1 * (i % 2 === 0 ? 1 : -1)]} castShadow>
          <boxGeometry args={[0.35, 0.3, 0.35]} />
          <meshStandardMaterial color="#b45309" roughness={0.9} />
        </mesh>
      ))}
    </group>
  );
}

const MACHINES: Record<string, () => JSX.Element> = {
  "MIX-01": Mixer,
  "INJ-01": InjectionPress,
  "DEB-01": Deburring,
  "QC-01": QualityControl,
  "PACK-01": Packing,
};

export function Workstation({
  name,
  pos,
  code,
  capacity = 1,
}: {
  name: string;
  pos: Vec3;
  code?: string;
  capacity?: number;
}) {
  const Machine = (code && MACHINES[code]) || (() => (
    <group>
      <Base />
      <mesh position={[0, 1.05, 0]}>
        <boxGeometry args={[2.4, 0.1, 2.4]} />
        <meshStandardMaterial color="#334155" />
      </mesh>
    </group>
  ));

  // Operarios alineados frente a la máquina (eje Z negativo)
  const operators = Array.from({ length: Math.min(capacity, 4) }, (_, i) => {
    const n = Math.min(capacity, 4);
    const spacing = 0.9;
    const offset = (i - (n - 1) / 2) * spacing;
    return [offset, 0, -1.6] as Vec3;
  });

  return (
    <group position={pos}>
      <Machine />
      {operators.map((opPos, i) => (
        <Operator key={i} pos={opPos} />
      ))}
      <Text position={[0, 3, 0]} fontSize={0.5} color="#e2e8f0" anchorX="center" anchorY="middle">
        {name}
      </Text>
    </group>
  );
}
