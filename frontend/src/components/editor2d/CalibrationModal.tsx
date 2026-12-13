import React, { useState } from "react";
import { api } from "../../lib/api";
import { useProjectStore } from "../../store/useProjectStore";

interface Props {
  onClose: () => void;
}

export const CalibrationModal: React.FC<Props> = ({ onClose }) => {
  const { model, setModel } = useProjectStore();
  const [pixelDist, setPixelDist] = useState("200");
  const [realDistMm, setRealDistMm] = useState("3000");
  const [loading, setLoading] = useState(false);

  if (!model) return null;

  const handleCalibrate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await api.calibrateScale(model, Number(pixelDist), Number(realDistMm));
      setModel(res.model);
      onClose();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="bg-white dark:bg-slate-800 rounded-xl shadow-xl max-w-md w-full p-6 border border-slate-200 dark:border-slate-700">
        <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">Calibrate Drawing Scale</h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
          Enter a known span from the uploaded drawing (in pixels) and its true architectural dimension (in mm) to calibrate all geometry.
        </p>
        <form onSubmit={handleCalibrate} className="space-y-3">
          <div>
            <label className="block text-xs font-medium mb-1">Measured Pixel Distance (px)</label>
            <input
              type="number"
              value={pixelDist}
              onChange={(e) => setPixelDist(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg text-sm dark:bg-slate-900 dark:border-slate-600"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">True Dimension (mm)</label>
            <input
              type="number"
              value={realDistMm}
              onChange={(e) => setRealDistMm(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg text-sm dark:bg-slate-900 dark:border-slate-600"
              required
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="px-4 py-2 text-xs rounded-lg border">
              Cancel
            </button>
            <button type="submit" disabled={loading} className="px-4 py-2 text-xs rounded-lg bg-teal-600 text-white font-medium">
              {loading ? "Calibrating..." : "Apply Calibration"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
