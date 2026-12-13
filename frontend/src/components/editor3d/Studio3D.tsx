import React, { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls, PerspectiveCamera, OrthographicCamera, Sky } from "@react-three/drei";
import { useTranslation } from "react-i18next";
import * as THREE from "three";
import { useProjectStore } from "../../store/useProjectStore";
import { BuildingMesh3D } from "./BuildingMesh3D";

const WalkthroughController: React.FC<{ enabled: boolean }> = ({ enabled }) => {
  const { camera } = useThree();
  const { model, activeFloorLevel } = useProjectStore();
  const keys = useRef<Record<string, boolean>>({});

  useEffect(() => {
    const down = (e: KeyboardEvent) => { keys.current[e.code] = true; };
    const up = (e: KeyboardEvent) => { keys.current[e.code] = false; };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
    };
  }, []);

  useFrame((_, delta) => {
    if (!enabled || !model) return;
    const speed = 4.5 * delta;
    const forward = new THREE.Vector3();
    camera.getWorldDirection(forward);
    forward.y = 0;
    forward.normalize();
    const right = new THREE.Vector3().crossVectors(forward, new THREE.Vector3(0, 1, 0)).normalize();

    const move = new THREE.Vector3();
    if (keys.current["KeyW"] || keys.current["ArrowUp"]) move.add(forward);
    if (keys.current["KeyS"] || keys.current["ArrowDown"]) move.sub(forward);
    if (keys.current["KeyD"] || keys.current["ArrowRight"]) move.add(right);
    if (keys.current["KeyA"] || keys.current["ArrowLeft"]) move.sub(right);

    if (move.lengthSq() > 0) {
      move.normalize().multiplyScalar(speed);
      const nextPos = camera.position.clone().add(move);

      // Simple wall collision check
      const fl = model.building.floors.find((f) => f.level === activeFloorLevel) || model.building.floors[0];
      let blocked = false;
      for (const w of fl.walls) {
        const a = new THREE.Vector2(w.start.x / 1000, w.start.y / 1000);
        const b = new THREE.Vector2(w.end.x / 1000, w.end.y / 1000);
        const p = new THREE.Vector2(nextPos.x, nextPos.z);
        const ab = b.clone().sub(a);
        const lenSq = ab.lengthSq();
        if (lenSq > 0.01) {
          const t = Math.max(0, Math.min(1, p.clone().sub(a).dot(ab) / lenSq));
          const proj = a.clone().add(ab.multiplyScalar(t));
          if (p.distanceTo(proj) < 0.35) {
            blocked = true;
            break;
          }
        }
      }
      if (!blocked) {
        camera.position.copy(nextPos);
      }
    }
  });

  return null;
};

const CameraBridge: React.FC<{ cameraRef: React.MutableRefObject<THREE.Camera | null> }> = ({ cameraRef }) => {
  const { camera } = useThree();
  useEffect(() => {
    cameraRef.current = camera;
  }, [camera, cameraRef]);
  return null;
};

export const Studio3D: React.FC = () => {
  const { t } = useTranslation();
  const containerRef = useRef<HTMLDivElement>(null);
  const cameraRef = useRef<THREE.Camera | null>(null);
  const [transformMode, setTransformMode] = useState<"translate" | "rotate" | "scale">("translate");
  const [isTransforming, setIsTransforming] = useState(false);

  const {
    model,
    activeFloorLevel,
    selectedId,
    selectedType,
    studio3dMode,
    studio3dLighting,
    studio3dShowRoof,
    studio3dIsolateFloor,
    studio3dSectionCutY,
    studio3dOrtho,
    draggingCatalogItem,
    setDraggingCatalogItem,
    addFurnitureFromCatalog,
    updateFurniture,
    setStudio3dOptions,
  } = useProjectStore();

  const clipPlane = useMemo(() => {
    if (studio3dSectionCutY === null) return null;
    return new THREE.Plane(new THREE.Vector3(0, -1, 0), studio3dSectionCutY);
  }, [studio3dSectionCutY]);

  if (!model) return null;

  const isDay = studio3dLighting === "day";

  const handleDrop3D = (e: React.DragEvent) => {
    e.preventDefault();
    if (!draggingCatalogItem) return;
    const fl = model.building.floors.find((f) => f.level === activeFloorLevel) || model.building.floors[0];
    const baseY = (fl?.elevation_mm ?? 450) / 1000;

    if (containerRef.current && cameraRef.current) {
      const rect = containerRef.current.getBoundingClientRect();
      const ndc = new THREE.Vector2(
        ((e.clientX - rect.left) / rect.width) * 2 - 1,
        -((e.clientY - rect.top) / rect.height) * 2 + 1
      );
      const raycaster = new THREE.Raycaster();
      raycaster.setFromCamera(ndc, cameraRef.current);
      const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -baseY);
      const hit = new THREE.Vector3();
      if (raycaster.ray.intersectPlane(plane, hit)) {
        addFurnitureFromCatalog(draggingCatalogItem, {
          x: Math.round(hit.x * 1000),
          y: Math.round(hit.z * 1000),
        });
        setDraggingCatalogItem(null);
        return;
      }
    }

    const xs = model.plot.boundary_mm.map((p) => p.x);
    const ys = model.plot.boundary_mm.map((p) => p.y);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    addFurnitureFromCatalog(draggingCatalogItem, { x: cx, y: cy });
    setDraggingCatalogItem(null);
  };

  const camPos: [number, number, number] =
    studio3dMode === "interior"
      ? [6, 2.2, 10]
      : studio3dMode === "walkthrough"
      ? [5, 1.65, 9]
      : studio3dMode === "exterior"
      ? [18, 10, 22]
      : [14, 16, 18];

  return (
    <div
      ref={containerRef}
      onDragOver={(e) => e.preventDefault()}
      onDrop={handleDrop3D}
      className="relative w-full h-full bg-slate-950"
    >
      {/* 3D Studio Control Bar */}
      <div className="absolute top-3 left-3 z-10 flex flex-wrap items-center gap-1.5 bg-slate-900/85 backdrop-blur text-slate-100 px-2.5 py-1.5 rounded-lg border border-slate-700 text-xs">
        {(["dollhouse", "exterior", "interior", "walkthrough"] as const).map((mode) => (
          <button
            key={mode}
            onClick={() => setStudio3dOptions({ studio3dMode: mode })}
            className={`px-2 py-1 rounded ${studio3dMode === mode ? "bg-teal-600 text-white" : "hover:bg-slate-800"}`}
          >
            {t(`studio3d.${mode}`)}
          </button>
        ))}
        <span className="text-slate-600">|</span>
        <button
          onClick={() => setStudio3dOptions({ studio3dLighting: isDay ? "night" : "day" })}
          className="px-2 py-1 rounded hover:bg-slate-800"
        >
          {isDay ? `☀ ${t("studio3d.day")}` : `🌙 ${t("studio3d.night")}`}
        </button>
        <button
          onClick={() => setStudio3dOptions({ studio3dShowRoof: !studio3dShowRoof })}
          className={`px-2 py-1 rounded ${studio3dShowRoof ? "bg-teal-600" : "hover:bg-slate-800"}`}
        >
          {t("studio3d.roof")}
        </button>
        <button
          onClick={() => setStudio3dOptions({ studio3dIsolateFloor: !studio3dIsolateFloor })}
          className={`px-2 py-1 rounded ${studio3dIsolateFloor ? "bg-teal-600" : "hover:bg-slate-800"}`}
        >
          {t("studio3d.isolateFloor")}
        </button>
        <button
          onClick={() => setStudio3dOptions({ studio3dSectionCutY: studio3dSectionCutY === null ? 2.2 : null })}
          className={`px-2 py-1 rounded ${studio3dSectionCutY !== null ? "bg-teal-600" : "hover:bg-slate-800"}`}
        >
          {t("studio3d.sectionCut")}
        </button>
        <button
          onClick={() => setStudio3dOptions({ studio3dOrtho: !studio3dOrtho })}
          className={`px-2 py-1 rounded ${studio3dOrtho ? "bg-teal-600" : "hover:bg-slate-800"}`}
        >
          {studio3dOrtho ? t("studio3d.ortho") : t("studio3d.perspective")}
        </button>
        {selectedType === "furniture" && selectedId && (() => {
          const fl = model.building.floors.find((f) => f.level === activeFloorLevel) || model.building.floors[0];
          const selFurn = fl?.furniture.find((x) => x.id === selectedId);
          return (
            <>
              <span className="text-slate-600">|</span>
              {(["translate", "rotate", "scale"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => setTransformMode(m)}
                  className={`px-2 py-1 rounded capitalize ${transformMode === m ? "bg-amber-600 text-white" : "hover:bg-slate-800"}`}
                >
                  {m === "translate" ? "Move" : m === "scale" ? "Resize" : "Rotate"}
                </button>
              ))}
              {selFurn && (
                <button
                  onClick={() => updateFurniture(selFurn.id, { rotation_deg: (selFurn.rotation_deg + 45) % 360 })}
                  className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-teal-300"
                  title="Rotate +45°"
                >
                  ↻ 45° ({selFurn.rotation_deg}°)
                </button>
              )}
            </>
          );
        })()}
      </div>

      <Canvas shadows gl={{ localClippingEnabled: true }}>
        <CameraBridge cameraRef={cameraRef} />
        {studio3dOrtho ? (
          <OrthographicCamera makeDefault position={[15, 20, 15]} zoom={30} />
        ) : (
          <PerspectiveCamera makeDefault position={camPos} fov={50} />
        )}

        <color attach="background" args={[isDay ? "#e0f2fe" : "#020617"]} />
        {isDay && <Sky sunPosition={[100, 40, 80]} />}
        <ambientLight intensity={isDay ? 0.55 : 0.2} />
        <directionalLight
          position={[15, 25, 15]}
          intensity={isDay ? 1.3 : 0.35}
          castShadow
          shadow-mapSize={[2048, 2048]}
        />
        {!isDay && <pointLight position={[6, 2.8, 6]} intensity={1.5} color="#fde68a" />}

        <BuildingMesh3D
          model={model}
          clipPlane={clipPlane}
          transformMode={transformMode}
          onTransformActiveChange={setIsTransforming}
        />
        <OrbitControls enabled={!isTransforming} target={[6, 1.5, 8]} maxPolarAngle={Math.PI / 2 - 0.02} />
        <WalkthroughController enabled={studio3dMode === "walkthrough"} />
      </Canvas>
    </div>
  );
};
