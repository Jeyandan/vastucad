import React from "react";
import { X, Compass } from "lucide-react";
import { useProjectStore } from "../../store/useProjectStore";

export const VastuPanel: React.FC = () => {
  const { vastuReport, vastuEnabled, setVastuEnabled, setActiveDrawer } = useProjectStore();

  return (
    <div className="w-96 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 flex flex-col h-full shadow-xl z-20">
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2 font-semibold text-sm">
          <Compass className="w-4 h-4 text-teal-600" />
          <span>Vastu Optimization Engine</span>
        </div>
        <button onClick={() => setActiveDrawer("none")} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs">
        <label className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
          <span className="font-medium">Enable Traditional Vastu Scoring</span>
          <input
            type="checkbox"
            checked={vastuEnabled}
            onChange={(e) => setVastuEnabled(e.target.checked)}
          />
        </label>

        {vastuReport?.enabled && (
          <>
            <div className="p-4 rounded-xl bg-teal-50 dark:bg-teal-950/30 border border-teal-200 dark:border-teal-800 text-center">
              <div className="text-3xl font-bold text-teal-700 dark:text-teal-400">{vastuReport.score}%</div>
              <div className="text-[11px] text-slate-600 dark:text-slate-300 mt-1">
                North Orientation: {vastuReport.north_angle_deg}°
              </div>
            </div>

            <div className="p-2.5 rounded bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-[11px] text-amber-800 dark:text-amber-300">
              {vastuReport.priority_notice}
            </div>

            <div className="space-y-2">
              <div className="font-semibold">Directional Zone Analysis</div>
              {(vastuReport.zones || []).map((z: any) => (
                <div key={z.object_id} className="flex items-center justify-between p-2 rounded border border-slate-200 dark:border-slate-700">
                  <div>
                    <div className="font-medium">{z.room_name}</div>
                    <div className="text-[10px] text-slate-500">
                      Zone: <strong>{z.zone}</strong> (Preferred: {z.preferred_zones.join(", ")})
                    </div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-medium capitalize ${
                      z.status === "auspicious"
                        ? "bg-emerald-100 text-emerald-800"
                        : z.status === "inauspicious"
                        ? "bg-red-100 text-red-800"
                        : "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {z.status}
                  </span>
                </div>
              ))}
            </div>

            {(vastuReport.suggestions || []).length > 0 && (
              <div className="space-y-2">
                <div className="font-semibold">Placement Suggestions</div>
                {vastuReport.suggestions.map((s: any, i: number) => (
                  <div key={i} className="p-2.5 rounded bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px]">
                    {s.message}
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
