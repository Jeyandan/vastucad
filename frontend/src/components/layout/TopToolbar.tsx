import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ArrowLeft,
  Undo2,
  Redo2,
  Save,
  MousePointer,
  Eraser,
  Minus,
  Square,
  DoorOpen,
  AppWindow,
  ArrowUpRight,
  Columns3,
  Ruler,
  Type,
  Sparkles,
  Upload,
  ShieldCheck,
  Compass,
  Download,
  Moon,
  Sun,
  Languages,
  Layers,
  Box,
  PanelLeft,
} from "lucide-react";
import { useProjectStore, CadTool } from "../../store/useProjectStore";
import { api } from "../../lib/api";

export const TopToolbar: React.FC = () => {
  const { t, i18n } = useTranslation();
  const {
    model,
    viewMode,
    activeTool,
    activeDrawer,
    autosaveStatus,
    darkMode,
    past,
    future,
    complianceReport,
    vastuReport,
    setViewMode,
    setActiveTool,
    setActiveDrawer,
    setDarkMode,
    closeProject,
    saveNow,
    undo,
    redo,
    setModel,
    runCompliance,
    runVastu,
    addWindowToWall,
  } = useProjectStore();

  const [aiInput, setAiInput] = useState("");
  const [aiLoading, setAiLoading] = useState(false);
  const [aiToast, setAiToast] = useState<string | null>(null);

  const toggleLanguage = () => {
    const next = i18n.language === "ta" ? "en" : "ta";
    i18n.changeLanguage(next);
    localStorage.setItem("vastucad_lang", next);
  };

  const handleAiSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiInput.trim() || !model) return;
    setAiLoading(true);
    setAiToast(null);
    try {
      const res = await api.interpretCommand(aiInput, i18n.language);
      if (res.action === "check_compliance") {
        await runCompliance();
        setActiveDrawer("compliance");
        setAiToast(res.summary);
      } else if (res.action === "evaluate_vastu") {
        await runVastu();
        setActiveDrawer("vastu");
      } else if (res.action === "generate_plan") {
        if (!res.requires_confirmation || window.confirm(`${res.summary}\nProceed to generate alternatives?`)) {
          const gen = await api.generatePlans(res.params);
          if (gen.feasible && gen.alternatives?.length > 0) {
            setModel(gen.alternatives[0].model);
            setAiToast(`Generated ${gen.count} feasible plan alternatives.`);
          } else {
            setAiToast(gen.reason || "Could not generate feasible plan.");
          }
        }
      } else if (res.action === "add_window") {
        const fl = model.building.floors[0];
        if (fl?.walls.length > 0) {
          if (window.confirm(`${res.summary}\nInsert window on wall ${fl.walls[0].id}?`)) {
            addWindowToWall(fl.walls[0].id);
            setAiToast("Window inserted.");
          }
        }
      } else {
        setAiToast(res.summary);
      }
      setAiInput("");
    } catch (err: any) {
      setAiToast(err.message);
    } finally {
      setAiLoading(false);
    }
  };

  const tools: { id: CadTool; icon: React.ReactNode; label: string }[] = [
    { id: "select", icon: <MousePointer className="w-4 h-4" />, label: t("tools.select") },
    { id: "eraser", icon: <Eraser className="w-4 h-4" />, label: t("tools.eraser") },
    { id: "wall", icon: <Minus className="w-4 h-4" />, label: t("tools.wall") },
    { id: "room", icon: <Square className="w-4 h-4" />, label: t("tools.room") },
    { id: "door", icon: <DoorOpen className="w-4 h-4" />, label: t("tools.door") },
    { id: "window", icon: <AppWindow className="w-4 h-4" />, label: t("tools.window") },
    { id: "stair", icon: <ArrowUpRight className="w-4 h-4" />, label: t("tools.stair") },
    { id: "column", icon: <Columns3 className="w-4 h-4" />, label: t("tools.column") },
    { id: "measure", icon: <Ruler className="w-4 h-4" />, label: t("tools.measure") },
    { id: "text", icon: <Type className="w-4 h-4" />, label: t("tools.text") },
  ];

  const failedCount = complianceReport?.counts?.failed ?? 0;

  return (
    <header className="bg-slate-950 text-white border-b border-slate-800 shrink-0 select-none">
      {/* Row 1: Clean Top Application Header */}
      <div className="h-12 px-4 flex items-center justify-between gap-4 border-b border-slate-800/80 bg-slate-900">
        {/* Brand & Project Title */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            onClick={closeProject}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 transition"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{t("app.backToDashboard")}</span>
          </button>

          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-7 h-7 rounded-md bg-teal-600 flex items-center justify-center font-bold text-sm shadow-sm shrink-0">
              V
            </div>
            <div className="leading-tight min-w-0">
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold tracking-wide text-white">{t("app.name")}</span>
                <span className="text-slate-600">•</span>
                <span className="text-xs font-medium text-teal-400 truncate max-w-[220px]">
                  {model?.project_name}
                </span>
              </div>
              <div className="text-[10px] text-slate-400">{t("app.tagline")}</div>
            </div>
          </div>
        </div>

        {/* AI Bilingual Command Bar */}
        <form onSubmit={handleAiSubmit} className="hidden md:flex items-center flex-1 max-w-md relative">
          <input
            value={aiInput}
            onChange={(e) => setAiInput(e.target.value)}
            placeholder={t("workspace.aiPlaceholder")}
            className="w-full bg-slate-800/90 border border-slate-700 rounded-lg pl-3 pr-9 py-1.5 text-xs text-slate-100 placeholder:text-slate-400 focus:outline-none focus:border-teal-500"
          />
          <button
            type="submit"
            disabled={aiLoading}
            className="absolute right-2.5 text-teal-400 hover:text-teal-300"
            title="Run AI Command"
          >
            <Sparkles className="w-4 h-4" />
          </button>
          {aiToast && (
            <div className="absolute top-10 left-0 right-0 z-50 bg-slate-800 border border-teal-500 text-xs p-2.5 rounded-lg shadow-xl flex items-center justify-between gap-2">
              <span>{aiToast}</span>
              <button type="button" onClick={() => setAiToast(null)} className="text-slate-400 hover:text-white text-[10px]">
                ✕
              </button>
            </div>
          )}
        </form>

        {/* Right Utility Actions */}
        <div className="flex items-center gap-2">
          <button
            onClick={() => saveNow("Manual save", true)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium bg-teal-600 hover:bg-teal-500 text-white transition"
          >
            <Save className="w-3.5 h-3.5" />
            <span>
              {autosaveStatus === "saving"
                ? t("app.saving")
                : autosaveStatus === "saved"
                ? t("app.saved")
                : autosaveStatus === "error"
                ? t("app.error")
                : t("app.save")}
            </span>
          </button>

          <button
            onClick={toggleLanguage}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-100 transition"
          >
            <Languages className="w-3.5 h-3.5 text-teal-400" />
            <span>{t("app.language")}</span>
          </button>

          <button
            onClick={() => setDarkMode(!darkMode)}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 transition"
            title={t("app.theme")}
          >
            {darkMode ? <Sun className="w-3.5 h-3.5 text-amber-400" /> : <Moon className="w-3.5 h-3.5 text-slate-300" />}
            <span className="hidden sm:inline">{t("app.theme")}</span>
          </button>
        </div>
      </div>

      {/* Row 2: Professional CAD Menu Ribbon — Every Icon Has Its Name Displayed Underneath */}
      <div className="px-3 py-1.5 bg-slate-900/95 flex items-center justify-between gap-3 overflow-x-auto">
        {/* CAD Drawing Tools + History */}
        <div className="flex items-center gap-1">
          {tools.map((tool) => (
            <button
              key={tool.id}
              onClick={() => setActiveTool(tool.id)}
              className={`min-w-[52px] px-2 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
                activeTool === tool.id
                  ? "bg-teal-600 text-white shadow-sm"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              {tool.icon}
              <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{tool.label}</span>
            </button>
          ))}

          <div className="h-8 w-px bg-slate-800 mx-1.5" />

          <button
            onClick={undo}
            disabled={past.length === 0}
            className="min-w-[52px] px-2 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 text-slate-300 hover:bg-slate-800 hover:text-white disabled:opacity-30 transition"
          >
            <Undo2 className="w-4 h-4" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.undo")}</span>
          </button>

          <button
            onClick={redo}
            disabled={future.length === 0}
            className="min-w-[52px] px-2 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 text-slate-300 hover:bg-slate-800 hover:text-white disabled:opacity-30 transition"
          >
            <Redo2 className="w-4 h-4" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.redo")}</span>
          </button>
        </div>

        {/* View Mode Switcher */}
        <div className="flex items-center gap-1 bg-slate-800/70 p-1 rounded-lg border border-slate-800">
          <button
            onClick={() => setViewMode("2d")}
            className={`min-w-[56px] px-2.5 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
              viewMode === "2d" ? "bg-teal-600 text-white" : "text-slate-300 hover:bg-slate-700"
            }`}
          >
            <Layers className="w-4 h-4" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.view2d")}</span>
          </button>
          <button
            onClick={() => setViewMode("split")}
            className={`min-w-[56px] px-2.5 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
              viewMode === "split" ? "bg-teal-600 text-white" : "text-slate-300 hover:bg-slate-700"
            }`}
          >
            <PanelLeft className="w-4 h-4" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.splitView")}</span>
          </button>
          <button
            onClick={() => setViewMode("3d")}
            className={`min-w-[56px] px-2.5 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
              viewMode === "3d" ? "bg-teal-600 text-white" : "text-slate-300 hover:bg-slate-700"
            }`}
          >
            <Box className="w-4 h-4" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.view3d")}</span>
          </button>
        </div>

        {/* Right: AI & Engineering Modules */}
        <div className="flex items-center gap-1">
          <button
            onClick={() => setActiveDrawer(activeDrawer === "generator" ? "none" : "generator")}
            className={`min-w-[58px] px-2 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
              activeDrawer === "generator" ? "bg-teal-600 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white"
            }`}
          >
            <Sparkles className="w-4 h-4 text-teal-400" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.generator")}</span>
          </button>

          <button
            onClick={() => setActiveDrawer(activeDrawer === "converter" ? "none" : "converter")}
            className={`min-w-[58px] px-2 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
              activeDrawer === "converter" ? "bg-teal-600 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white"
            }`}
          >
            <Upload className="w-4 h-4 text-sky-400" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.converter")}</span>
          </button>

          <button
            onClick={() => {
              runCompliance();
              setActiveDrawer(activeDrawer === "compliance" ? "none" : "compliance");
            }}
            className={`relative min-w-[62px] px-2 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
              activeDrawer === "compliance"
                ? "bg-teal-600 text-white"
                : failedCount > 0
                ? "bg-red-900/60 text-red-200 hover:bg-red-800/80"
                : "text-slate-300 hover:bg-slate-800 hover:text-white"
            }`}
          >
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.compliance")}</span>
            {failedCount > 0 && (
              <span className="absolute top-0.5 right-1 px-1 rounded-full bg-red-600 text-white text-[9px] font-bold">
                {failedCount}
              </span>
            )}
          </button>

          <button
            onClick={() => {
              runVastu();
              setActiveDrawer(activeDrawer === "vastu" ? "none" : "vastu");
            }}
            className={`relative min-w-[56px] px-2 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
              activeDrawer === "vastu" ? "bg-teal-600 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white"
            }`}
          >
            <Compass className="w-4 h-4 text-amber-400" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">
              {t("workspace.vastu")}
              {vastuReport?.score !== undefined && vastuReport?.score !== null ? ` (${vastuReport.score}%)` : ""}
            </span>
          </button>

          <button
            onClick={() => setActiveDrawer(activeDrawer === "export" ? "none" : "export")}
            className={`min-w-[56px] px-2 py-1 rounded-md flex flex-col items-center justify-center gap-0.5 transition ${
              activeDrawer === "export" ? "bg-teal-600 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white"
            }`}
          >
            <Download className="w-4 h-4 text-indigo-400" />
            <span className="text-[10px] font-medium leading-tight whitespace-nowrap">{t("workspace.export")}</span>
          </button>
        </div>
      </div>
    </header>
  );
};
