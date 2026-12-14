// Thin fetch wrapper. All calls go to /api, which Vite proxies to FastAPI on :8000.
import type {
  ClusteringResult,
  CubeInfo,
  Dimension,
  Itemset,
  Measure,
  OlapQuery,
  OlapResult,
  PenetrationRow,
  PipelineSummary,
  PivotResult,
  ResumeAnalysis,
  RoleShareRow,
  RulesResult,
  Scope,
  StatsResult,
  TrendResult,
  ValidationRun,
} from "./types";

const BASE = "/api";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, init);
  } catch {
    throw new ApiError(0, "The API is not reachable. Is uvicorn running on port 8000?");
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    if (response.status >= 500 && response.status !== 503) {
      detail = "The API failed. Is the database running and is uvicorn on port 8000?";
    }
    throw new ApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  // OLAP
  query: (query: OlapQuery) => post<OlapResult>("/olap/query", query),
  rollUp: (query: OlapQuery, dimension: Dimension) =>
    post<OlapResult>("/olap/roll-up", { query, dimension }),
  drillDown: (query: OlapQuery, dimension: Dimension) =>
    post<OlapResult>("/olap/drill-down", { query, dimension }),
  slice: (query: OlapQuery, level: string, value: string) =>
    post<OlapResult>("/olap/slice", { query, level, value }),
  dice: (query: OlapQuery, filters: Record<string, string[]>) =>
    post<OlapResult>("/olap/dice", { query, filters }),
  pivot: (query: OlapQuery, rows: Dimension, columns: Dimension, measure: Measure) =>
    post<PivotResult>("/olap/pivot", { query, rows, columns, measure }),
  cubes: () => request<CubeInfo[]>("/olap/cubes"),
  skillPenetration: (role: string, skillCategory: string | null, excludeAgencies: boolean) =>
    request<TrendResult<PenetrationRow>>(
      "/olap/trends/skill-penetration" +
        qs({ role, skill_category: skillCategory, exclude_agencies: excludeAgencies }),
    ),
  roleShare: (excludeAgencies: boolean) =>
    request<TrendResult<RoleShareRow>>(
      "/olap/trends/role-share" + qs({ exclude_agencies: excludeAgencies }),
    ),

  // Mining
  validation: () => request<ValidationRun[]>("/mining/validation"),
  itemsets: (scope: Scope, minSize: number, limit: number) =>
    request<Itemset[]>("/mining/itemsets" + qs({ scope, min_size: minSize, limit })),
  rules: (
    scope: Scope,
    skill: string | null,
    minLift: number,
    limit: number,
    hideUmbrella = true,
  ) =>
    request<RulesResult>(
      "/mining/rules" +
        qs({ scope, skill, min_lift: minLift, limit, hide_umbrella: hideUmbrella }),
    ),
  clusters: () => request<ClusteringResult>("/mining/clusters"),

  // Resume (the file goes straight to the API; nothing is kept in the browser either)
  analyzeResume: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<ResumeAnalysis>("/resume/analyze", { method: "POST", body: form });
  },

  // KDD pipeline
  pipeline: () => request<PipelineSummary>("/pipeline"),

  // DAV statistics (precomputed by the analysis notebook)
  stats: () => request<StatsResult>("/stats"),
};
