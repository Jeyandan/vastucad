import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { ChevronLeft, ChevronRight, Eye, EyeOff, Trash2, Copy } from "lucide-react";
import { useProjectStore } from "../../store/useProjectStore";
import { polygonAreaSqm } from "../../lib/units";

export const RightInspectorPanel: React.FC = () => {
  const { t } = useTranslation();
  const {
    model,
    activeFloorLevel,
    selectedId,
    selectedType,
    setModel,
    updateWall,
    updateRoom,
    updateFurniture,
    deleteSelected,
    copySelected,
    toggleLayerVisibility,
  } = useProjectStore();

  const [collapsed, setCollapsed] = useState(false);
  const [tab, setTab] = useState<"props" | "layers" | "plot">("props");

  if (!model) return null;
  const floor = model.building.floors.find((f) => f.level === activeFloorLevel) || model.building.floors[0];

  if (collapsed) {
    return (
      <div className="w-9 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 flex flex-col items-center py-2">
        <button onClick={() => setCollapsed(false)} className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <ChevronLeft className="w-4 h-4" />
        </button>
      </div>
    );
  }

  const selectedWall = selectedType === "wall" ? floor.walls.find((w) => w.id === selectedId) : null;
  const selectedRoom = selectedType === "room" ? floor.rooms.find((r) => r.id === selectedId) : null;
  const selectedFurn = selectedType === "furniture" ? floor.furniture.find((f) => f.id === selectedId) : null;

  return (
    <aside className="w-72 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 flex flex-col shrink-0">
      <div className="px-3 py-2 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div className="flex gap-1 text-xs">
          {(["props", "layers", "plot"] as const).map((k) => (
            <button
              key={k}
              onClick={() => setTab(k)}
              className={`px-2 py-1 rounded font-medium ${tab === k ? "bg-teal-600 text-white" : "text-slate-600 dark:text-slate-300"}`}
            >
              {k === "props" ? t("workspace.inspector") : k === "layers" ? t("workspace.layers") : t("workspace.plotTab")}
            </button>
          ))}
        </div>
        <button onClick={() => setCollapsed(true)} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-3 text-xs space-y-3">
        {tab === "props" && (
          <>
            {!selectedId && (
              <div className="text-slate-500 dark:text-slate-400 py-6 text-center">
                {t("workspace.selectHint")}
              </div>
            )}

            {selectedWall && (
              <div className="space-y-2.5">
                <div className="font-semibold text-slate-800 dark:text-slate-100">Wall ({selectedWall.id})</div>
                <label className="block">
                  <span className="text-slate-500">Thickness (mm)</span>
                  <input
                    type="number"
                    value={selectedWall.thickness_mm}
                    onChange={(e) => updateWall(selectedWall.id, { thickness_mm: Number(e.target.value) })}
                    className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-500">Height (mm)</span>
                  <input
                    type="number"
                    value={selectedWall.height_mm}
                    onChange={(e) => updateWall(selectedWall.id, { height_mm: Number(e.target.value) })}
                    className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-500">Wall Material Color</span>
                  <input
                    type="color"
                    value={selectedWall.color}
                    onChange={(e) => updateWall(selectedWall.id, { color: e.target.value })}
                    className="mt-1 w-full h-8 rounded cursor-pointer"
                  />
                </label>
              </div>
            )}

            {selectedRoom && (
              <div className="space-y-2.5">
                <div className="font-semibold text-slate-800 dark:text-slate-100">
                  Room ({polygonAreaSqm(selectedRoom.polygon_mm).toFixed(2)} sq.m)
                </div>
                <label className="block">
                  <span className="text-slate-500">Name</span>
                  <input
                    value={selectedRoom.name}
                    onChange={(e) => updateRoom(selectedRoom.id, { name: e.target.value })}
                    className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-500">Room Type</span>
                  <select
                    value={selectedRoom.room_type}
                    onChange={(e) => updateRoom(selectedRoom.id, { room_type: e.target.value })}
                    className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
                  >
                    <option value="living">Living Room</option>
                    <option value="bedroom">Bedroom</option>
                    <option value="master_bedroom">Master Bedroom</option>
                    <option value="kitchen">Kitchen</option>
                    <option value="dining">Dining</option>
                    <option value="pooja">Pooja Room</option>
                    <option value="bathroom">Bathroom & WC</option>
                    <option value="office">Office</option>
                    <option value="classroom">Classroom</option>
                    <option value="ward">Hospital Ward</option>
                  </select>
                </label>
                <label className="block">
                  <span className="text-slate-500">Flooring Color</span>
                  <input
                    type="color"
                    value={selectedRoom.floor_color}
                    onChange={(e) => updateRoom(selectedRoom.id, { floor_color: e.target.value })}
                    className="mt-1 w-full h-8 rounded cursor-pointer"
                  />
                </label>
              </div>
            )}

            {selectedFurn && (
              <div className="space-y-2.5">
                <div className="font-semibold text-slate-800 dark:text-slate-100">{selectedFurn.name}</div>
                <div className="grid grid-cols-2 gap-2">
                  <label>
                    <span className="text-slate-500">Width (mm)</span>
                    <input
                      type="number"
                      value={selectedFurn.width_mm}
                      onChange={(e) => updateFurniture(selectedFurn.id, { width_mm: Number(e.target.value) })}
                      className="mt-1 w-full px-2 py-1 border rounded dark:bg-slate-800 dark:border-slate-700"
                    />
                  </label>
                  <label>
                    <span className="text-slate-500">Depth (mm)</span>
                    <input
                      type="number"
                      value={selectedFurn.depth_mm}
                      onChange={(e) => updateFurniture(selectedFurn.id, { depth_mm: Number(e.target.value) })}
                      className="mt-1 w-full px-2 py-1 border rounded dark:bg-slate-800 dark:border-slate-700"
                    />
                  </label>
                </div>
                <label className="block">
                  <span className="text-slate-500">Rotation (°)</span>
                  <input
                    type="range"
                    min={0}
                    max={360}
                    value={selectedFurn.rotation_deg}
                    onChange={(e) => updateFurniture(selectedFurn.id, { rotation_deg: Number(e.target.value) })}
                    className="w-full"
                  />
                </label>
                <label className="block">
                  <span className="text-slate-500">Material Color</span>
                  <input
                    type="color"
                    value={selectedFurn.color}
                    onChange={(e) => updateFurniture(selectedFurn.id, { color: e.target.value })}
                    className="mt-1 w-full h-8 rounded cursor-pointer"
                  />
                </label>
                {selectedFurn.catalog_id === "ceiling_fan" && (
                  <label className="flex items-center gap-2 pt-1">
                    <input
                      type="checkbox"
                      checked={selectedFurn.animated}
                      onChange={(e) => updateFurniture(selectedFurn.id, { animated: e.target.checked })}
                    />
                    <span>Animate Fan Rotation (3D)</span>
                  </label>
                )}
              </div>
            )}

            {selectedId && (
              <div className="flex gap-2 pt-3 border-t border-slate-200 dark:border-slate-700">
                <button
                  onClick={copySelected}
                  className="flex-1 flex items-center justify-center gap-1 py-1.5 rounded border hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  <Copy className="w-3.5 h-3.5" /> {t("app.duplicate")}
                </button>
                <button
                  onClick={deleteSelected}
                  className="flex-1 flex items-center justify-center gap-1 py-1.5 rounded bg-red-600 text-white hover:bg-red-700"
                >
                  <Trash2 className="w-3.5 h-3.5" /> {t("app.delete")}
                </button>
              </div>
            )}
          </>
        )}

        {tab === "layers" && (
          <div className="space-y-1.5">
            {model.layers.map((layer) => (
              <div
                key={layer.name}
                className="flex items-center justify-between px-2.5 py-1.5 rounded border border-slate-200 dark:border-slate-700"
              >
                <div className="flex items-center gap-2">
                  <span className="w-3 h-3 rounded-full" style={{ backgroundColor: layer.color }} />
                  <span className="font-mono text-[11px]">{layer.name}</span>
                </div>
                <button onClick={() => toggleLayerVisibility(layer.name)} className="text-slate-500 hover:text-teal-600">
                  {layer.visible ? <Eye className="w-4 h-4" /> : <EyeOff className="w-4 h-4" />}
                </button>
              </div>
            ))}
          </div>
        )}

        {tab === "plot" && (
          <div className="space-y-2.5">
            <label className="block">
              <span className="text-slate-500">Project Name</span>
              <input
                value={model.project_name}
                onChange={(e) => setModel({ ...model, project_name: e.target.value })}
                className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
              />
            </label>
            <label className="block">
              <span className="text-slate-500">Local Body (TN)</span>
              <select
                value={model.plot.local_body}
                onChange={(e) =>
                  setModel({ ...model, plot: { ...model.plot, local_body: e.target.value as any } })
                }
                className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
              >
                <option value="CMDA">CMDA (Chennai)</option>
                <option value="corporation">Corporation (CMA/CMA-Delegated)</option>
                <option value="municipality">Municipality</option>
                <option value="town_panchayat">Town Panchayat</option>
                <option value="village_panchayat">Village Panchayat</option>
              </select>
            </label>
            <label className="block">
              <span className="text-slate-500">Abutting Road Width (mm)</span>
              <input
                type="number"
                value={model.plot.road_width_mm}
                onChange={(e) =>
                  setModel({ ...model, plot: { ...model.plot, road_width_mm: Number(e.target.value) } })
                }
                className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
              />
            </label>
            <label className="block">
              <span className="text-slate-500">North Orientation (°)</span>
              <input
                type="number"
                value={model.plot.north_angle_deg}
                onChange={(e) =>
                  setModel({ ...model, plot: { ...model.plot, north_angle_deg: Number(e.target.value) } })
                }
                className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
              />
            </label>
            <label className="block">
              <span className="text-slate-500">Plinth Height (mm)</span>
              <input
                type="number"
                value={model.building.plinth_height_mm}
                onChange={(e) =>
                  setModel({ ...model, building: { ...model.building, plinth_height_mm: Number(e.target.value) } })
                }
                className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700"
              />
            </label>
            <label className="flex items-center gap-2 pt-1">
              <input
                type="checkbox"
                checked={model.building.has_rainwater_harvesting}
                onChange={(e) =>
                  setModel({ ...model, building: { ...model.building, has_rainwater_harvesting: e.target.checked } })
                }
              />
              <span>Rainwater Harvesting (Rule 63)</span>
            </label>
          </div>
        )}
      </div>
    </aside>
  );
};
