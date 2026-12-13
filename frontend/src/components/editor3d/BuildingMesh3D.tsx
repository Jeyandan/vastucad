import React, { useRef } from "react";
import * as THREE from "three";
import { TransformControls, Html } from "@react-three/drei";
import { useTranslation } from "react-i18next";
import { BuildingModel, Floor, FurnitureObject, Wall } from "../../types/geometry";
import { useProjectStore } from "../../store/useProjectStore";
import { ProceduralFurnitureMesh } from "./ProceduralModels";
import { polygonAreaSqm } from "../../lib/units";

interface Props {
  model: BuildingModel;
  clipPlane: THREE.Plane | null;
  transformMode?: "translate" | "rotate" | "scale";
  onTransformActiveChange?: (active: boolean) => void;
}

const WallWithOpenings3D: React.FC<{
  wall: Wall;
  floor: Floor;
  baseY: number;
  clipPlane: THREE.Plane | null;
  isSelected: boolean;
  isViolating: boolean;
  onSelect: () => void;
}> = ({ wall, floor, baseY, clipPlane, isSelected, isViolating, onSelect }) => {
  const dx = (wall.end.x - wall.start.x) / 1000;
  const dz = (wall.end.y - wall.start.y) / 1000;
  const len = Math.hypot(dx, dz);
  if (len < 0.05) return null;

  const thick = wall.thickness_mm / 1000;
  const wallH = wall.height_mm / 1000;
  const ang = Math.atan2(dz, dx);
  const ux = dx / len;
  const uz = dz / len;

  const doors = floor.doors.filter((d) => d.wall_id === wall.id);
  const windows = floor.windows.filter((w) => w.wall_id === wall.id);

  // Build horizontal segments along wall [startM, endM]
  type Opening = { start: number; end: number; sill: number; top: number; kind: "door" | "window"; color: string };
  const openings: Opening[] = [
    ...doors.map((d) => ({
      start: Math.max(0, (d.offset_mm - d.width_mm / 2) / 1000),
      end: Math.min(len, (d.offset_mm + d.width_mm / 2) / 1000),
      sill: d.sill_mm / 1000,
      top: Math.min(wallH, (d.sill_mm + d.height_mm) / 1000),
      kind: "door" as const,
      color: d.material_color,
    })),
    ...windows.map((w) => ({
      start: Math.max(0, (w.offset_mm - w.width_mm / 2) / 1000),
      end: Math.min(len, (w.offset_mm + w.width_mm / 2) / 1000),
      sill: w.sill_mm / 1000,
      top: Math.min(wallH, (w.sill_mm + w.height_mm) / 1000),
      kind: "window" as const,
      color: w.frame_color,
    })),
  ].sort((a, b) => a.start - b.start);

  const wallColor = isViolating ? "#ef4444" : isSelected ? "#14b8a6" : wall.color || "#f1f5f9";
  const clippingPlanes = clipPlane ? [clipPlane] : [];

  const solidSegments: { s: number; e: number }[] = [];
  let cursor = 0;
  for (const op of openings) {
    if (op.start > cursor + 0.01) solidSegments.push({ s: cursor, e: op.start });
    cursor = Math.max(cursor, op.end);
  }
  if (cursor < len - 0.01) solidSegments.push({ s: cursor, e: len });

  return (
    <group
      position={[wall.start.x / 1000, baseY, wall.start.y / 1000]}
      rotation={[0, -ang, 0]}
      onClick={(e) => {
        e.stopPropagation();
        onSelect();
      }}
    >
      {/* Full-height wall piers */}
      {solidSegments.map((seg, idx) => {
        const sw = seg.e - seg.s;
        return (
          <mesh key={`seg_${idx}`} position={[(seg.s + seg.e) / 2, wallH / 2, 0]} castShadow receiveShadow>
            <boxGeometry args={[sw, wallH, thick]} />
            <meshStandardMaterial color={wallColor} roughness={0.85} clippingPlanes={clippingPlanes} />
          </mesh>
        );
      })}

      {/* Openings: Lintel header, Sill, and Door/Window leaf */}
      {openings.map((op, idx) => {
        const ow = op.end - op.start;
        if (ow <= 0.05) return null;
        const cx = (op.start + op.end) / 2;
        const lintelH = wallH - op.top;
        return (
          <group key={`op_${idx}`}>
            {lintelH > 0.02 && (
              <mesh position={[cx, op.top + lintelH / 2, 0]} castShadow receiveShadow>
                <boxGeometry args={[ow, lintelH, thick]} />
                <meshStandardMaterial color={wallColor} roughness={0.85} clippingPlanes={clippingPlanes} />
              </mesh>
            )}
            {op.sill > 0.02 && (
              <mesh position={[cx, op.sill / 2, 0]} castShadow receiveShadow>
                <boxGeometry args={[ow, op.sill, thick]} />
                <meshStandardMaterial color={wallColor} roughness={0.85} clippingPlanes={clippingPlanes} />
              </mesh>
            )}
            {op.kind === "window" ? (
              <mesh position={[cx, (op.sill + op.top) / 2, 0]}>
                <boxGeometry args={[ow - 0.06, op.top - op.sill - 0.06, 0.03]} />
                <meshPhysicalMaterial
                  color="#bae6fd"
                  transparent
                  opacity={0.45}
                  roughness={0.1}
                  metalness={0.1}
                  clippingPlanes={clippingPlanes}
                />
              </mesh>
            ) : (
              <mesh position={[cx, (op.sill + op.top) / 2, 0]} castShadow>
                <boxGeometry args={[ow - 0.04, op.top - op.sill - 0.02, 0.045]} />
                <meshStandardMaterial color={op.color} roughness={0.6} clippingPlanes={clippingPlanes} />
              </mesh>
            )}
          </group>
        );
      })}
    </group>
  );
};

const SelectableFurniture3D: React.FC<{
  f: FurnitureObject;
  baseY: number;
  isSelected: boolean;
  transformMode: "translate" | "rotate" | "scale";
  onSelect: () => void;
  onTransformActiveChange?: (active: boolean) => void;
  onUpdate: (patch: Partial<FurnitureObject>) => void;
}> = ({ f, baseY, isSelected, transformMode, onSelect, onTransformActiveChange, onUpdate }) => {
  const groupRef = useRef<THREE.Group>(null!);
  const pos: [number, number, number] = [
    f.position_mm.x / 1000,
    baseY + 0.03 + f.elevation_mm / 1000,
    f.position_mm.y / 1000,
  ];
  const rot: [number, number, number] = [0, -(f.rotation_deg * Math.PI) / 180, 0];

  const mesh = (
    <group ref={groupRef} position={pos} rotation={rot}>
      <ProceduralFurnitureMesh item={f} isSelected={isSelected} onSelect={onSelect} />
    </group>
  );

  if (isSelected && !f.locked) {
    return (
      <>
        {mesh}
        <TransformControls
          object={groupRef}
          mode={transformMode}
          onMouseDown={() => onTransformActiveChange?.(true)}
          onMouseUp={() => {
            onTransformActiveChange?.(false);
            const obj = groupRef.current;
            if (!obj) return;
            if (transformMode === "translate") {
              onUpdate({
                position_mm: {
                  x: Math.round(obj.position.x * 1000),
                  y: Math.round(obj.position.z * 1000),
                },
              });
            } else if (transformMode === "rotate") {
              onUpdate({
                rotation_deg: Math.round(((-obj.rotation.y * 180) / Math.PI) % 360),
              });
            } else if (transformMode === "scale") {
              onUpdate({
                width_mm: Math.max(300, Math.round(f.width_mm * obj.scale.x)),
                depth_mm: Math.max(300, Math.round(f.depth_mm * obj.scale.z)),
                height_mm: Math.max(200, Math.round(f.height_mm * obj.scale.y)),
              });
              obj.scale.set(1, 1, 1);
            }
          }}
        />
      </>
    );
  }
  return mesh;
};

export const BuildingMesh3D: React.FC<Props> = ({
  model,
  clipPlane,
  transformMode = "translate",
  onTransformActiveChange,
}) => {
  const { i18n } = useTranslation();
  const {
    activeFloorLevel,
    activeTool,
    studio3dIsolateFloor,
    studio3dShowRoof,
    selectedId,
    selectedType,
    highlightedIds,
    setSelection,
    eraseObject,
    updateFurniture,
  } = useProjectStore();

  const floorsToRender = studio3dIsolateFloor
    ? model.building.floors.filter((f) => f.level === activeFloorLevel)
    : model.building.floors;

  const plotXs = model.plot.boundary_mm.map((p) => p.x / 1000);
  const plotZs = model.plot.boundary_mm.map((p) => p.y / 1000);
  const pMinX = Math.min(...plotXs, 0);
  const pMaxX = Math.max(...plotXs, 12);
  const pMinZ = Math.min(...plotZs, 0);
  const pMaxZ = Math.max(...plotZs, 18);
  const plotW = pMaxX - pMinX;
  const plotD = pMaxZ - pMinZ;

  return (
    <group>
      {/* Ground / Plot Plane */}
      <mesh
        position={[(pMinX + pMaxX) / 2, -0.02, (pMinZ + pMaxZ) / 2]}
        rotation={[-Math.PI / 2, 0, 0]}
        receiveShadow
      >
        <planeGeometry args={[plotW + 8, plotD + 8]} />
        <meshStandardMaterial color="#cbd5e1" roughness={0.95} />
      </mesh>
      <mesh
        position={[(pMinX + pMaxX) / 2, 0.005, (pMinZ + pMaxZ) / 2]}
        rotation={[-Math.PI / 2, 0, 0]}
        receiveShadow
      >
        <planeGeometry args={[plotW, plotD]} />
        <meshStandardMaterial color="#dcfce7" roughness={0.9} />
      </mesh>

      {floorsToRender.map((fl) => {
        const baseY = fl.elevation_mm / 1000;
        return (
          <group key={fl.id}>
            {/* Room Floors & 3D Labels */}
            {fl.rooms.map((r) => {
              if (r.polygon_mm.length < 3) return null;
              const xs = r.polygon_mm.map((p) => p.x / 1000);
              const zs = r.polygon_mm.map((p) => p.y / 1000);
              const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
              const cz = (Math.min(...zs) + Math.max(...zs)) / 2;
              const rw = Math.max(...xs) - Math.min(...xs);
              const rd = Math.max(...zs) - Math.min(...zs);
              const label = i18n.language === "ta" && r.name_ta ? r.name_ta : r.name;
              const areaSqm = polygonAreaSqm(r.polygon_mm);

              return (
                <group key={r.id}>
                  <mesh
                    position={[cx, baseY + 0.01, cz]}
                    receiveShadow
                    onClick={(e) => {
                      e.stopPropagation();
                      if (activeTool === "eraser") eraseObject(r.id, "room");
                      else setSelection(r.id, "room");
                    }}
                  >
                    <boxGeometry args={[rw, 0.03, rd]} />
                    <meshStandardMaterial color={r.floor_color || "#e2e8f0"} roughness={0.75} />
                  </mesh>
                  <Html center position={[cx, baseY + 0.14, cz]} style={{ pointerEvents: "none" }}>
                    <div className="px-2 py-0.5 rounded bg-slate-900/75 text-white text-[10px] font-medium whitespace-nowrap shadow border border-white/15">
                      {label} ({areaSqm.toFixed(1)} m²)
                    </div>
                  </Html>
                </group>
              );
            })}

            {/* Walls with real door & window openings */}
            {fl.walls.map((w) => (
              <WallWithOpenings3D
                key={w.id}
                wall={w}
                floor={fl}
                baseY={baseY}
                clipPlane={clipPlane}
                isSelected={selectedId === w.id}
                isViolating={highlightedIds.includes(w.id)}
                onSelect={() => {
                  if (activeTool === "eraser") eraseObject(w.id, "wall");
                  else setSelection(w.id, "wall");
                }}
              />
            ))}

            {/* Columns */}
            {fl.columns.map((c) => (
              <mesh
                key={c.id}
                position={[c.position.x / 1000, baseY + (c.height_mm / 1000) / 2, c.position.y / 1000]}
                castShadow
                receiveShadow
              >
                <boxGeometry args={[c.width_mm / 1000, c.height_mm / 1000, c.depth_mm / 1000]} />
                <meshStandardMaterial color="#94a3b8" roughness={0.7} />
              </mesh>
            ))}

            {/* Staircases */}
            {fl.stairs.map((st) => {
              const steps = 12;
              const sw = st.width_mm / 1000;
              const sl = st.length_mm / 1000;
              const stepH = (fl.floor_to_floor_height_mm / 1000) / steps;
              const stepD = sl / steps;
              return (
                <group
                  key={st.id}
                  position={[st.position.x / 1000 + sw / 2, baseY, st.position.y / 1000]}
                  rotation={[0, -(st.rotation_deg * Math.PI) / 180, 0]}
                >
                  {Array.from({ length: steps }).map((_, i) => (
                    <mesh key={i} position={[0, stepH * (i + 0.5), stepD * (i + 0.5)]} castShadow receiveShadow>
                      <boxGeometry args={[sw, stepH, stepD]} />
                      <meshStandardMaterial color="#6366f1" roughness={0.6} />
                    </mesh>
                  ))}
                </group>
              );
            })}

            {/* Furniture & Appliances */}
            {fl.furniture.map((f) => (
              <SelectableFurniture3D
                key={f.id}
                f={f}
                baseY={baseY}
                isSelected={selectedId === f.id && selectedType === "furniture"}
                transformMode={transformMode}
                onSelect={() => {
                  if (activeTool === "eraser") eraseObject(f.id, "furniture");
                  else setSelection(f.id, "furniture");
                }}
                onTransformActiveChange={onTransformActiveChange}
                onUpdate={(patch) => updateFurniture(f.id, patch)}
              />
            ))}
          </group>
        );
      })}

      {/* Roof */}
      {studio3dShowRoof && model.building.roof && model.building.roof.polygon_mm.length >= 3 && (() => {
        const topFloor = model.building.floors[model.building.floors.length - 1];
        const roofY = (topFloor.elevation_mm + topFloor.floor_to_floor_height_mm) / 1000;
        const xs = model.building.roof.polygon_mm.map((p) => p.x / 1000);
        const zs = model.building.roof.polygon_mm.map((p) => p.y / 1000);
        const rw = Math.max(...xs) - Math.min(...xs);
        const rd = Math.max(...zs) - Math.min(...zs);
        return (
          <mesh position={[(Math.min(...xs) + Math.max(...xs)) / 2, roofY + 0.08, (Math.min(...zs) + Math.max(...zs)) / 2]} castShadow receiveShadow>
            <boxGeometry args={[rw + 0.4, 0.16, rd + 0.4]} />
            <meshStandardMaterial color={model.building.roof.material_color || "#94a3b8"} roughness={0.8} />
          </mesh>
        );
      })()}
    </group>
  );
};
