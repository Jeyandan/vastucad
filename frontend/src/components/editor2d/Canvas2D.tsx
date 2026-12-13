import React, { useEffect, useMemo, useRef, useState } from "react";
import { Stage, Layer, Line, Rect, Circle, Text, Group, Arc, Image as KonvaImage } from "react-konva";
import { useTranslation } from "react-i18next";
import { useProjectStore } from "../../store/useProjectStore";
import { formatLength, polygonAreaSqm, sqmToSqft } from "../../lib/units";
import { Point2D, Room, Wall } from "../../types/geometry";

const BASE_PX_PER_MM = 0.045; // 1000mm = 45px at zoom 1

function snapValue(v: number, enabled: boolean, gridMm: number): number {
  if (!enabled) return v;
  return Math.round(v / gridMm) * gridMm;
}

function closestPointOnSegment(p: Point2D, a: Point2D, b: Point2D): { point: Point2D; dist: number; offset: number } {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lenSq = dx * dx + dy * dy;
  if (lenSq < 1e-6) return { point: a, dist: Math.hypot(p.x - a.x, p.y - a.y), offset: 0 };
  let t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / lenSq;
  t = Math.max(0, Math.min(1, t));
  const proj = { x: a.x + t * dx, y: a.y + t * dy };
  return { point: proj, dist: Math.hypot(p.x - proj.x, p.y - proj.y), offset: t * Math.sqrt(lenSq) };
}

export const Canvas2D: React.FC = () => {
  const { t, i18n } = useTranslation();
  const containerRef = useRef<HTMLDivElement>(null);
  const stageRef = useRef<any>(null);

  const {
    model,
    activeFloorLevel,
    activeTool,
    selectedId,
    selectedType,
    gridSnap,
    endpointSnap,
    gridSizeMm,
    highlightedIds,
    draggingCatalogItem,
    setSelection,
    eraseObject,
    addWall,
    splitWall,
    updateWall,
    deleteWall,
    addDoorToWall,
    addWindowToWall,
    addRoom,
    updateRoom,
    deleteRoom,
    addFurnitureFromCatalog,
    updateFurniture,
    addStaircase,
    addColumn,
    addTextAnnotation,
    setDraggingCatalogItem,
    setActiveTool,
  } = useProjectStore();

  const [size, setSize] = useState({ width: 900, height: 650 });
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 80, y: 60 });
  const [drawStart, setDrawStart] = useState<Point2D | null>(null);
  const [cursorMm, setCursorMm] = useState<Point2D>({ x: 0, y: 0 });
  const [measurePts, setMeasurePts] = useState<Point2D[]>([]);
  const [numericLengthInput, setNumericLengthInput] = useState("");
  const [refImg, setRefImg] = useState<HTMLImageElement | null>(null);

  const [contextMenu, setContextMenu] = useState<{
    x: number;
    y: number;
    targetType: "wall" | "room";
    targetId: string;
  } | null>(null);

  useEffect(() => {
    const updateSize = () => {
      if (!containerRef.current) return;
      setSize({
        width: containerRef.current.clientWidth,
        height: containerRef.current.clientHeight,
      });
    };
    updateSize();
    window.addEventListener("resize", updateSize);
    return () => window.removeEventListener("resize", updateSize);
  }, []);

  useEffect(() => {
    const url = model?.reference_layer?.file_url;
    if (!url || !model?.reference_layer?.visible) {
      setRefImg(null);
      return;
    }
    const token = localStorage.getItem("vastucad_token");
    fetch(url, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then((r) => (r.ok ? r.blob() : null))
      .then((blob) => {
        if (!blob) return;
        const img = new window.Image();
        img.onload = () => setRefImg(img);
        img.src = URL.createObjectURL(blob);
      })
      .catch(() => {});
  }, [model?.reference_layer?.file_url, model?.reference_layer?.visible]);

  const floor = useMemo(() => {
    if (!model) return null;
    return model.building.floors.find((f) => f.level === activeFloorLevel) || model.building.floors[0];
  }, [model, activeFloorLevel]);

  const layerVisible = (name: string) => {
    const l = model?.layers.find((x) => x.name === name);
    return l ? l.visible : true;
  };

  const toWorldMm = (stageX: number, stageY: number): Point2D => {
    const rawX = (stageX - pan.x) / (BASE_PX_PER_MM * zoom);
    const rawY = (stageY - pan.y) / (BASE_PX_PER_MM * zoom);
    let sx = snapValue(rawX, gridSnap, gridSizeMm);
    let sy = snapValue(rawY, gridSnap, gridSizeMm);

    if (endpointSnap && floor) {
      for (const w of floor.walls) {
        for (const ep of [w.start, w.end]) {
          if (Math.hypot(rawX - ep.x, rawY - ep.y) < 350) {
            sx = ep.x;
            sy = ep.y;
            break;
          }
        }
      }
    }
    return { x: sx, y: sy };
  };

  const mmToPx = (mm: number) => mm * BASE_PX_PER_MM;

  const handleWheel = (e: any) => {
    e.evt.preventDefault();
    const scaleBy = 1.08;
    const oldZoom = zoom;
    const pointer = stageRef.current?.getPointerPosition();
    if (!pointer) return;
    const newZoom = e.evt.deltaY < 0 ? Math.min(4, oldZoom * scaleBy) : Math.max(0.25, oldZoom / scaleBy);
    const mousePointTo = {
      x: (pointer.x - pan.x) / oldZoom,
      y: (pointer.y - pan.y) / oldZoom,
    };
    setZoom(newZoom);
    setPan({
      x: pointer.x - mousePointTo.x * newZoom,
      y: pointer.y - mousePointTo.y * newZoom,
    });
  };

  const handleStageMouseMove = () => {
    const pos = stageRef.current?.getPointerPosition();
    if (!pos) return;
    setCursorMm(toWorldMm(pos.x, pos.y));
  };

  const handleStageClick = (e: any) => {
    setContextMenu(null);
    if (e.evt.button !== 0) return;
    const pos = stageRef.current?.getPointerPosition();
    if (!pos || !floor) return;
    const pt = toWorldMm(pos.x, pos.y);

    if (activeTool === "select") {
      if (e.target === e.target.getStage()) {
        setSelection(null, null);
      }
      return;
    }

    if (activeTool === "wall" || activeTool === "room") {
      if (!drawStart) {
        setDrawStart(pt);
      } else {
        if (activeTool === "wall") {
          if (Math.hypot(pt.x - drawStart.x, pt.y - drawStart.y) >= 200) {
            addWall(drawStart, pt);
          }
        } else {
          const x = Math.min(drawStart.x, pt.x);
          const y = Math.min(drawStart.y, pt.y);
          const w = Math.abs(pt.x - drawStart.x);
          const h = Math.abs(pt.y - drawStart.y);
          if (w >= 600 && h >= 600) {
            addRoom({ x, y, w, h });
          }
        }
        setDrawStart(null);
      }
      return;
    }

    if (activeTool === "door" || activeTool === "window") {
      let bestWall: Wall | null = null;
      let bestDist = 800;
      let bestOffset = 0;
      for (const w of floor.walls) {
        const res = closestPointOnSegment(pt, w.start, w.end);
        if (res.dist < bestDist) {
          bestDist = res.dist;
          bestWall = w;
          bestOffset = res.offset;
        }
      }
      if (bestWall) {
        if (activeTool === "door") addDoorToWall(bestWall.id, bestOffset);
        else addWindowToWall(bestWall.id, bestOffset);
      }
      return;
    }

    if (activeTool === "stair") {
      addStaircase(pt);
      setActiveTool("select");
      return;
    }

    if (activeTool === "column") {
      addColumn(pt);
      return;
    }

    if (activeTool === "measure") {
      setMeasurePts((prev) => (prev.length >= 2 ? [pt] : [...prev, pt]));
      return;
    }

    if (activeTool === "text") {
      const txt = window.prompt("Enter annotation text:", "Note");
      if (txt) addTextAnnotation(pt, txt);
      setActiveTool("select");
    }
  };

  const handleNumericWallSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!drawStart) return;
    const valMm = parseFloat(numericLengthInput);
    if (!valMm || valMm <= 0) return;
    const dx = cursorMm.x - drawStart.x;
    const dy = cursorMm.y - drawStart.y;
    const ang = Math.atan2(dy, dx);
    const endPt = {
      x: Math.round(drawStart.x + Math.cos(ang) * valMm),
      y: Math.round(drawStart.y + Math.sin(ang) * valMm),
    };
    addWall(drawStart, endPt);
    setDrawStart(null);
    setNumericLengthInput("");
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (!draggingCatalogItem || !containerRef.current || !floor) return;
    const rect = containerRef.current.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    const pt = toWorldMm(sx, sy);

    let hostWallId: string | null = null;
    if (draggingCatalogItem.mountType === "wall") {
      let bestDist = 1000;
      for (const w of floor.walls) {
        const c = closestPointOnSegment(pt, w.start, w.end);
        if (c.dist < bestDist) {
          bestDist = c.dist;
          hostWallId = w.id;
        }
      }
    }
    addFurnitureFromCatalog(draggingCatalogItem, pt, hostWallId);
    setDraggingCatalogItem(null);
  };

  if (!model || !floor) return null;

  const unit = model.display_unit;
  const plotFlatPts = model.plot.boundary_mm.flatMap((p) => [mmToPx(p.x), mmToPx(p.y)]);

  return (
    <div
      ref={containerRef}
      onDragOver={(e) => e.preventDefault()}
      onDrop={handleDrop}
      className="relative w-full h-full overflow-hidden cad-grid-bg bg-slate-50 dark:bg-slate-900 select-none"
    >
      {/* Top-right Canvas HUD */}
      <div className="absolute top-3 right-3 z-10 flex items-center gap-2 bg-white/90 dark:bg-slate-800/90 backdrop-blur px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 shadow-sm text-xs">
        <span className="font-semibold text-teal-700 dark:text-teal-400">N ↑ {model.plot.north_angle_deg}°</span>
        <span className="text-slate-300 dark:text-slate-600">|</span>
        <button onClick={() => setZoom((z) => Math.min(4, z * 1.15))} className="px-1.5 py-0.5 rounded hover:bg-slate-100 dark:hover:bg-slate-700">+</button>
        <span>{Math.round(zoom * 100)}%</span>
        <button onClick={() => setZoom((z) => Math.max(0.25, z / 1.15))} className="px-1.5 py-0.5 rounded hover:bg-slate-100 dark:hover:bg-slate-700">−</button>
      </div>

      {/* Direct numeric measurement entry when drawing walls */}
      {activeTool === "wall" && drawStart && (
        <form
          onSubmit={handleNumericWallSubmit}
          className="absolute top-3 left-3 z-10 flex items-center gap-2 bg-slate-900 text-white px-3 py-1.5 rounded-lg shadow-md text-xs"
        >
          <span>Length (mm):</span>
          <input
            type="number"
            value={numericLengthInput}
            onChange={(e) => setNumericLengthInput(e.target.value)}
            placeholder="e.g. 3600"
            className="w-24 px-2 py-0.5 rounded bg-slate-800 border border-slate-600 text-white"
          />
          <button type="submit" className="px-2 py-0.5 bg-teal-600 rounded font-medium">
            Apply
          </button>
        </form>
      )}

      {/* Measurement readout */}
      {activeTool === "measure" && measurePts.length === 2 && (
        <div className="absolute top-3 left-3 z-10 bg-teal-700 text-white px-3 py-1.5 rounded-lg shadow text-xs font-medium">
          Distance: {formatLength(Math.hypot(measurePts[1].x - measurePts[0].x, measurePts[1].y - measurePts[0].y), unit)}
        </div>
      )}

      <Stage
        ref={stageRef}
        width={size.width}
        height={size.height}
        scaleX={zoom}
        scaleY={zoom}
        x={pan.x}
        y={pan.y}
        draggable={activeTool === "select"}
        onDragEnd={(e) => {
          if (e.target === stageRef.current) {
            setPan({ x: e.target.x(), y: e.target.y() });
          }
        }}
        onWheel={handleWheel}
        onMouseMove={handleStageMouseMove}
        onClick={handleStageClick}
      >
        <Layer>
          {/* Reference Drawing Layer */}
          {refImg && model.reference_layer?.visible && (
            <KonvaImage
              image={refImg}
              x={mmToPx(model.reference_layer.offset_x_mm)}
              y={mmToPx(model.reference_layer.offset_y_mm)}
              width={mmToPx(refImg.width * model.reference_layer.mm_per_pixel)}
              height={mmToPx(refImg.height * model.reference_layer.mm_per_pixel)}
              opacity={model.reference_layer.opacity}
              listening={false}
            />
          )}

          {/* Plot Boundary */}
          {plotFlatPts.length >= 6 && (
            <Line
              points={plotFlatPts}
              closed
              stroke="#0d9488"
              strokeWidth={3 / zoom}
              dash={[10 / zoom, 6 / zoom]}
              fill="rgba(13, 148, 136, 0.03)"
              listening={false}
            />
          )}

          {/* Rooms */}
          {layerVisible("A-AREA") &&
            floor.rooms.map((room: Room) => {
              const pts = room.polygon_mm.flatMap((p) => [mmToPx(p.x), mmToPx(p.y)]);
              const cx = room.polygon_mm.reduce((a, b) => a + b.x, 0) / Math.max(1, room.polygon_mm.length);
              const cy = room.polygon_mm.reduce((a, b) => a + b.y, 0) / Math.max(1, room.polygon_mm.length);
              const areaSqm = polygonAreaSqm(room.polygon_mm);
              const isSelected = selectedId === room.id;
              const isViolating = highlightedIds.includes(room.id);

              return (
                <Group
                  key={room.id}
                  draggable={activeTool === "select" && !room.locked}
                  onClick={(e) => {
                    e.cancelBubble = true;
                    if (activeTool === "eraser") eraseObject(room.id, "room");
                    else setSelection(room.id, "room");
                  }}
                  onContextMenu={(e) => {
                    e.evt.preventDefault();
                    e.cancelBubble = true;
                    setSelection(room.id, "room");
                    setContextMenu({
                      x: e.evt.clientX,
                      y: e.evt.clientY,
                      targetType: "room",
                      targetId: room.id,
                    });
                  }}
                  onDragEnd={(e) => {
                    const dxMm = e.target.x() / BASE_PX_PER_MM;
                    const dyMm = e.target.y() / BASE_PX_PER_MM;
                    e.target.position({ x: 0, y: 0 });
                    updateRoom(room.id, {
                      polygon_mm: room.polygon_mm.map((p) => ({
                        x: snapValue(p.x + dxMm, gridSnap, gridSizeMm),
                        y: snapValue(p.y + dyMm, gridSnap, gridSizeMm),
                      })),
                    });
                  }}
                >
                  <Line
                    points={pts}
                    closed
                    fill={isViolating ? "rgba(239,68,68,0.22)" : isSelected ? "rgba(20,184,166,0.22)" : "rgba(226,232,240,0.45)"}
                    stroke={isViolating ? "#dc2626" : isSelected ? "#0d9488" : "#94a3b8"}
                    strokeWidth={(isSelected ? 2.5 : 1) / zoom}
                  />
                  <Text
                    x={mmToPx(cx) - 45}
                    y={mmToPx(cy) - 14}
                    width={90}
                    align="center"
                    text={`${i18n.language === "ta" && room.name_ta ? room.name_ta : room.name}\n${areaSqm.toFixed(1)} m² (${Math.round(sqmToSqft(areaSqm))} ft²)`}
                    fontSize={11 / Math.sqrt(zoom)}
                    fill="#0f172a"
                    listening={false}
                  />
                </Group>
              );
            })}

          {/* Walls */}
          {layerVisible("A-WALL") &&
            floor.walls.map((w: Wall) => {
              const isSelected = selectedId === w.id;
              const isViolating = highlightedIds.includes(w.id);
              const len = Math.hypot(w.end.x - w.start.x, w.end.y - w.start.y);
              const mx = (w.start.x + w.end.x) / 2;
              const my = (w.start.y + w.end.y) / 2;

              return (
                <Group key={w.id}>
                  <Line
                    points={[mmToPx(w.start.x), mmToPx(w.start.y), mmToPx(w.end.x), mmToPx(w.end.y)]}
                    stroke={isViolating ? "#dc2626" : isSelected ? "#0d9488" : "#1e293b"}
                    strokeWidth={Math.max(4, mmToPx(w.thickness_mm))}
                    lineCap="square"
                    hitStrokeWidth={18}
                    onClick={(e) => {
                      e.cancelBubble = true;
                      if (activeTool === "eraser") eraseObject(w.id, "wall");
                      else setSelection(w.id, "wall");
                    }}
                    onContextMenu={(e) => {
                      e.evt.preventDefault();
                      e.cancelBubble = true;
                      setSelection(w.id, "wall");
                      setContextMenu({
                        x: e.evt.clientX,
                        y: e.evt.clientY,
                        targetType: "wall",
                        targetId: w.id,
                      });
                    }}
                  />
                  {isSelected && (
                    <Text
                      x={mmToPx(mx) - 30}
                      y={mmToPx(my) - 16}
                      text={formatLength(len, unit)}
                      fontSize={10 / Math.sqrt(zoom)}
                      fill="#0f766e"
                      fontStyle="bold"
                      listening={false}
                    />
                  )}
                </Group>
              );
            })}

          {/* Doors */}
          {layerVisible("A-DOOR") &&
            floor.doors.map((d) => {
              const w = floor.walls.find((x) => x.id === d.wall_id);
              if (!w) return null;
              const len = Math.hypot(w.end.x - w.start.x, w.end.y - w.start.y) || 1;
              const ux = (w.end.x - w.start.x) / len;
              const uy = (w.end.y - w.start.y) / len;
              const cx = w.start.x + ux * d.offset_mm;
              const cy = w.start.y + uy * d.offset_mm;
              const ang = (Math.atan2(uy, ux) * 180) / Math.PI;
              const isSelected = selectedId === d.id;

              return (
                <Group
                  key={d.id}
                  x={mmToPx(cx)}
                  y={mmToPx(cy)}
                  rotation={ang}
                  onClick={(e) => {
                    e.cancelBubble = true;
                    if (activeTool === "eraser") eraseObject(d.id, "door");
                    else setSelection(d.id, "door");
                  }}
                >
                  <Rect
                    x={-mmToPx(d.width_mm) / 2}
                    y={-mmToPx(w.thickness_mm) / 2 - 1}
                    width={mmToPx(d.width_mm)}
                    height={mmToPx(w.thickness_mm) + 2}
                    fill="#f8fafc"
                    stroke={isSelected ? "#0d9488" : "#8b5a2b"}
                    strokeWidth={1.5}
                  />
                  <Arc
                    x={-mmToPx(d.width_mm) / 2}
                    y={0}
                    innerRadius={0}
                    outerRadius={mmToPx(d.width_mm)}
                    angle={90}
                    stroke="#b45309"
                    strokeWidth={1}
                    dash={[4, 3]}
                  />
                </Group>
              );
            })}

          {/* Windows */}
          {layerVisible("A-GLAZ") &&
            floor.windows.map((win) => {
              const w = floor.walls.find((x) => x.id === win.wall_id);
              if (!w) return null;
              const len = Math.hypot(w.end.x - w.start.x, w.end.y - w.start.y) || 1;
              const ux = (w.end.x - w.start.x) / len;
              const uy = (w.end.y - w.start.y) / len;
              const cx = w.start.x + ux * win.offset_mm;
              const cy = w.start.y + uy * win.offset_mm;
              const ang = (Math.atan2(uy, ux) * 180) / Math.PI;
              const isSelected = selectedId === win.id;

              return (
                <Group
                  key={win.id}
                  x={mmToPx(cx)}
                  y={mmToPx(cy)}
                  rotation={ang}
                  onClick={(e) => {
                    e.cancelBubble = true;
                    if (activeTool === "eraser") eraseObject(win.id, "window");
                    else setSelection(win.id, "window");
                  }}
                >
                  <Rect
                    x={-mmToPx(win.width_mm) / 2}
                    y={-mmToPx(w.thickness_mm) / 2}
                    width={mmToPx(win.width_mm)}
                    height={mmToPx(w.thickness_mm)}
                    fill="#bae6fd"
                    stroke={isSelected ? "#0d9488" : "#0284c7"}
                    strokeWidth={2}
                  />
                </Group>
              );
            })}

          {/* Staircases */}
          {layerVisible("A-STRS") &&
            floor.stairs.map((st) => (
              <Group
                key={st.id}
                x={mmToPx(st.position.x)}
                y={mmToPx(st.position.y)}
                rotation={st.rotation_deg}
                draggable={activeTool === "select"}
                onClick={(e) => {
                  e.cancelBubble = true;
                  if (activeTool === "eraser") eraseObject(st.id, "stair");
                  else setSelection(st.id, "stair");
                }}
              >
                <Rect
                  width={mmToPx(st.width_mm)}
                  height={mmToPx(st.length_mm)}
                  fill="#e0e7ff"
                  stroke={selectedId === st.id ? "#0d9488" : "#4f46e5"}
                  strokeWidth={1.5}
                />
                {Array.from({ length: 8 }).map((_, i) => (
                  <Line
                    key={i}
                    points={[0, (i + 1) * (mmToPx(st.length_mm) / 9), mmToPx(st.width_mm), (i + 1) * (mmToPx(st.length_mm) / 9)]}
                    stroke="#6366f1"
                    strokeWidth={1}
                  />
                ))}
              </Group>
            ))}

          {/* Columns */}
          {layerVisible("S-COLS") &&
            floor.columns.map((c) => (
              <Rect
                key={c.id}
                x={mmToPx(c.position.x - c.width_mm / 2)}
                y={mmToPx(c.position.y - c.depth_mm / 2)}
                width={mmToPx(c.width_mm)}
                height={mmToPx(c.depth_mm)}
                fill="#dc2626"
                stroke="#7f1d1d"
                strokeWidth={1}
                onClick={(e) => {
                  e.cancelBubble = true;
                  if (activeTool === "eraser") eraseObject(c.id, "column");
                  else setSelection(c.id, "column");
                }}
              />
            ))}

          {/* Furniture & Equipment */}
          {layerVisible("A-FURN") &&
            floor.furniture.map((f) => {
              const isSelected = selectedId === f.id;
              return (
                <Group
                  key={f.id}
                  x={mmToPx(f.position_mm.x)}
                  y={mmToPx(f.position_mm.y)}
                  rotation={f.rotation_deg}
                  draggable={activeTool === "select" && !f.locked}
                  onClick={(e) => {
                    e.cancelBubble = true;
                    if (activeTool === "eraser") eraseObject(f.id, "furniture");
                    else setSelection(f.id, "furniture");
                  }}
                  onDragEnd={(e) => {
                    updateFurniture(f.id, {
                      position_mm: {
                        x: snapValue(e.target.x() / BASE_PX_PER_MM, gridSnap, gridSizeMm),
                        y: snapValue(e.target.y() / BASE_PX_PER_MM, gridSnap, gridSizeMm),
                      },
                    });
                  }}
                >
                  <Rect
                    x={-mmToPx(f.width_mm) / 2}
                    y={-mmToPx(f.depth_mm) / 2}
                    width={mmToPx(f.width_mm)}
                    height={mmToPx(f.depth_mm)}
                    fill={f.color}
                    opacity={0.75}
                    stroke={isSelected ? "#0d9488" : "#0f172a"}
                    strokeWidth={isSelected ? 2.5 : 1}
                    cornerRadius={3}
                  />
                  <Text
                    x={-mmToPx(f.width_mm) / 2}
                    y={-6}
                    width={mmToPx(f.width_mm)}
                    align="center"
                    text={i18n.language === "ta" && f.name_ta ? f.name_ta : f.name}
                    fontSize={9 / Math.sqrt(zoom)}
                    fill="#ffffff"
                    listening={false}
                  />
                </Group>
              );
            })}

          {/* Text Annotations */}
          {layerVisible("A-ANNO-TEXT") &&
            floor.annotations.map((ann) => (
              <Text
                key={ann.id}
                x={mmToPx(ann.position.x)}
                y={mmToPx(ann.position.y)}
                text={ann.text}
                fontSize={13}
                fill={ann.color}
              />
            ))}

          {/* Active Wall / Room Draw Preview */}
          {drawStart && (activeTool === "wall" || activeTool === "room") && (
            <>
              {activeTool === "wall" ? (
                <Line
                  points={[mmToPx(drawStart.x), mmToPx(drawStart.y), mmToPx(cursorMm.x), mmToPx(cursorMm.y)]}
                  stroke="#0d9488"
                  strokeWidth={8}
                  dash={[6, 4]}
                />
              ) : (
                <Rect
                  x={mmToPx(Math.min(drawStart.x, cursorMm.x))}
                  y={mmToPx(Math.min(drawStart.y, cursorMm.y))}
                  width={mmToPx(Math.abs(cursorMm.x - drawStart.x))}
                  height={mmToPx(Math.abs(cursorMm.y - drawStart.y))}
                  stroke="#0d9488"
                  fill="rgba(13,148,136,0.12)"
                  dash={[6, 4]}
                />
              )}
            </>
          )}

          {/* Interactive Drag-to-Resize Handles for Selected Room / Furniture / Wall */}
          {activeTool === "select" && selectedType === "room" && (() => {
            const room = floor.rooms.find((r) => r.id === selectedId);
            if (!room || room.locked || room.polygon_mm.length < 3) return null;
            const xs = room.polygon_mm.map((p) => p.x);
            const ys = room.polygon_mm.map((p) => p.y);
            const minX = Math.min(...xs);
            const minY = Math.min(...ys);
            const maxX = Math.max(...xs);
            const maxY = Math.max(...ys);
            return (
              <Circle
                x={mmToPx(maxX)}
                y={mmToPx(maxY)}
                radius={7 / Math.sqrt(zoom)}
                fill="#0d9488"
                stroke="#ffffff"
                strokeWidth={2 / zoom}
                draggable
                onDragEnd={(e) => {
                  const nx = snapValue(e.target.x() / BASE_PX_PER_MM, gridSnap, gridSizeMm);
                  const ny = snapValue(e.target.y() / BASE_PX_PER_MM, gridSnap, gridSizeMm);
                  const newMaxX = Math.max(minX + 1000, nx);
                  const newMaxY = Math.max(minY + 1000, ny);
                  const sx = (newMaxX - minX) / Math.max(1, maxX - minX);
                  const sy = (newMaxY - minY) / Math.max(1, maxY - minY);
                  updateRoom(room.id, {
                    polygon_mm: room.polygon_mm.map((p) => ({
                      x: Math.round(minX + (p.x - minX) * sx),
                      y: Math.round(minY + (p.y - minY) * sy),
                    })),
                  });
                }}
              />
            );
          })()}

          {activeTool === "select" && selectedType === "furniture" && (() => {
            const f = floor.furniture.find((x) => x.id === selectedId);
            if (!f || f.locked) return null;
            const hx = f.position_mm.x + f.width_mm / 2;
            const hy = f.position_mm.y + f.depth_mm / 2;
            return (
              <Circle
                x={mmToPx(hx)}
                y={mmToPx(hy)}
                radius={6 / Math.sqrt(zoom)}
                fill="#0d9488"
                stroke="#ffffff"
                strokeWidth={2 / zoom}
                draggable
                onDragEnd={(e) => {
                  const nx = snapValue(e.target.x() / BASE_PX_PER_MM, gridSnap, 100);
                  const ny = snapValue(e.target.y() / BASE_PX_PER_MM, gridSnap, 100);
                  const newW = Math.max(300, Math.round((nx - f.position_mm.x) * 2));
                  const newD = Math.max(300, Math.round((ny - f.position_mm.y) * 2));
                  updateFurniture(f.id, { width_mm: newW, depth_mm: newD });
                }}
              />
            );
          })()}

          {activeTool === "select" && selectedType === "wall" && (() => {
            const w = floor.walls.find((x) => x.id === selectedId);
            if (!w || w.locked) return null;
            return (
              <>
                <Circle
                  x={mmToPx(w.start.x)}
                  y={mmToPx(w.start.y)}
                  radius={6 / Math.sqrt(zoom)}
                  fill="#0d9488"
                  stroke="#ffffff"
                  strokeWidth={2 / zoom}
                  draggable
                  onDragEnd={(e) => {
                    updateWall(w.id, {
                      start: {
                        x: snapValue(e.target.x() / BASE_PX_PER_MM, gridSnap, gridSizeMm),
                        y: snapValue(e.target.y() / BASE_PX_PER_MM, gridSnap, gridSizeMm),
                      },
                    });
                  }}
                />
                <Circle
                  x={mmToPx(w.end.x)}
                  y={mmToPx(w.end.y)}
                  radius={6 / Math.sqrt(zoom)}
                  fill="#0d9488"
                  stroke="#ffffff"
                  strokeWidth={2 / zoom}
                  draggable
                  onDragEnd={(e) => {
                    updateWall(w.id, {
                      end: {
                        x: snapValue(e.target.x() / BASE_PX_PER_MM, gridSnap, gridSizeMm),
                        y: snapValue(e.target.y() / BASE_PX_PER_MM, gridSnap, gridSizeMm),
                      },
                    });
                  }}
                />
              </>
            );
          })()}

          {/* Measure line */}
          {measurePts.length === 2 && (
            <Line
              points={[mmToPx(measurePts[0].x), mmToPx(measurePts[0].y), mmToPx(measurePts[1].x), mmToPx(measurePts[1].y)]}
              stroke="#0d9488"
              strokeWidth={2}
              dash={[5, 5]}
            />
          )}
          {measurePts.map((pt, i) => (
            <Circle key={i} x={mmToPx(pt.x)} y={mmToPx(pt.y)} radius={4} fill="#0d9488" />
          ))}
        </Layer>
      </Stage>

      {/* Right-click Contextual Menu */}
      {contextMenu && (
        <div
          style={{ left: contextMenu.x, top: contextMenu.y }}
          className="fixed z-50 w-52 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg shadow-xl py-1.5 text-xs text-slate-800 dark:text-slate-100"
        >
          {contextMenu.targetType === "wall" ? (
            <>
              <button
                onClick={() => {
                  addDoorToWall(contextMenu.targetId);
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.addDoor")}
              </button>
              <button
                onClick={() => {
                  addWindowToWall(contextMenu.targetId);
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.addWindow")}
              </button>
              <button
                onClick={() => {
                  splitWall(contextMenu.targetId);
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.splitWall")}
              </button>
              <button
                onClick={() => {
                  const val = window.prompt("New wall thickness (mm):", "230");
                  if (val && !isNaN(Number(val))) updateWall(contextMenu.targetId, { thickness_mm: Number(val) });
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.changeThickness")}
              </button>
              <button
                onClick={() => {
                  const w = floor.walls.find((x) => x.id === contextMenu.targetId);
                  const val = window.prompt("Target length (mm):", w ? String(Math.round(Math.hypot(w.end.x - w.start.x, w.end.y - w.start.y))) : "3000");
                  if (w && val && !isNaN(Number(val))) {
                    const ang = Math.atan2(w.end.y - w.start.y, w.end.x - w.start.x);
                    updateWall(w.id, {
                      end: {
                        x: Math.round(w.start.x + Math.cos(ang) * Number(val)),
                        y: Math.round(w.start.y + Math.sin(ang) * Number(val)),
                      },
                    });
                  }
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.editDimensions")}
              </button>
              <hr className="my-1 border-slate-200 dark:border-slate-700" />
              <button
                onClick={() => {
                  deleteWall(contextMenu.targetId);
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20"
              >
                {t("contextMenu.deleteWall")}
              </button>
            </>
          ) : (
            <>
              <button
                onClick={() => {
                  const name = window.prompt("Room name:");
                  if (name) updateRoom(contextMenu.targetId, { name });
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.renameRoom")}
              </button>
              <button
                onClick={() => {
                  const rt = window.prompt("Room type (living, bedroom, kitchen, bathroom, pooja, office):", "bedroom");
                  if (rt) updateRoom(contextMenu.targetId, { room_type: rt });
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.changeRoomType")}
              </button>
              <button
                onClick={() => {
                  const r = floor.rooms.find((x) => x.id === contextMenu.targetId);
                  const scaleStr = window.prompt("Scale factor (e.g. 1.2 for +20%):", "1.1");
                  if (r && scaleStr && !isNaN(Number(scaleStr))) {
                    const s = Number(scaleStr);
                    const cx = r.polygon_mm.reduce((a, b) => a + b.x, 0) / r.polygon_mm.length;
                    const cy = r.polygon_mm.reduce((a, b) => a + b.y, 0) / r.polygon_mm.length;
                    updateRoom(r.id, {
                      polygon_mm: r.polygon_mm.map((p) => ({
                        x: Math.round(cx + (p.x - cx) * s),
                        y: Math.round(cy + (p.y - cy) * s),
                      })),
                    });
                  }
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.resizeRoom")}
              </button>
              <button
                onClick={() => {
                  const col = window.prompt("Flooring hex color:", "#fde68a");
                  if (col) updateRoom(contextMenu.targetId, { floor_color: col });
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 hover:bg-teal-50 dark:hover:bg-slate-700"
              >
                {t("contextMenu.changeFlooring")}
              </button>
              <hr className="my-1 border-slate-200 dark:border-slate-700" />
              <button
                onClick={() => {
                  deleteRoom(contextMenu.targetId);
                  setContextMenu(null);
                }}
                className="w-full text-left px-3 py-1.5 text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20"
              >
                {t("contextMenu.deleteRoom")}
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
};
