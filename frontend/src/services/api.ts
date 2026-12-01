import type { BoundaryRecord, CoverageSummary, Overview, Permission, Site } from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";
const API_ROOT = API_BASE.replace(/\/api\/v1\/?$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      // Keep the HTTP status when the server does not return JSON.
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => fetch(`${API_ROOT}/health/ready`).then(async (response) => {
    const body = await response.json();
    if (!response.ok) throw new Error(body.reason ?? `Health check failed (${response.status})`);
    return body as { status: string };
  }),
  overview: () => request<Overview>("/overview"),
  sites: () => request<Site[]>("/sites"),
  createSite: (payload: { name: string; commodity?: string }) =>
    request<Site>("/sites", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }),
  boundaries: () => request<BoundaryRecord[]>("/boundaries"),
  permissions: () => request<Permission[]>("/permissions"),
  createPermission: (payload: Record<string, unknown>) =>
    request<Permission>("/permissions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }),
  observations: () => request<Array<Record<string, unknown>>>("/observations"),
  availability: (siteId: string) => request<Record<string, unknown>>(`/observations/availability/${siteId}`),
  results: () => request<Array<Record<string, unknown>>>("/monitoring/results"),
  annualMetrics: () => request<Array<{ year: number; candidate_count: number }>>("/analytics/annual"),
  reports: () => request<Array<Record<string, unknown>>>("/reports"),
  diagnostics: () => request<Record<string, unknown>>("/diagnostics"),
  coverageSummary: () => request<CoverageSummary>("/diagnostics/coverage"),
  visualExplorer: () => request<Record<string, unknown>>("/diagnostics/visual-explorer"),
  saveManualBoundary: (payload: Record<string, unknown>) =>
    request<BoundaryRecord>("/boundaries/manual", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  importBoundary: (form: FormData) =>
    request<BoundaryRecord>("/boundaries/import", { method: "POST", body: form }),
};

export { API_BASE };
