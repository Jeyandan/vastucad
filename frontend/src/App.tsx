import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuthStore } from "./store/useAuthStore";
import { useProjectStore } from "./store/useProjectStore";
import { ProjectDashboard } from "./components/dashboard/ProjectDashboard";
import { TopToolbar } from "./components/layout/TopToolbar";
import { LeftLibraryPanel } from "./components/layout/LeftLibraryPanel";
import { RightInspectorPanel } from "./components/layout/RightInspectorPanel";
import { BottomStatusBar } from "./components/layout/BottomStatusBar";
import { Canvas2D } from "./components/editor2d/Canvas2D";
import { Studio3D } from "./components/editor3d/Studio3D";
import { PlanGeneratorPanel } from "./components/generator/PlanGeneratorPanel";
import { DrawingConverterPanel } from "./components/converter/DrawingConverterPanel";
import { CompliancePanel } from "./components/compliance/CompliancePanel";
import { VastuPanel } from "./components/compliance/VastuPanel";
import { ExportModal } from "./components/export/ExportModal";

const LoginScreen: React.FC = () => {
  const { t } = useTranslation();
  const { login, register, loading, error } = useAuthStore();
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState("architect@vastucad.in");
  const [password, setPassword] = useState("VastuCAD@2026");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isRegister) {
      await register({ email, password, full_name: fullName, organization_name: orgName });
    } else {
      await login(email, password);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-2xl p-8 space-y-6">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl bg-teal-600 text-white flex items-center justify-center font-bold text-xl">
            V
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">{t("auth.signInTitle")}</h1>
            <p className="text-xs text-slate-500">{t("auth.subtitle")}</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 text-sm">
          {isRegister && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3 py-2 border rounded-lg"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Organization / Builder Firm</label>
                <input
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  className="w-full px-3 py-2 border rounded-lg"
                  required
                />
              </div>
            </>
          )}
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">{t("auth.email")}</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">{t("auth.password")}</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg"
              required
            />
          </div>

          {error && <div className="text-xs text-red-600 bg-red-50 p-2 rounded">{error}</div>}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 bg-slate-900 hover:bg-slate-800 text-white rounded-lg font-semibold"
          >
            {loading ? "..." : isRegister ? "Create Account" : t("auth.signIn")}
          </button>
        </form>

        <div className="text-center space-y-2">
          <div className="text-[11px] text-slate-500">{t("auth.demoHint")}</div>
          <button
            type="button"
            onClick={() => setIsRegister(!isRegister)}
            className="text-xs text-teal-700 font-medium hover:underline"
          >
            {isRegister ? "Already have an account? Sign in" : "Need an organization account? Register"}
          </button>
        </div>
      </div>
    </div>
  );
};

export function App() {
  const { user, token, restoreSession } = useAuthStore();
  const { projectId, model, viewMode, activeDrawer, undo, redo, deleteSelected, copySelected, pasteClipboard } =
    useProjectStore();

  useEffect(() => {
    restoreSession();
  }, [restoreSession]);

  // Global keyboard shortcuts for CAD workspace
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLSelectElement) {
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        undo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "y") {
        e.preventDefault();
        redo();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "c") {
        copySelected();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "v") {
        pasteClipboard();
      } else if (e.key === "Delete" || e.key === "Backspace") {
        deleteSelected();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [undo, redo, deleteSelected, copySelected, pasteClipboard]);

  if (!token || !user) {
    return <LoginScreen />;
  }

  if (!projectId || !model) {
    return <ProjectDashboard />;
  }

  return (
    <div className="h-screen w-screen flex flex-col overflow-hidden bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <TopToolbar />
      <div className="flex-1 flex overflow-hidden min-h-0">
        <LeftLibraryPanel />
        <main className="flex-1 flex overflow-hidden min-w-0">
          {(viewMode === "2d" || viewMode === "split") && (
            <div className={viewMode === "split" ? "w-1/2 h-full border-r border-slate-300 dark:border-slate-700" : "w-full h-full"}>
              <Canvas2D />
            </div>
          )}
          {(viewMode === "3d" || viewMode === "split") && (
            <div className={viewMode === "split" ? "w-1/2 h-full" : "w-full h-full"}>
              <Studio3D />
            </div>
          )}
        </main>
        {activeDrawer === "generator" && <PlanGeneratorPanel />}
        {activeDrawer === "converter" && <DrawingConverterPanel />}
        {activeDrawer === "compliance" && <CompliancePanel />}
        {activeDrawer === "vastu" && <VastuPanel />}
        {activeDrawer === "export" && <ExportModal />}
        <RightInspectorPanel />
      </div>
      <BottomStatusBar />
    </div>
  );
}

export default App;
