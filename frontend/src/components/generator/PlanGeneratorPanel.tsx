import React, { useState } from "react";
import { X, Sparkles, AlertTriangle, CheckCircle2 } from "lucide-react";
import { api } from "../../lib/api";
import { useProjectStore } from "../../store/useProjectStore";
import { BuildingType, Direction, LengthUnit, LocalBodyType } from "../../types/geometry";

export const PlanGeneratorPanel: React.FC = () => {
  const { setModel, setActiveDrawer, runCompliance, runVastu } = useProjectStore();

  const [plotWidth, setPlotWidth] = useState("40");
  const [plotLength, setPlotLength] = useState("60");
  const [unit, setUnit] = useState<LengthUnit>("ft");
  const [roadWidth, setRoadWidth] = useState("30");
  const [roadDir, setRoadDir] = useState<Direction>("N");
  const [northDeg, setNorthDeg] = useState("0");
  const [floors, setFloors] = useState("1");
  const [bedrooms, setBedrooms] = useState("3");
  const [bathrooms, setBathrooms] = useState("2");
  const [buildingType, setBuildingType] = useState<BuildingType>("residential_house");
  const [localBody, setLocalBody] = useState<LocalBodyType>("corporation");
  const [vastuEnabled, setVastuEnabled] = useState(true);
  const [surveyNumber, setSurveyNumber] = useState("");
  const [location, setLocation] = useState("Chennai, Tamil Nadu");

  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<any>(null);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);
    try {
      const res = await api.generatePlans({
        plot_width: Number(plotWidth),
        plot_length: Number(plotLength),
        unit,
        road_width: Number(roadWidth),
        road_direction: roadDir,
        north_angle_deg: Number(northDeg),
        floors: Number(floors),
        bedrooms: Number(bedrooms),
        bathrooms: Number(bathrooms),
        building_type: buildingType,
        local_body: localBody,
        vastu_enabled: vastuEnabled,
        survey_number: surveyNumber,
        location,
      });
      setResult(res);
    } finally {
      setLoading(false);
    }
  };

  const applyAlternative = async (alt: any) => {
    setModel(alt.model);
    await runCompliance();
    await runVastu();
    setActiveDrawer("none");
  };

  return (
    <div className="w-96 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 flex flex-col h-full shadow-xl z-20">
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2 font-semibold text-sm">
          <Sparkles className="w-4 h-4 text-teal-600" />
          <span>Intelligent Plan Generator</span>
        </div>
        <button onClick={() => setActiveDrawer("none")} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs">
        <form onSubmit={handleGenerate} className="space-y-3">
          <div className="grid grid-cols-3 gap-2">
            <label>
              <span className="text-slate-500">Width</span>
              <input type="number" value={plotWidth} onChange={(e) => setPlotWidth(e.target.value)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
            <label>
              <span className="text-slate-500">Length</span>
              <input type="number" value={plotLength} onChange={(e) => setPlotLength(e.target.value)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
            <label>
              <span className="text-slate-500">Unit</span>
              <select value={unit} onChange={(e) => setUnit(e.target.value as LengthUnit)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700">
                <option value="ft">Feet</option>
                <option value="m">Metres</option>
                <option value="mm">mm</option>
              </select>
            </label>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <label>
              <span className="text-slate-500">Building Type</span>
              <select value={buildingType} onChange={(e) => setBuildingType(e.target.value as BuildingType)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700">
                <option value="residential_house">Residential House</option>
                <option value="villa">Villa</option>
                <option value="apartment">Apartment</option>
                <option value="commercial">Commercial</option>
                <option value="office">Office</option>
                <option value="shopping_complex">Shopping Complex</option>
                <option value="hotel">Hotel</option>
                <option value="factory">Factory</option>
                <option value="warehouse">Warehouse</option>
                <option value="school">School</option>
                <option value="college">College</option>
                <option value="hospital">Hospital</option>
                <option value="public_building">Public Building</option>
                <option value="mixed_use">Mixed-Use</option>
              </select>
            </label>
            <label>
              <span className="text-slate-500">Local Body</span>
              <select value={localBody} onChange={(e) => setLocalBody(e.target.value as LocalBodyType)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700">
                <option value="CMDA">CMDA</option>
                <option value="corporation">Corporation</option>
                <option value="municipality">Municipality</option>
                <option value="town_panchayat">Town Panchayat</option>
                <option value="village_panchayat">Village Panchayat</option>
              </select>
            </label>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <label>
              <span className="text-slate-500">Road ({unit})</span>
              <input type="number" value={roadWidth} onChange={(e) => setRoadWidth(e.target.value)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
            <label>
              <span className="text-slate-500">Road Facing</span>
              <select value={roadDir} onChange={(e) => setRoadDir(e.target.value as Direction)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700">
                {["N", "NE", "E", "SE", "S", "SW", "W", "NW"].map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </label>
            <label>
              <span className="text-slate-500">North (°)</span>
              <input type="number" value={northDeg} onChange={(e) => setNorthDeg(e.target.value)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <label>
              <span className="text-slate-500">Floors</span>
              <input type="number" min={1} max={10} value={floors} onChange={(e) => setFloors(e.target.value)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
            <label>
              <span className="text-slate-500">Bedrooms</span>
              <input type="number" min={1} max={8} value={bedrooms} onChange={(e) => setBedrooms(e.target.value)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
            <label>
              <span className="text-slate-500">Bathrooms</span>
              <input type="number" min={1} max={6} value={bathrooms} onChange={(e) => setBathrooms(e.target.value)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <label>
              <span className="text-slate-500">Survey No.</span>
              <input value={surveyNumber} onChange={(e) => setSurveyNumber(e.target.value)} placeholder="e.g. 142/3A" className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
            <label>
              <span className="text-slate-500">Location</span>
              <input value={location} onChange={(e) => setLocation(e.target.value)} className="mt-1 w-full px-2 py-1.5 border rounded dark:bg-slate-800 dark:border-slate-700" />
            </label>
          </div>

          <label className="flex items-center gap-2">
            <input type="checkbox" checked={vastuEnabled} onChange={(e) => setVastuEnabled(e.target.checked)} />
            <span>Optimize for Vastu Preferences (Optional)</span>
          </label>

          <button type="submit" disabled={loading} className="w-full py-2 bg-teal-600 hover:bg-teal-700 text-white rounded-lg font-semibold">
            {loading ? "Solving OR-Tools CP-SAT Layouts..." : "Generate Feasible Alternatives"}
          </button>
        </form>

        {result && !result.feasible && (
          <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 flex gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold">Infeasible Layout Constraints</div>
              <p className="mt-1">{result.reason}</p>
            </div>
          </div>
        )}

        {result?.feasible && (
          <div className="space-y-2.5">
            <div className="font-semibold text-slate-700 dark:text-slate-200">
              {result.count} Feasible Alternatives Generated
            </div>
            {result.alternatives.map((alt: any) => (
              <div key={alt.alternative_id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-700 space-y-1.5">
                <div className="flex items-center justify-between font-semibold">
                  <span>{alt.name}</span>
                  {alt.vastu_score !== null && (
                    <span className="px-1.5 py-0.5 rounded bg-teal-100 dark:bg-teal-900 text-teal-800 dark:text-teal-200 text-[10px]">
                      Vastu {alt.vastu_score}%
                    </span>
                  )}
                </div>
                <div className="text-[11px] text-slate-500 flex items-center gap-2">
                  <CheckCircle2 className="w-3.5 h-3.5 text-teal-600" />
                  <span>
                    FSI: {alt.metrics.achieved_fsi} | Footprint: {alt.metrics.ground_footprint_sqm} m²
                  </span>
                </div>
                <button
                  onClick={() => applyAlternative(alt)}
                  className="w-full mt-1 py-1.5 rounded bg-slate-900 dark:bg-teal-600 text-white font-medium hover:opacity-90"
                >
                  Load into 2D / 3D Studio
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
