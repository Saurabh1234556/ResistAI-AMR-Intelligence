import type {
  AnalysisPublic,
  AntibioticXaiResponse,
  BatchPredictionResponse,
  BatchPredictRequest,
  DatasetCatalogEntry,
  DatasetPublic,
  HealthResponse,
  OverviewResponse,
  PersistedPredictionPublic,
  PredictionRecord,
  ProjectPublic,
  ProjectReportPublic,
  PublicModelDetail,
  PublicModelSummary,
  ReportSummary,
  SinglePredictRequest,
  TokenResponse,
  UserPublic,
  XaiStabilityRow,
} from "@/types/api";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "/api";

export const TOKEN_STORAGE_KEY = "resistai_token";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function authHeaders(): Record<string, string> {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...authHeaders(),
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body && typeof body.detail === "string") {
        detail = body.detail;
      }
    } catch {
      // keep default status
    }
    throw new ApiError(detail, res.status);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export const resistAiApi = {
  getHealth: () => requestJson<HealthResponse>("/health"),
  listModels: (includeExploratory = true) =>
    requestJson<PublicModelSummary[]>(`/models?include_exploratory=${includeExploratory}`),
  getModelDetail: (antibiotic: string) =>
    requestJson<PublicModelDetail>(`/models/${encodeURIComponent(antibiotic)}`),
  predictSingle: (payload: SinglePredictRequest, projectId?: string | null) =>
    requestJson<PredictionRecord>(
      projectId ? `/predict?project_id=${encodeURIComponent(projectId)}` : "/predict",
      { method: "POST", body: JSON.stringify(payload) }
    ),
  predictBatch: (payload: BatchPredictRequest, projectId?: string | null) =>
    requestJson<BatchPredictionResponse>(
      projectId ? `/predict/batch?project_id=${encodeURIComponent(projectId)}` : "/predict/batch",
      { method: "POST", body: JSON.stringify(payload) }
    ),

  // Auth
  register: (email: string, password: string) =>
    requestJson<UserPublic>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  login: (email: string, password: string) =>
    requestJson<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  getMe: () => requestJson<UserPublic>("/auth/me"),

  // Projects
  listProjects: () => requestJson<ProjectPublic[]>("/projects"),
  createProject: (name: string, description = "") =>
    requestJson<ProjectPublic>("/projects", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    }),
  updateProject: (projectId: string, payload: { name?: string; description?: string; status?: string }) =>
    requestJson<ProjectPublic>(`/projects/${encodeURIComponent(projectId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProject: (projectId: string) =>
    requestJson<void>(`/projects/${encodeURIComponent(projectId)}`, { method: "DELETE" }),

  // Project Datasets
  listProjectDatasets: (projectId: string) =>
    requestJson<DatasetPublic[]>(`/projects/${encodeURIComponent(projectId)}/datasets`),
  uploadProjectDataset: (projectId: string, file: File, retainRawFile: boolean, name?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("retain_raw_file", String(retainRawFile));
    if (name) fd.append("name", name);
    return requestJson<DatasetPublic>(`/projects/${encodeURIComponent(projectId)}/datasets`, {
      method: "POST",
      body: fd,
    });
  },
  deleteDataset: (datasetId: string) =>
    requestJson<void>(`/datasets/${encodeURIComponent(datasetId)}`, { method: "DELETE" }),

  // Prediction & Analysis History
  listProjectPredictions: (projectId: string) =>
    requestJson<PersistedPredictionPublic[]>(`/projects/${encodeURIComponent(projectId)}/predictions`),
  deletePrediction: (predictionId: string) =>
    requestJson<void>(`/predictions/${encodeURIComponent(predictionId)}`, { method: "DELETE" }),
  listProjectAnalyses: (projectId: string) =>
    requestJson<AnalysisPublic[]>(`/projects/${encodeURIComponent(projectId)}/analyses`),
  runProjectAnalysis: (projectId: string, analysisType: string, catalogDatasetId: string) =>
    requestJson<AnalysisPublic>(`/projects/${encodeURIComponent(projectId)}/analyses`, {
      method: "POST",
      body: JSON.stringify({
        analysis_type: analysisType,
        catalog_dataset_id: catalogDatasetId,
        generate_report: true,
      }),
    }),
  listProjectReports: (projectId: string) =>
    requestJson<ProjectReportPublic[]>(`/projects/${encodeURIComponent(projectId)}/reports`),

  // XAI & Analytics
  getXaiOverview: () =>
    requestJson<{
      phase: string;
      fold_stability: XaiStabilityRow[];
      attribution_disclaimer: string;
    }>("/xai/overview"),
  getAntibioticXai: (antibiotic: string) =>
    requestJson<AntibioticXaiResponse>(`/xai/${encodeURIComponent(antibiotic)}`),
  listDatasets: () => requestJson<DatasetCatalogEntry[]>("/analytics/datasets"),
  getOverview: (datasetId: string) =>
    requestJson<OverviewResponse>(`/analytics/overview?dataset_id=${encodeURIComponent(datasetId)}`),
  getGenes: (datasetId: string, limit = 50) =>
    requestJson<{
      dataset_id: string;
      gene_prevalence: Record<string, unknown>[];
      top_gene_families: Record<string, unknown>[];
    }>(`/analytics/genes?dataset_id=${encodeURIComponent(datasetId)}&limit=${limit}`),
  getResistanceProfiles: (datasetId: string) =>
    requestJson<{
      dataset_id: string;
      class_summary: Record<string, unknown>[];
      samples_per_class: Record<string, unknown>[];
      multi_class_burden: Record<string, unknown>[];
    }>(`/analytics/resistance-profiles?dataset_id=${encodeURIComponent(datasetId)}`),
  getSpeciesComparison: (datasetId: string) =>
    requestJson<{
      dataset_id: string;
      eligible: boolean;
      reason: string;
      species_summary: Record<string, unknown>[];
    }>(`/analytics/species?dataset_id=${encodeURIComponent(datasetId)}`),
  getCooccurrence: (datasetId: string, minSupport = 3, fdrAlpha = 0.05) =>
    requestJson<{
      dataset_id: string;
      eligible: boolean;
      reason: string;
      n_samples: number;
      n_genes: number;
      total_tested_pairs: number;
      significant_edges_count: number;
      top_edges: Record<string, unknown>[];
    }>(
      `/analytics/cooccurrence?dataset_id=${encodeURIComponent(datasetId)}&min_support=${minSupport}&fdr_alpha=${fdrAlpha}`
    ),
  getSurveillance: (datasetId: string) =>
    requestJson<{
      dataset_id: string;
      temporal_eligible: boolean;
      temporal_reason: string;
      spatial_eligible: boolean;
      spatial_reason: string;
      yearly_summary: Record<string, unknown>[];
      location_summary: Record<string, unknown>[];
    }>(`/analytics/surveillance?dataset_id=${encodeURIComponent(datasetId)}`),
  listReports: () => requestJson<ReportSummary[]>("/analytics/reports"),
  getReportContent: (reportId: string) =>
    requestJson<{ id: string; name: string; content: string }>(
      `/analytics/reports/content?report_id=${encodeURIComponent(reportId)}`
    ),
};
