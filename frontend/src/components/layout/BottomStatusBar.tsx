import React from "react";
import { useTranslation } from "react-i18next";
import { Plus } from "lucide-react";
import { useProjectStore } from "../../store/useProjectStore";
import { LengthUnit } from "../../types/geometry";
import { polygonAreaSqm, sqmToCents, sqmToSqft } from "../../lib/units";

export const BottomStatusBar: React.FC = () => {
  const { t } = useTranslation();
  const {
    model,
    activeFloorLevel,
    gridSnap,
    endpointSnap,
    complianceReport,
    setActiveFloorLevel,
    addFloor,
    setDisplayUnit,
    toggleSnap,
  } = useProjectStore();

  if (!model) return null;

  const plotSqm = polygonAreaSqm(model.plot.boundary_mm);

  return (
    <footer className="h-9 bg-slate-900 text-slate-300 border-t border-slate-800 px-3 flex items-center justify-between text-[11px] shrink-0">
      {/* Floor Selector */}
      <div className="flex items-center gap-1.5">
        <span className="text-slate-400">{t("workspace.floor")}:</span>
        {model.building.floors.map((f) => (
          <button
            key={f.id}
            onClick={() => setActiveFloorLevel(f.level)}
            className={`px-2 py-0.5 rounded ${
              activeFloorLevel === f.level ? "bg-teal-600 text-white font-medium" : "bg-slate-800 hover:bg-slate-700"
            }`}
          >
            {f.name}
          </button>
        ))}
        <button
          onClick={addFloor}
          className="flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-teal-400"
          title={t("workspace.addFloor")}
        >
          <Plus className="w-3 h-3" /> {t("workspace.addFloor")}
        </button>
      </div>

      {/* Live Metrics */}
      <div className="hidden md:flex items-center gap-4">
        <span>
          {t("workspace.plotArea")}: {plotSqm.toFixed(1)} m² ({Math.round(sqmToSqft(plotSqm))} ft² / {sqmToCents(plotSqm).toFixed(2)} cents)
        </span>
        {complianceReport?.metrics && (
          <span>
            {t("workspace.fsi")}: <strong>{complianceReport.metrics.achieved_fsi}</strong> | {t("workspace.height")}:{" "}
            <strong>{complianceReport.metrics.building_height_m}m</strong>
          </span>
        )}
      </div>

      {/* Snaps & Display Units */}
      <div className="flex items-center gap-2">
        <button
          onClick={() => toggleSnap("gridSnap")}
          className={`px-2 py-0.5 rounded ${gridSnap ? "bg-teal-700 text-white" : "bg-slate-800"}`}
        >
          {t("workspace.snap")}
        </button>
        <button
          onClick={() => toggleSnap("endpointSnap")}
          className={`px-2 py-0.5 rounded ${endpointSnap ? "bg-teal-700 text-white" : "bg-slate-800"}`}
        >
          {t("workspace.endpointSnap")}
        </button>
        <select
          value={model.display_unit}
          onChange={(e) => setDisplayUnit(e.target.value as LengthUnit)}
          className="bg-slate-800 border border-slate-700 rounded px-1.5 py-0.5 text-slate-100"
        >
          <option value="ft">ft</option>
          <option value="m">m</option>
          <option value="mm">mm</option>
          <option value="in">in</option>
        </select>
      </div>
    </footer>
  );
};
