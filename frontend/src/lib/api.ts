import { BuildingModel } from "../types/geometry";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

function getToken(): string | null {
  return localStorage.getItem("vastucad_token");
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json();
}

async function downloadBlob(path: string, body: unknown): Promise<Blob> {
  const token = getToken();
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let msg = `Export failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.blob();
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string; user: any }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: { email: string; password: string; full_name: string; organization_name: string }) =>
    request<{ access_token: string; user: any }>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => request<any>("/auth/me"),

  listProjects: (search?: string, buildingType?: string) => {
    const params = new URLSearchParams();
    if (search) params.set("search", search);
    if (buildingType) params.set("building_type", buildingType);
    const qs = params.toString();
    return request<any[]>(`/projects${qs ? `?${qs}` : ""}`);
  },
  createProject: (payload: any) =>
    request<any>("/projects", { method: "POST", body: JSON.stringify(payload) }),
  getProject: (id: string) => request<any>(`/projects/${id}`),
  updateProject: (id: string, payload: any) =>
    request<any>(`/projects/${id}`, { method: "PUT", body: JSON.stringify(payload) }),
  duplicateProject: (id: string) => request<any>(`/projects/${id}/duplicate`, { method: "POST" }),
  deleteProject: (id: string) => request<any>(`/projects/${id}`, { method: "DELETE" }),
  listRevisions: (id: string) => request<any[]>(`/projects/${id}/revisions`),
  restoreRevision: (id: string, rev: number) =>
    request<any>(`/projects/${id}/revisions/${rev}/restore`, { method: "POST" }),

  validateGeometry: (model: BuildingModel) =>
    request<any>("/geometry/validate", { method: "POST", body: JSON.stringify(model) }),
  generatePlans: (params: any) =>
    request<any>("/generate/plans", { method: "POST", body: JSON.stringify(params) }),
  parsePrompt: (prompt: string) =>
    request<any>("/generate/parse-prompt", { method: "POST", body: JSON.stringify({ prompt }) }),

  validateCompliance: (model: BuildingModel, ruleVersion = "2026.1") =>
    request<any>(`/compliance/validate?rule_version=${encodeURIComponent(ruleVersion)}`, {
      method: "POST",
      body: JSON.stringify(model),
    }),
  applyCorrection: (model: BuildingModel, correction: any) =>
    request<any>("/compliance/apply-correction", {
      method: "POST",
      body: JSON.stringify({ model, correction }),
    }),
  listRules: () => request<any[]>("/compliance/rules"),

  evaluateVastu: (model: BuildingModel, enabled = true) =>
    request<any>(`/vastu/evaluate?enabled=${enabled}`, { method: "POST", body: JSON.stringify(model) }),

  uploadAndConvert: (file: File, mmPerPixel?: number) => {
    const fd = new FormData();
    fd.append("file", file);
    if (mmPerPixel) fd.append("mm_per_pixel", String(mmPerPixel));
    return request<any>("/convert/upload-and-convert", { method: "POST", body: fd });
  },
  calibrateScale: (model: BuildingModel, pixelDistance: number, realDistanceMm: number) =>
    request<any>("/convert/calibrate", {
      method: "POST",
      body: JSON.stringify({ model, pixel_distance: pixelDistance, real_distance_mm: realDistanceMm }),
    }),

  interpretCommand: (command: string, language: string) =>
    request<any>("/ai/interpret", { method: "POST", body: JSON.stringify({ command, language }) }),

  exportFile: (format: "dxf" | "pdf" | "svg" | "png" | "glb" | "gltf" | "json", model: BuildingModel, sheetSize = "A3") => {
    const qs = format === "pdf" ? `?sheet_size=${sheetSize}` : "";
    return downloadBlob(`/exports/${format}${qs}`, model);
  },
  approvalChecklist: (model: BuildingModel) =>
    request<any>("/exports/approval-checklist", { method: "POST", body: JSON.stringify(model) }),
};
