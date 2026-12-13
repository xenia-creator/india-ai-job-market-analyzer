// Response shapes of the FastAPI backend (backend/app/schemas).

export type Dimension = "location" | "date" | "role" | "experience" | "skill";
export type Measure =
  | "postings"
  | "salary_postings"
  | "avg_salary"
  | "rated_postings"
  | "avg_rating"
  | "skill_links";
export type Scope = "ALL" | "AI & ML" | "Data";

export interface OlapQuery {
  levels: Partial<Record<Dimension, string>>;
  filters: Record<string, string[]>;
  exclude_agencies: boolean;
}

export type CellValue = string | number | null;

export interface OlapResult {
  operation: string;
  cube: string;
  query: OlapQuery;
  columns: string[];
  rows: Record<string, CellValue>[];
}

export interface PivotResult {
  cube: string;
  query: OlapQuery;
  row_level: string;
  column_level: string;
  measure: Measure;
  row_headers: string[];
  column_headers: string[];
  cells: (number | null)[][];
}

export interface CubeInfo {
  name: string;
  description: string;
  cuboids: number;
  cells: number;
}

export interface PenetrationRow {
  quarter: string;
  role_family: string;
  role: string;
  skill_category: string;
  mentioning: number;
  postings: number;
  share: number;
  share_excl_genai_query: number | null;
  is_query_biased: boolean;
  dominant_source: string;
}

export interface RoleShareRow {
  quarter: string;
  role: string;
  postings: number;
  quarter_postings: number;
  share: number;
  is_query_biased: boolean;
  dominant_source: string;
  search_queries: string | null;
}

export interface TrendResult<T> {
  metric: string;
  caveat: string;
  rows: T[];
}

export interface ValidationRun {
  algorithm: string;
  min_support: number;
  itemsets: number;
  runtime_ms: number;
  matches_own: boolean;
}

export interface Itemset {
  items: string[];
  size: number;
  support: number;
  support_count: number;
}

export interface Rule {
  antecedent: string[];
  consequent: string[];
  support: number;
  confidence: number;
  lift: number;
}

export interface RulesResult {
  scope: Scope;
  min_support: number;
  min_confidence: number;
  min_lift: number;
  total_rules: number;
  umbrella_only_rules: number;
  rules: Rule[];
}

export interface KScore {
  k: number;
  silhouette: number;
  silhouette_std: number;
  ari_vs_role: number;
  ari_std: number;
  n_seeds: number;
  is_chosen: boolean;
}

export interface DistinctiveTerm {
  skill: string;
  share_in: number;
  share_out: number;
}

export interface Cluster {
  cluster_id: number;
  name: string;
  name_terms: string[];
  distinctive_terms: DistinctiveTerm[];
  label: string;
  size: number;
  top_terms: string[];
  dominant_role: string;
  role_purity: number;
}

export interface ClusteringResult {
  k: number;
  silhouette: number;
  ari_vs_role: number;
  random_state: number | null;
  seeds: number[];
  preferred_k: number | null;
  ari_tolerance: number | null;
  k_selection: KScore[];
  clusters: Cluster[];
}

export interface SkillWeight {
  skill: string;
  share: number;
}

export interface SupportingRule extends Rule {
  scope: string;
}

export interface RoleMatch {
  role: string;
  role_family: string;
  role_postings: number;
  score: number;
  coverage: number;
  matched_skills: SkillWeight[];
  missing_skills: SkillWeight[];
  rules: SupportingRule[];
}

export interface ResumeAnalysis {
  skills: string[];
  matches: RoleMatch[];
  excluded_roles: { role: string; postings: number }[];
  min_role_postings: number;
}

export interface PipelineStep {
  source: string;
  step_order: number;
  step: string;
  stage: "selection" | "cleaning" | "transformation";
  rows_in: number;
  rows_out: number;
  details: string;
}

export interface PipelineSummary {
  steps: PipelineStep[];
  sources: { source: string; source_type: string; licence: string | null; postings: number }[];
  warehouse: Record<string, number>;
  mining: Record<string, number>;
}
