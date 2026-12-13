import React, { useState } from "react";
import { X, Upload, Ruler } from "lucide-react";
import { api } from "../../lib/api";
import { useProjectStore } from "../../store/useProjectStore";
import { CalibrationModal } from "../editor2d/CalibrationModal";

export const DrawingConverterPanel: React.FC = () => {
  const { model, setModel, setActiveDrawer } = useProjectStore();
  const [loading, setLoading] = useState(false);
  const [report, setReport] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [showCalibrate, setShowCalibrate] = useState(false);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.uploadAndConvert(file);
      setReport(res);
      setModel(res.model);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-96 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 flex flex-col h-full shadow-xl z-20">
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2 font-semibold text-sm">
          <Upload className="w-4 h-4 text-teal-600" />
          <span>AI Drawing Recognition</span>
        </div>
        <button onClick={() => setActiveDrawer("none")} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs">
        <div className="p-4 border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-xl text-center space-y-2">
          <Upload className="w-8 h-8 mx-auto text-teal-600" />
          <div className="font-medium">Upload Hand-Drawn or CAD Plan</div>
          <div className="text-[11px] text-slate-500">JPG, JPEG, PNG, PDF, SVG, DXF (DWG via licensed ODA)</div>
          <label className="inline-block mt-2 px-4 py-2 bg-teal-600 text-white rounded-lg cursor-pointer font-medium">
            {loading ? "Processing..." : "Select Drawing File"}
            <input type="file" accept=".jpg,.jpeg,.png,.pdf,.svg,.dxf,.dwg" onChange={handleUpload} className="hidden" />
          </label>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 text-red-700 dark:text-red-300">
            {error}
          </div>
        )}

        {report && (
          <div className="space-y-3">
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-1.5">
              <div className="font-semibold">Recognition Confidence</div>
              <div>Overall: {Math.round((report.confidence?.overall || 0) * 100)}%</div>
              <div>
                Detected: {report.detected_counts?.walls} walls, {report.detected_counts?.rooms} rooms
              </div>
              <p className="text-[11px] text-slate-500 pt-1">{report.notes}</p>
            </div>

            {report.needs_calibration && (
              <button
                onClick={() => setShowCalibrate(true)}
                className="w-full py-2 flex items-center justify-center gap-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-lg font-semibold"
              >
                <Ruler className="w-4 h-4" /> Calibrate Scale Now
              </button>
            )}
          </div>
        )}

        {model?.reference_layer && (
          <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-700 space-y-2">
            <div className="font-semibold">Reference Layer Overlay</div>
            <label className="flex items-center justify-between">
              <span>Show Reference Drawing</span>
              <input
                type="checkbox"
                checked={model.reference_layer.visible}
                onChange={(e) =>
                  setModel({
                    ...model,
                    reference_layer: { ...model.reference_layer!, visible: e.target.checked },
                  })
                }
              />
            </label>
            <label className="block">
              <span>Opacity ({Math.round(model.reference_layer.opacity * 100)}%)</span>
              <input
                type="range"
                min={0.1}
                max={1}
                step={0.05}
                value={model.reference_layer.opacity}
                onChange={(e) =>
                  setModel({
                    ...model,
                    reference_layer: { ...model.reference_layer!, opacity: Number(e.target.value) },
                  })
                }
                className="w-full"
              />
            </label>
          </div>
        )}
      </div>

      {showCalibrate && <CalibrationModal onClose={() => setShowCalibrate(false)} />}
    </div>
  );
};
