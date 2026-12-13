import { create } from "zustand";
import { api } from "../lib/api";

interface AuthState {
  user: any | null;
  token: string | null;
  loading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: { email: string; password: string; full_name: string; organization_name: string }) => Promise<void>;
  logout: () => void;
  restoreSession: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: localStorage.getItem("vastucad_token"),
  loading: false,
  error: null,

  login: async (email, password) => {
    set({ loading: true, error: null });
    try {
      const res = await api.login(email, password);
      localStorage.setItem("vastucad_token", res.access_token);
      set({ user: res.user, token: res.access_token, loading: false });
    } catch (e: any) {
      set({ error: e.message || "Login failed", loading: false });
      throw e;
    }
  },

  register: async (payload) => {
    set({ loading: true, error: null });
    try {
      const res = await api.register(payload);
      localStorage.setItem("vastucad_token", res.access_token);
      set({ user: res.user, token: res.access_token, loading: false });
    } catch (e: any) {
      set({ error: e.message || "Registration failed", loading: false });
      throw e;
    }
  },

  logout: () => {
    localStorage.removeItem("vastucad_token");
    set({ user: null, token: null });
  },

  restoreSession: async () => {
    const token = localStorage.getItem("vastucad_token");
    if (!token) return;
    try {
      const user = await api.me();
      set({ user, token });
    } catch {
      localStorage.removeItem("vastucad_token");
      set({ user: null, token: null });
    }
  },
}));
