import React, { useState } from "react";
import { X, ShieldCheck, CheckCircle2, XCircle, AlertCircle, Wrench } from "lucide-react";
import { useProjectStore } from "../../store/useProjectStore";

export const CompliancePanel: React.FC = () => {
  const { complianceReport, setActiveDrawer, runCompliance, applyComplianceCorrection } = useProjectStore();
  const [applying, setApplying] = useState(false);

  const handleApply = async (correction: any) => {
    setApplying(true);
    try {
      await applyComplianceCorrection(correction);
    } finally {
      setApplying(false);
    }
  };

  return (
    <div className="w-96 bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 flex flex-col h-full shadow-xl z-20">
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2 font-semibold text-sm">
          <ShieldCheck className="w-4 h-4 text-teal-600" />
          <span>Tamil Nadu Compliance Engine</span>
        </div>
        <button onClick={() => setActiveDrawer("none")} className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800">
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3 text-xs">
        <div className="flex items-center justify-between">
          <span className="font-semibold text-slate-700 dark:text-slate-200">
            {complianceReport?.overall_status || "Not evaluated yet"}
          </span>
          <button onClick={runCompliance} className="px-2.5 py-1 bg-teal-600 text-white rounded font-medium">
            Revalidate
          </button>
        </div>

        {/* G.O. 180 Approval Authority Determination */}
        {complianceReport?.approval_authority && (
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-1">
            <div className="font-semibold text-teal-700 dark:text-teal-400">Approval Authority (G.O. 180, 08.10.2026)</div>
            <div className="font-medium">{complianceReport.approval_authority.authority}</div>
            <div className="text-[11px] text-slate-500">{complianceReport.approval_authority.citation}</div>
          </div>
        )}

        {/* Rule Checks */}
        <div className="space-y-2">
          {(complianceReport?.checks || []).map((chk: any, idx: number) => {
            const isFail = chk.status === "Failed";
            const isPass = chk.status === "Passed";
            return (
              <div
                key={`${chk.rule_code}_${idx}`}
                className={`p-3 rounded-lg border ${
                  isFail
                    ? "bg-red-50/70 dark:bg-red-950/30 border-red-200 dark:border-red-900"
                    : isPass
                    ? "bg-emerald-50/50 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-900"
                    : "bg-amber-50/50 dark:bg-amber-950/20 border-amber-200 dark:border-amber-900"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-1.5 font-semibold">
                    {isPass ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                    ) : isFail ? (
                      <XCircle className="w-4 h-4 text-red-600 shrink-0" />
                    ) : (
                      <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
                    )}
                    <span>{chk.title}</span>
                  </div>
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/80 dark:bg-slate-800">
                    {chk.status}
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-slate-700 dark:text-slate-300">{chk.message}</p>
                <div className="mt-1 text-[10px] text-slate-500">
                  Actual: <strong>{String(chk.actual_measurement)}</strong> | Permitted:{" "}
                  <strong>{String(chk.permitted_measurement)}</strong> ({chk.unit})
                </div>
                <div className="mt-0.5 text-[10px] text-slate-400">
                  {chk.source_document} ({chk.page_number})
                </div>
                {isFail && chk.correction_preview && (
                  <button
                    disabled={applying}
                    onClick={() => handleApply(chk.correction_preview)}
                    className="mt-2 w-full py-1.5 flex items-center justify-center gap-1 bg-teal-600 hover:bg-teal-700 text-white rounded font-medium"
                  >
                    <Wrench className="w-3.5 h-3.5" /> Apply Fix: {chk.correction_preview.description}
                  </button>
                )}
              </div>
            );
          })}
        </div>

        {complianceReport?.disclaimer && (
          <div className="p-2.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px] text-slate-500">
            {complianceReport.disclaimer}
          </div>
        )}
      </div>
    </div>
  );
};
