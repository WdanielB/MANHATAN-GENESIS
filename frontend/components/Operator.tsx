// Operator.tsx — Figura simple de un operario (cápsula + esfera) junto a una
// estación. La cantidad por estación refleja `capacity` (operarios/máquinas
// en paralelo configurados en el escenario).

import { Vec3 } from "../lib/stations";

export function Operator({ pos }: { pos: Vec3 }) {
  return (
    <group position={pos}>
      {/* Cuerpo (uniforme de trabajo) */}
      <mesh position={[0, 0.55, 0]} castShadow>
        <capsuleGeometry args={[0.18, 0.6, 4, 8]} />
        <meshStandardMaterial color="#f97316" roughness={0.7} />
      </mesh>
      {/* Cabeza */}
      <mesh position={[0, 1.05, 0]} castShadow>
        <sphereGeometry args={[0.14, 12, 12]} />
        <meshStandardMaterial color="#fcd9b8" roughness={0.6} />
      </mesh>
      {/* Casco de seguridad */}
      <mesh position={[0, 1.14, 0]} castShadow>
        <sphereGeometry args={[0.155, 12, 12, 0, Math.PI * 2, 0, Math.PI / 1.8]} />
        <meshStandardMaterial color="#facc15" roughness={0.4} />
      </mesh>
    </group>
  );
}
