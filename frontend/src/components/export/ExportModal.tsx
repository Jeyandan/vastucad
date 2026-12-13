import React, { useEffect, useState } from "react";
import { X, Download, FileCheck } from "lucide-react";
import { api } from "../../lib/api";
import { useProjectStore } from "../../store/useProjectStore";

export const ExportModal: React.FC = () => {
  const { model, setActiveDrawer } = useProjectStore();
  const [sheetSize, setSheetSize] = useState("A3");
  const [busy, setBusy] = useState<string | null>(null);
  const [checklist, setChecklist] = useState<any>(null);

  useEffect(() => {
    if (model) {
      api.approvalChecklist(model).then(setChecklist).catch(() => {});
    }
  }, [model]);

  if (!model) return null;

  const triggerDownload = async (fmt: "dxf" | "pdf" | "svg" | "png" | "glb" | "gltf" | "json") => {
    setBusy(fmt);
    try {
      const blob = await api.exportFile(fmt, model, sheetSize);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${model.project_name}.${fmt === "json" ? "vastucad.json" : fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="w-96 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 flex flex-col h-full shadow-xl z-20">
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2 font-semibold text-sm">
          <Download className="w-4 h-4 text-teal-600" />
          <span>CAD, PDF & 3D Export</span>
        </div>
        <button onClick={() => setActiveDrawer("none")} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs">
        <div className="space-y-2">
          <div className="font-semibold">PDF Sheet Format</div>
          <div className="flex gap-2">
            {["A4", "A3", "A2", "A1"].map((sz) => (
              <button
                key={sz}
                onClick={() => setSheetSize(sz)}
                className={`flex-1 py-1.5 rounded border font-medium ${
                  sheetSize === sz ? "bg-teal-600 text-white border-teal-600" : "dark:border-slate-700"
                }`}
              >
                {sz}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2">
          {(
            [
              ["dxf", "Editable DXF"],
              ["pdf", `PDF (${sheetSize})`],
              ["glb", "3D GLB"],
              ["gltf", "3D GLTF"],
              ["svg", "Vector SVG"],
              ["png", "Plan PNG"],
              ["json", "Model JSON"],
            ] as const
          ).map(([fmt, label]) => (
            <button
              key={fmt}
              disabled={busy !== null}
              onClick={() => triggerDownload(fmt)}
              className="py-2 px-3 rounded-lg border border-slate-200 dark:border-slate-700 hover:border-teal-500 font-medium flex items-center justify-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5 text-teal-600" />
              <span>{busy === fmt ? "Exporting..." : label}</span>
            </button>
          ))}
        </div>

        <div className="p-2.5 rounded bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] text-slate-500">
          Native DWG export requires a licensed ODA File Converter integration (`ODA_CONVERTER_PATH`). VastuCAD never renames DXF files to DWG.
        </div>

        {checklist && (
          <div className="space-y-2 pt-2 border-t border-slate-200 dark:border-slate-700">
            <div className="font-semibold flex items-center gap-1.5">
              <FileCheck className="w-4 h-4 text-teal-600" />
              <span>TN Approval Preparation Checklist</span>
            </div>
            <div className="text-[11px] text-teal-700 dark:text-teal-400 font-medium">
              {checklist.approval_authority?.authority}
            </div>
            <ul className="space-y-1.5">
              {checklist.checklist.map((doc: any, i: number) => (
                <li key={i} className="flex items-start gap-2 text-[11px]">
                  <span className={`mt-0.5 w-2 h-2 rounded-full shrink-0 ${doc.required ? "bg-teal-600" : "bg-slate-300"}`} />
                  <span>{doc.item}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
};
