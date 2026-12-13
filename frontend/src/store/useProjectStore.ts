import { create } from "zustand";
import { api } from "../lib/api";
import {
  BuildingModel,
  Door,
  Floor,
  FurnitureObject,
  LengthUnit,
  Point2D,
  Room,
  Staircase,
  Column,
  TextAnnotation,
  Wall,
  WindowOpening,
} from "../types/geometry";
import { CatalogItem } from "../data/objectLibrary";

export type CadTool = "select" | "eraser" | "wall" | "room" | "door" | "window" | "stair" | "column" | "measure" | "text";
export type ViewMode = "2d" | "3d" | "split";
export type ActiveDrawer = "none" | "generator" | "converter" | "compliance" | "vastu" | "export";

function uid(prefix: string): string {
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
}

function cloneModel<T>(m: T): T {
  return JSON.parse(JSON.stringify(m));
}

interface ProjectStore {
  projectId: string | null;
  model: BuildingModel | null;
  past: BuildingModel[];
  future: BuildingModel[];
  activeFloorLevel: number;
  activeTool: CadTool;
  viewMode: ViewMode;
  activeDrawer: ActiveDrawer;
  selectedId: string | null;
  selectedType: "wall" | "room" | "door" | "window" | "furniture" | "stair" | "column" | null;
  clipboard: { type: string; item: any } | null;
  gridSnap: boolean;
  endpointSnap: boolean;
  wallSnap: boolean;
  gridSizeMm: number;
  darkMode: boolean;
  autosaveStatus: "idle" | "saving" | "saved" | "error";
  complianceReport: any | null;
  vastuReport: any | null;
  vastuEnabled: boolean;
  highlightedIds: string[];
  draggingCatalogItem: CatalogItem | null;

  // 3D Studio controls
  studio3dMode: "exterior" | "interior" | "dollhouse" | "walkthrough";
  studio3dLighting: "day" | "night";
  studio3dShowRoof: boolean;
  studio3dIsolateFloor: boolean;
  studio3dSectionCutY: number | null;
  studio3dOrtho: boolean;

  setStudio3dOptions: (opts: Partial<Pick<ProjectStore, "studio3dMode" | "studio3dLighting" | "studio3dShowRoof" | "studio3dIsolateFloor" | "studio3dSectionCutY" | "studio3dOrtho">>) => void;
  setDarkMode: (dark: boolean) => void;
  setViewMode: (mode: ViewMode) => void;
  setActiveDrawer: (d: ActiveDrawer) => void;
  setActiveTool: (t: CadTool) => void;
  setActiveFloorLevel: (level: number) => void;
  setSelection: (id: string | null, type: ProjectStore["selectedType"]) => void;
  setDraggingCatalogItem: (item: CatalogItem | null) => void;
  setDisplayUnit: (unit: LengthUnit) => void;
  toggleSnap: (kind: "gridSnap" | "endpointSnap" | "wallSnap") => void;

  openProject: (id: string) => Promise<void>;
  closeProject: () => void;
  setModel: (m: BuildingModel, pushHistory?: boolean) => void;
  saveNow: (note?: string, createRevision?: boolean) => Promise<void>;
  undo: () => void;
  redo: () => void;

  // Geometry operations
  addWall: (start: Point2D, end: Point2D, thicknessMm?: number) => void;
  splitWall: (wallId: string) => void;
  updateWall: (wallId: string, patch: Partial<Wall>) => void;
  deleteWall: (wallId: string) => void;
  addDoorToWall: (wallId: string, offsetMm?: number, widthMm?: number) => void;
  addWindowToWall: (wallId: string, offsetMm?: number, widthMm?: number) => void;
  addRoom: (rect: { x: number; y: number; w: number; h: number }, name?: string, roomType?: string) => void;
  updateRoom: (roomId: string, patch: Partial<Room>) => void;
  deleteRoom: (roomId: string) => void;
  addFurnitureFromCatalog: (item: CatalogItem, pos: Point2D, hostWallId?: string | null) => void;
  updateFurniture: (id: string, patch: Partial<FurnitureObject>) => void;
  addStaircase: (pos: Point2D) => void;
  addColumn: (pos: Point2D) => void;
  addTextAnnotation: (pos: Point2D, text: string) => void;
  addFloor: () => void;
  toggleLayerVisibility: (layerName: string) => void;
  deleteSelected: () => void;
  eraseObject: (id: string, type: NonNullable<ProjectStore["selectedType"]>) => void;
  copySelected: () => void;
  pasteClipboard: () => void;

  // Engines
  runCompliance: () => Promise<void>;
  runVastu: () => Promise<void>;
  setVastuEnabled: (enabled: boolean) => void;
  applyComplianceCorrection: (correction: any) => Promise<void>;
}

let autosaveTimer: any = null;

function scheduleAutosave(get: () => ProjectStore) {
  if (autosaveTimer) clearTimeout(autosaveTimer);
  autosaveTimer = setTimeout(() => {
    get().saveNow("Autosave", false);
  }, 1500);
}

export const useProjectStore = create<ProjectStore>((set, get) => ({
  projectId: null,
  model: null,
  past: [],
  future: [],
  activeFloorLevel: 0,
  activeTool: "select",
  viewMode: "2d",
  activeDrawer: "none",
  selectedId: null,
  selectedType: null,
  clipboard: null,
  gridSnap: true,
  endpointSnap: true,
  wallSnap: true,
  gridSizeMm: 300,
  darkMode: localStorage.getItem("vastucad_dark") === "true",
  autosaveStatus: "idle",
  complianceReport: null,
  vastuReport: null,
  vastuEnabled: true,
  highlightedIds: [],
  draggingCatalogItem: null,

  studio3dMode: "dollhouse",
  studio3dLighting: "day",
  studio3dShowRoof: false,
  studio3dIsolateFloor: false,
  studio3dSectionCutY: null,
  studio3dOrtho: false,

  setStudio3dOptions: (opts) => set((s) => ({ ...s, ...opts })),
  setDarkMode: (dark) => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("vastucad_dark", String(dark));
    set({ darkMode: dark });
  },
  setViewMode: (viewMode) => set({ viewMode }),
  setActiveDrawer: (activeDrawer) => set({ activeDrawer }),
  setActiveTool: (activeTool) => set({ activeTool }),
  setActiveFloorLevel: (activeFloorLevel) => set({ activeFloorLevel, selectedId: null, selectedType: null }),
  setSelection: (selectedId, selectedType) => set({ selectedId, selectedType }),
  setDraggingCatalogItem: (draggingCatalogItem) => set({ draggingCatalogItem }),
  setDisplayUnit: (unit) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    next.display_unit = unit;
    get().setModel(next, false);
  },
  toggleSnap: (kind) => set((s) => ({ [kind]: !s[kind] } as any)),

  openProject: async (id) => {
    const data = await api.getProject(id);
    set({
      projectId: id,
      model: data.geometry,
      viewMode: "2d",
      past: [],
      future: [],
      activeFloorLevel: data.geometry?.building?.floors?.[0]?.level ?? 0,
      selectedId: null,
      selectedType: null,
      autosaveStatus: "saved",
    });
    get().runCompliance();
    get().runVastu();
  },

  closeProject: () =>
    set({
      projectId: null,
      model: null,
      past: [],
      future: [],
      selectedId: null,
      selectedType: null,
      complianceReport: null,
      vastuReport: null,
    }),

  setModel: (m, pushHistory = true) => {
    const curr = get().model;
    if (pushHistory && curr) {
      set((s) => ({
        past: [...s.past.slice(-29), cloneModel(curr)],
        future: [],
        model: m,
        autosaveStatus: "idle",
      }));
    } else {
      set({ model: m });
    }
    scheduleAutosave(get);
  },

  saveNow: async (note = "Manual save", createRevision = true) => {
    const { projectId, model } = get();
    if (!projectId || !model) return;
    set({ autosaveStatus: "saving" });
    try {
      await api.updateProject(projectId, {
        name: model.project_name,
        geometry: model,
        revision_note: note,
        create_revision: createRevision,
      });
      set({ autosaveStatus: "saved" });
    } catch {
      set({ autosaveStatus: "error" });
    }
  },

  undo: () => {
    const { past, future, model } = get();
    if (past.length === 0 || !model) return;
    const prev = past[past.length - 1];
    set({
      past: past.slice(0, -1),
      future: [cloneModel(model), ...future],
      model: prev,
    });
    scheduleAutosave(get);
  },

  redo: () => {
    const { past, future, model } = get();
    if (future.length === 0 || !model) return;
    const next = future[0];
    set({
      past: [...past, cloneModel(model)],
      future: future.slice(1),
      model: next,
    });
    scheduleAutosave(get);
  },

  addWall: (start, end, thicknessMm = 230) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const wall: Wall = {
      id: uid("wall"),
      start,
      end,
      thickness_mm: thicknessMm,
      height_mm: fl.floor_to_floor_height_mm,
      is_exterior: thicknessMm >= 200,
      is_load_bearing: true,
      color: "#f1f5f9",
      layer: "A-WALL",
      locked: false,
    };
    fl.walls.push(wall);
    get().setModel(next);
    set({ selectedId: wall.id, selectedType: "wall" });
  },

  splitWall: (wallId) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const idx = fl.walls.findIndex((w) => w.id === wallId);
    if (idx === -1) return;
    const w = fl.walls[idx];
    const mid: Point2D = { x: (w.start.x + w.end.x) / 2, y: (w.start.y + w.end.y) / 2 };
    const w1: Wall = { ...cloneModel(w as any), id: uid("wall"), end: mid };
    const w2: Wall = { ...cloneModel(w as any), id: uid("wall"), start: mid };
    fl.walls.splice(idx, 1, w1, w2);
    get().setModel(next);
  },

  updateWall: (wallId, patch) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const w = fl.walls.find((x) => x.id === wallId);
    if (!w) return;
    Object.assign(w, patch);
    get().setModel(next);
  },

  deleteWall: (wallId) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    fl.walls = fl.walls.filter((w) => w.id !== wallId);
    fl.doors = fl.doors.filter((d) => d.wall_id !== wallId);
    fl.windows = fl.windows.filter((w) => w.wall_id !== wallId);
    get().setModel(next);
    set({ selectedId: null, selectedType: null });
  },

  addDoorToWall: (wallId, offsetMm, widthMm = 900) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const wall = fl.walls.find((w) => w.id === wallId);
    if (!wall) return;
    const wlen = Math.hypot(wall.end.x - wall.start.x, wall.end.y - wall.start.y);
    const clampedOffset = Math.max(widthMm / 2, Math.min(wlen - widthMm / 2, offsetMm ?? wlen / 2));
    const door: Door = {
      id: uid("door"),
      wall_id: wallId,
      offset_mm: clampedOffset,
      width_mm: widthMm,
      height_mm: 2100,
      sill_mm: 0,
      swing: "left_in",
      door_type: "single",
      material_color: "#8b5a2b",
      open_angle_deg: 0,
      layer: "A-DOOR",
      locked: false,
    };
    fl.doors.push(door);
    get().setModel(next);
    set({ selectedId: door.id, selectedType: "door" });
  },

  addWindowToWall: (wallId, offsetMm, widthMm = 1200) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const wall = fl.walls.find((w) => w.id === wallId);
    if (!wall) return;
    const wlen = Math.hypot(wall.end.x - wall.start.x, wall.end.y - wall.start.y);
    const clampedOffset = Math.max(widthMm / 2, Math.min(wlen - widthMm / 2, offsetMm ?? wlen / 2));
    const win: WindowOpening = {
      id: uid("win"),
      wall_id: wallId,
      offset_mm: clampedOffset,
      width_mm: widthMm,
      height_mm: 1200,
      sill_mm: 900,
      window_type: "sliding",
      openable_ratio: 0.5,
      frame_color: "#475569",
      layer: "A-GLAZ",
      locked: false,
    };
    fl.windows.push(win);
    get().setModel(next);
    set({ selectedId: win.id, selectedType: "window" });
  },

  addRoom: (rect, name = "New Room", roomType = "bedroom") => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const { x, y, w, h } = rect;
    const room: Room = {
      id: uid("room"),
      name,
      room_type: roomType,
      polygon_mm: [
        { x, y },
        { x: x + w, y },
        { x: x + w, y: y + h },
        { x, y: y + h },
      ],
      ceiling_height_mm: fl.floor_to_floor_height_mm,
      floor_color: "#e2e8f0",
      wall_color: "#f8fafc",
      is_habitable: !["bathroom", "wc", "kitchen", "pooja", "store"].includes(roomType),
      is_air_conditioned: false,
      is_open_kitchen: false,
      layer: "A-AREA",
      locked: false,
    };
    fl.rooms.push(room);
    // Also create enclosing walls
    const pts = room.polygon_mm;
    for (let i = 0; i < 4; i++) {
      fl.walls.push({
        id: uid("wall"),
        start: pts[i],
        end: pts[(i + 1) % 4],
        thickness_mm: 150,
        height_mm: fl.floor_to_floor_height_mm,
        is_exterior: false,
        is_load_bearing: false,
        color: "#f1f5f9",
        layer: "A-WALL",
        locked: false,
      });
    }
    get().setModel(next);
    set({ selectedId: room.id, selectedType: "room" });
  },

  updateRoom: (roomId, patch) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const r = fl.rooms.find((x) => x.id === roomId);
    if (!r) return;
    Object.assign(r, patch);
    get().setModel(next);
  },

  deleteRoom: (roomId) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    fl.rooms = fl.rooms.filter((r) => r.id !== roomId);
    get().setModel(next);
    set({ selectedId: null, selectedType: null });
  },

  addFurnitureFromCatalog: (item, pos, hostWallId = null) => {
    if (item.kind === "room_template") {
      get().addRoom(
        { x: pos.x - item.widthMm / 2, y: pos.y - item.depthMm / 2, w: item.widthMm, h: item.depthMm },
        item.name,
        item.roomType || "living"
      );
      return;
    }
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const furn: FurnitureObject = {
      id: uid("furn"),
      catalog_id: item.id,
      name: item.name,
      name_ta: item.nameTa,
      category: item.category as any,
      mount_type: item.mountType,
      host_id: hostWallId,
      position_mm: pos,
      elevation_mm: item.elevationMm ?? (item.mountType === "ceiling" ? fl.floor_to_floor_height_mm - item.heightMm : 0),
      width_mm: item.widthMm,
      depth_mm: item.depthMm,
      height_mm: item.heightMm,
      rotation_deg: 0,
      color: item.color,
      secondary_color: item.secondaryColor,
      animated: Boolean(item.animated),
      layer: "A-FURN",
      locked: false,
    };
    fl.furniture.push(furn);
    get().setModel(next);
    set({ selectedId: furn.id, selectedType: "furniture" });
  },

  updateFurniture: (id, patch) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const f = fl.furniture.find((x) => x.id === id);
    if (!f) return;
    Object.assign(f, patch);
    get().setModel(next);
  },

  addStaircase: (pos) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const st: Staircase = {
      id: uid("stair"),
      position: pos,
      width_mm: 1000,
      length_mm: 2800,
      rotation_deg: 0,
      stair_type: "u_shaped",
      tread_mm: 250,
      riser_mm: 175,
      riser_count: 17,
      headroom_mm: 2200,
      handrail_both_sides: true,
      layer: "A-STRS",
      locked: false,
    };
    fl.stairs.push(st);
    get().setModel(next);
    set({ selectedId: st.id, selectedType: "stair" });
  },

  addColumn: (pos) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const col: Column = {
      id: uid("col"),
      position: pos,
      width_mm: 300,
      depth_mm: 300,
      height_mm: fl.floor_to_floor_height_mm,
      shape: "rectangular",
      rotation_deg: 0,
      layer: "S-COLS",
      locked: false,
    };
    fl.columns.push(col);
    get().setModel(next);
    set({ selectedId: col.id, selectedType: "column" });
  },

  addTextAnnotation: (pos, text) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const fl = next.building.floors.find((f) => f.level === get().activeFloorLevel) || next.building.floors[0];
    const ann: TextAnnotation = {
      id: uid("txt"),
      position: pos,
      text,
      font_size_mm: 250,
      rotation_deg: 0,
      color: "#0f172a",
      layer: "A-ANNO-TEXT",
    };
    fl.annotations.push(ann);
    get().setModel(next);
  },

  addFloor: () => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const maxLvl = Math.max(...next.building.floors.map((f) => f.level));
    const newLvl = maxLvl + 1;
    const baseFloor = next.building.floors[0];
    const newFloor: Floor = {
      id: uid("floor"),
      level: newLvl,
      name: `Floor ${newLvl}`,
      name_ta: `தளம் ${newLvl}`,
      elevation_mm: next.building.plinth_height_mm + newLvl * 3000,
      floor_to_floor_height_mm: 3000,
      is_stilt: false,
      is_basement: false,
      walls: baseFloor ? cloneModel(baseFloor.walls as any) : [],
      rooms: baseFloor ? cloneModel(baseFloor.rooms as any) : [],
      doors: baseFloor ? cloneModel(baseFloor.doors as any) : [],
      windows: baseFloor ? cloneModel(baseFloor.windows as any) : [],
      stairs: baseFloor ? cloneModel(baseFloor.stairs as any) : [],
      columns: baseFloor ? cloneModel(baseFloor.columns as any) : [],
      slabs: baseFloor ? cloneModel(baseFloor.slabs as any) : [],
      furniture: [],
      dimensions: [],
      annotations: [],
    };
    next.building.floors.push(newFloor);
    get().setModel(next);
    set({ activeFloorLevel: newLvl });
  },

  toggleLayerVisibility: (layerName) => {
    const m = get().model;
    if (!m) return;
    const next = cloneModel(m);
    const layer = next.layers.find((l) => l.name === layerName);
    if (layer) layer.visible = !layer.visible;
    get().setModel(next, false);
  },

  deleteSelected: () => {
    const { selectedId, selectedType, model, activeFloorLevel } = get();
    if (!selectedId || !model) return;
    if (selectedType === "wall") return get().deleteWall(selectedId);
    if (selectedType === "room") return get().deleteRoom(selectedId);
    const next = cloneModel(model);
    const fl = next.building.floors.find((f) => f.level === activeFloorLevel) || next.building.floors[0];
    if (selectedType === "door") fl.doors = fl.doors.filter((d) => d.id !== selectedId);
    if (selectedType === "window") fl.windows = fl.windows.filter((w) => w.id !== selectedId);
    if (selectedType === "furniture") fl.furniture = fl.furniture.filter((f) => f.id !== selectedId);
    if (selectedType === "stair") fl.stairs = fl.stairs.filter((s) => s.id !== selectedId);
    if (selectedType === "column") fl.columns = fl.columns.filter((c) => c.id !== selectedId);
    get().setModel(next);
    set({ selectedId: null, selectedType: null });
  },

  eraseObject: (id, type) => {
    set({ selectedId: id, selectedType: type });
    get().deleteSelected();
  },

  copySelected: () => {
    const { selectedId, selectedType, model, activeFloorLevel } = get();
    if (!selectedId || !selectedType || !model) return;
    const fl = model.building.floors.find((f) => f.level === activeFloorLevel) || model.building.floors[0];
    let item: any = null;
    if (selectedType === "furniture") item = fl.furniture.find((f) => f.id === selectedId);
    if (selectedType === "room") item = fl.rooms.find((r) => r.id === selectedId);
    if (selectedType === "wall") item = fl.walls.find((w) => w.id === selectedId);
    if (item) set({ clipboard: { type: selectedType, item: JSON.parse(JSON.stringify(item)) } });
  },

  pasteClipboard: () => {
    const { clipboard, model, activeFloorLevel } = get();
    if (!clipboard || !model) return;
    const next = cloneModel(model);
    const fl = next.building.floors.find((f) => f.level === activeFloorLevel) || next.building.floors[0];
    const item = JSON.parse(JSON.stringify(clipboard.item));
    item.id = uid(clipboard.type);
    if (clipboard.type === "furniture") {
      item.position_mm.x += 600;
      item.position_mm.y += 600;
      fl.furniture.push(item);
    } else if (clipboard.type === "room") {
      item.polygon_mm = item.polygon_mm.map((p: Point2D) => ({ x: p.x + 600, y: p.y + 600 }));
      fl.rooms.push(item);
    }
    get().setModel(next);
    set({ selectedId: item.id, selectedType: clipboard.type as any });
  },

  runCompliance: async () => {
    const m = get().model;
    if (!m) return;
    try {
      const report = await api.validateCompliance(m);
      const failedIds: string[] = [];
      for (const chk of report.checks || []) {
        if (chk.status === "Failed") failedIds.push(...(chk.affected_object_ids || []));
      }
      set({ complianceReport: report, highlightedIds: failedIds });
    } catch {
      // ignore transient error
    }
  },

  runVastu: async () => {
    const { model, vastuEnabled } = get();
    if (!model) return;
    try {
      const report = await api.evaluateVastu(model, vastuEnabled);
      set({ vastuReport: report });
    } catch {
      // ignore
    }
  },

  setVastuEnabled: (enabled) => {
    set({ vastuEnabled: enabled });
    get().runVastu();
  },

  applyComplianceCorrection: async (correction) => {
    const m = get().model;
    if (!m) return;
    const res = await api.applyCorrection(m, correction);
    get().setModel(res.model);
    set({ complianceReport: res.compliance });
  },
}));
