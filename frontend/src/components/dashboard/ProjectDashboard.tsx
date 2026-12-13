import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Plus,
  Upload,
  Sparkles,
  Search,
  Copy,
  Trash2,
  FolderOpen,
  History,
  LogOut,
  Languages,
} from "lucide-react";
import { api } from "../../lib/api";
import { useAuthStore } from "../../store/useAuthStore";
import { useProjectStore } from "../../store/useProjectStore";

export const ProjectDashboard: React.FC = () => {
  const { t, i18n } = useTranslation();
  const { user, logout } = useAuthStore();
  const { openProject, setActiveDrawer } = useProjectStore();

  const [projects, setProjects] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [revisionsModal, setRevisionsModal] = useState<{ projectId: string; items: any[] } | null>(null);

  const loadProjects = async () => {
    setLoading(true);
    try {
      const data = await api.listProjects(search || undefined, typeFilter || undefined);
      setProjects(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProjects();
  }, [search, typeFilter]);

  const handleCreate = async (method: "generated" | "uploaded" | "manual") => {
    const name = window.prompt("Enter project name:", method === "generated" ? "Chennai 3BHK Residence" : "New Building Plan");
    if (!name) return;

    let geometry = undefined;
    if (method === "generated") {
      const gen = await api.generatePlans({
        plot_width: 40,
        plot_length: 60,
        unit: "ft",
        bedrooms: 3,
        bathrooms: 2,
        road_width: 30,
        floors: 1,
        project_name: name,
      });
      if (gen.feasible && gen.alternatives?.[0]) {
        geometry = gen.alternatives[0].model;
      }
    }

    const created = await api.createProject({
      name,
      creation_method: method,
      geometry,
    });
    await openProject(created.id);
    if (method === "generated") setActiveDrawer("generator");
    if (method === "uploaded") setActiveDrawer("converter");
  };

  const handleDuplicate = async (id: string) => {
    await api.duplicateProject(id);
    loadProjects();
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm("Delete this project?")) return;
    await api.deleteProject(id);
    loadProjects();
  };

  const openRevisions = async (id: string) => {
    const revs = await api.listRevisions(id);
    setRevisionsModal({ projectId: id, items: revs });
  };

  const restoreRev = async (projectId: string, revNo: number) => {
    await api.restoreRevision(projectId, revNo);
    setRevisionsModal(null);
    await openProject(projectId);
  };

  const toggleLanguage = () => {
    const next = i18n.language === "ta" ? "en" : "ta";
    i18n.changeLanguage(next);
    localStorage.setItem("vastucad_lang", next);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Header */}
      <header className="bg-slate-900 text-white px-6 py-4 flex items-center justify-between border-b border-slate-800">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-teal-600 flex items-center justify-center font-bold text-lg">V</div>
          <div>
            <h1 className="text-lg font-bold tracking-tight">VastuCAD</h1>
            <p className="text-xs text-slate-400">{t("app.tagline")}</p>
          </div>
        </div>

        <div className="flex items-center gap-3 text-xs">
          <span className="text-slate-300 hidden sm:inline">{user?.full_name}</span>
          <button onClick={toggleLanguage} className="flex items-center gap-1 px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700">
            <Languages className="w-3.5 h-3.5" />
            <span>{i18n.language === "ta" ? "English" : "தமிழ்"}</span>
          </button>
          <button onClick={logout} className="flex items-center gap-1 px-3 py-1.5 rounded-md bg-slate-800 hover:bg-red-700">
            <LogOut className="w-3.5 h-3.5" />
            <span>Logout</span>
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl w-full mx-auto px-6 py-8 flex-1 space-y-6">
        {/* Primary Creation Methods */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <button
            onClick={() => handleCreate("generated")}
            className="p-5 rounded-xl bg-teal-700 hover:bg-teal-800 text-white text-left shadow-sm transition flex items-start gap-4"
          >
            <Sparkles className="w-7 h-7 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-base">{t("dashboard.generateNew")}</div>
              <div className="text-xs text-teal-100 mt-1">
                OR-Tools CP-SAT + Vastu + Tamil Nadu CDBR constraint solver
              </div>
            </div>
          </button>

          <button
            onClick={() => handleCreate("uploaded")}
            className="p-5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-left shadow-sm transition flex items-start gap-4"
          >
            <Upload className="w-7 h-7 shrink-0 mt-0.5 text-teal-400" />
            <div>
              <div className="font-semibold text-base">{t("dashboard.uploadExisting")}</div>
              <div className="text-xs text-slate-300 mt-1">
                Convert JPG, PNG, PDF, SVG, DXF sketches into editable CAD
              </div>
            </div>
          </button>

          <button
            onClick={() => handleCreate("manual")}
            className="p-5 rounded-xl bg-white hover:bg-slate-100 text-slate-900 border border-slate-200 text-left shadow-sm transition flex items-start gap-4"
          >
            <Plus className="w-7 h-7 shrink-0 mt-0.5 text-teal-600" />
            <div>
              <div className="font-semibold text-base">{t("dashboard.blankProject")}</div>
              <div className="text-xs text-slate-500 mt-1">
                Start from a blank plot in the 2D/3D architectural workspace
              </div>
            </div>
          </button>
        </div>

        {/* Search & Filter */}
        <div className="flex flex-col sm:flex-row gap-3 items-center justify-between">
          <h2 className="text-lg font-bold text-slate-800">{t("dashboard.title")}</h2>
          <div className="flex gap-2 w-full sm:w-auto">
            <div className="relative flex-1 sm:w-64">
              <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={t("dashboard.searchPlaceholder")}
                className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg"
              />
            </div>
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="px-3 py-2 text-sm bg-white border border-slate-200 rounded-lg"
            >
              <option value="">{t("dashboard.allTypes")}</option>
              <option value="residential_house">Residential House</option>
              <option value="villa">Villa</option>
              <option value="apartment">Apartment</option>
              <option value="commercial">Commercial</option>
              <option value="office">Office</option>
              <option value="factory">Factory / Industrial</option>
              <option value="school">School / College</option>
              <option value="hospital">Hospital</option>
            </select>
          </div>
        </div>

        {/* Project Cards */}
        {loading ? (
          <div className="text-center py-12 text-slate-500">{t("app.loading")}</div>
        ) : projects.length === 0 ? (
          <div className="text-center py-16 bg-white rounded-xl border border-slate-200 text-slate-500 text-sm">
            {t("dashboard.noProjects")}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {projects.map((p) => (
              <div key={p.id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="font-semibold text-slate-900">{p.name}</h3>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-medium">
                      Rev {p.current_revision}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-1 capitalize">
                    {p.building_type.replace("_", " ")} • {p.local_body.toUpperCase()} • {p.location}
                  </div>
                  {p.compliance_summary?.overall_status && (
                    <div className="mt-2 text-[11px] font-medium text-teal-700">
                      {p.compliance_summary.overall_status}
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-1.5 pt-2 border-t border-slate-100 text-xs">
                  <button
                    onClick={() => openProject(p.id)}
                    className="flex-1 py-1.5 px-3 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-medium flex items-center justify-center gap-1"
                  >
                    <FolderOpen className="w-3.5 h-3.5" /> {t("dashboard.openStudio")}
                  </button>
                  <button
                    onClick={() => openRevisions(p.id)}
                    title={t("dashboard.revisions")}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50"
                  >
                    <History className="w-4 h-4 text-slate-600" />
                  </button>
                  <button
                    onClick={() => handleDuplicate(p.id)}
                    title={t("app.duplicate")}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50"
                  >
                    <Copy className="w-4 h-4 text-slate-600" />
                  </button>
                  <button
                    onClick={() => handleDelete(p.id)}
                    title={t("app.delete")}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-red-50"
                  >
                    <Trash2 className="w-4 h-4 text-red-600" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      {/* Revisions Modal */}
      {revisionsModal && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-md w-full p-5 space-y-3 shadow-xl">
            <div className="flex items-center justify-between font-semibold">
              <span>Revision History</span>
              <button onClick={() => setRevisionsModal(null)} className="text-xs text-slate-500">Close</button>
            </div>
            <div className="max-h-72 overflow-y-auto space-y-2 text-xs">
              {revisionsModal.items.map((r) => (
                <div key={r.id} className="flex items-center justify-between p-2.5 rounded border">
                  <div>
                    <div className="font-semibold">Revision #{r.revision_number}</div>
                    <div className="text-slate-500">{r.note}</div>
                  </div>
                  <button
                    onClick={() => restoreRev(revisionsModal.projectId, r.revision_number)}
                    className="px-2.5 py-1 rounded bg-teal-600 text-white font-medium"
                  >
                    Restore
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
