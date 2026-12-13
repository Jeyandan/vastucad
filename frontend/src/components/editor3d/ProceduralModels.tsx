import React, { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { FurnitureObject } from "../../types/geometry";

interface ModelProps {
  item: FurnitureObject;
  isSelected: boolean;
  onSelect: () => void;
}

export const ProceduralFurnitureMesh: React.FC<ModelProps> = ({ item, isSelected, onSelect }) => {
  const fanRef = useRef<THREE.Group>(null);
  const w = item.width_mm / 1000;
  const d = item.depth_mm / 1000;
  const h = item.height_mm / 1000;

  useFrame((_, delta) => {
    if (item.catalog_id === "ceiling_fan" && item.animated && fanRef.current) {
      fanRef.current.rotation.y += delta * 6;
    }
  });

  const renderShape = () => {
    switch (item.catalog_id) {
      case "ceiling_fan":
        return (
          <group ref={fanRef}>
            <mesh position={[0, h * 0.4, 0]} castShadow>
              <cylinderGeometry args={[0.04, 0.04, h * 0.6, 12]} />
              <meshStandardMaterial color={item.secondary_color} metalness={0.6} roughness={0.3} />
            </mesh>
            <mesh position={[0, 0.05, 0]} castShadow>
              <cylinderGeometry args={[0.14, 0.14, 0.08, 16]} />
              <meshStandardMaterial color={item.color} metalness={0.4} roughness={0.4} />
            </mesh>
            {[0, 120, 240].map((deg) => (
              <mesh key={deg} rotation={[0, (deg * Math.PI) / 180, 0]} position={[0, 0.05, 0]} castShadow>
                <boxGeometry args={[w * 0.48, 0.015, 0.11]} />
                <meshStandardMaterial color={item.color} />
              </mesh>
            ))}
          </group>
        );

      case "sofa_3seat":
        return (
          <group>
            {/* Base & cushion */}
            <mesh position={[0, h * 0.28, 0]} castShadow receiveShadow>
              <boxGeometry args={[w, h * 0.45, d]} />
              <meshStandardMaterial color={item.color} roughness={0.8} />
            </mesh>
            {/* Backrest */}
            <mesh position={[0, h * 0.65, -d * 0.38]} castShadow>
              <boxGeometry args={[w, h * 0.6, d * 0.22]} />
              <meshStandardMaterial color={item.color} roughness={0.8} />
            </mesh>
            {/* Armrests */}
            <mesh position={[-w * 0.45, h * 0.5, 0]} castShadow>
              <boxGeometry args={[w * 0.1, h * 0.45, d]} />
              <meshStandardMaterial color={item.secondary_color} roughness={0.7} />
            </mesh>
            <mesh position={[w * 0.45, h * 0.5, 0]} castShadow>
              <boxGeometry args={[w * 0.1, h * 0.45, d]} />
              <meshStandardMaterial color={item.secondary_color} roughness={0.7} />
            </mesh>
          </group>
        );

      case "bed_queen":
        return (
          <group>
            <mesh position={[0, h * 0.25, 0]} castShadow receiveShadow>
              <boxGeometry args={[w, h * 0.4, d]} />
              <meshStandardMaterial color={item.color} roughness={0.6} />
            </mesh>
            <mesh position={[0, h * 0.48, 0.05]} castShadow>
              <boxGeometry args={[w * 0.94, h * 0.2, d * 0.9]} />
              <meshStandardMaterial color={item.secondary_color} roughness={0.9} />
            </mesh>
            <mesh position={[0, h * 0.65, -d * 0.46]} castShadow>
              <boxGeometry args={[w, h * 0.75, 0.08]} />
              <meshStandardMaterial color={item.color} roughness={0.6} />
            </mesh>
          </group>
        );

      case "dining_set":
        return (
          <group>
            <mesh position={[0, h - 0.04, 0]} castShadow receiveShadow>
              <boxGeometry args={[w * 0.75, 0.06, d * 0.7]} />
              <meshStandardMaterial color={item.color} roughness={0.5} />
            </mesh>
            {[
              [-w * 0.3, -d * 0.25],
              [w * 0.3, -d * 0.25],
              [-w * 0.3, d * 0.25],
              [w * 0.3, d * 0.25],
            ].map(([lx, lz], i) => (
              <mesh key={i} position={[lx, h * 0.45, lz]} castShadow>
                <cylinderGeometry args={[0.03, 0.03, h * 0.9, 8]} />
                <meshStandardMaterial color={item.secondary_color} />
              </mesh>
            ))}
          </group>
        );

      case "tree_neem":
        return (
          <group>
            <mesh position={[0, h * 0.25, 0]} castShadow>
              <cylinderGeometry args={[0.15, 0.22, h * 0.5, 10]} />
              <meshStandardMaterial color={item.secondary_color} roughness={0.9} />
            </mesh>
            <mesh position={[0, h * 0.68, 0]} castShadow>
              <dodecahedronGeometry args={[w * 0.45, 1]} />
              <meshStandardMaterial color={item.color} roughness={0.85} />
            </mesh>
          </group>
        );

      case "car_sedan":
        return (
          <group>
            <mesh position={[0, h * 0.32, 0]} castShadow>
              <boxGeometry args={[w, h * 0.45, d]} />
              <meshStandardMaterial color={item.color} metalness={0.6} roughness={0.25} />
            </mesh>
            <mesh position={[0, h * 0.68, -d * 0.05]} castShadow>
              <boxGeometry args={[w * 0.82, h * 0.38, d * 0.5]} />
              <meshStandardMaterial color="#cbd5e1" metalness={0.3} roughness={0.15} />
            </mesh>
          </group>
        );

      default:
        return (
          <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
            <boxGeometry args={[w, h, d]} />
            <meshStandardMaterial color={item.color} roughness={0.65} metalness={0.1} />
          </mesh>
        );
    }
  };

  return (
    <group
      onClick={(e) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      {renderShape()}
      {isSelected && (
        <mesh position={[0, h / 2, 0]}>
          <boxGeometry args={[w + 0.08, h + 0.08, d + 0.08]} />
          <meshBasicMaterial color="#14b8a6" wireframe />
        </mesh>
      )}
    </group>
  );
};
