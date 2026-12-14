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

// DAV statistics (GET /stats, saved by analysis/dav_analysis.ipynb)
export interface HistBin {
  from: number;
  label: string;
  count: number;
}

export interface BoxStats {
  group: string;
  n: number;
  min: number;
  q1: number;
  median: number;
  q3: number;
  max: number;
  mean: number;
  iqr: number;
  lower_fence: number;
  upper_fence: number;
  whisker_low: number;
  whisker_high: number;
  outliers: number[];
}

export interface NamedCount {
  name: string;
  postings: number;
}

export interface TestBase {
  test: string;
  h0: string;
  h1: string;
  n: number;
  statistic_name: string;
  statistic: number;
  p_value: number;
  reject_h0: boolean;
  conclusion: string;
  excluded_note: string;
}

export interface StatsResult {
  generated_at: string;
  salary_n: number;
  salary_unit: string;
  roles: string[];
  regions: string[];
  descriptive: {
    postings_total: number;
    postings_by_role: NamedCount[];
    postings_by_source: NamedCount[];
    postings_by_quarter: NamedCount[];
    salary_overall: Omit<BoxStats, "group" | "whisker_low" | "whisker_high" | "outliers">;
    experience_known: number;
  };
  salary_histogram: Record<string, HistBin[]>;
  experience_histogram: Record<string, HistBin[]>;
  salary_box_by_role: BoxStats[];
  salary_box_by_region: BoxStats[];
  median_salary_by_band: Record<string, { band: string; n: number; median: number | null }[]>;
  scatter: [number, number, string][];
  trend_lines: Record<string, { n: number; slope: number | null; intercept: number | null; too_few: boolean }>;
  min_trend_n: number;
  skill_category_heatmap: { roles: string[]; categories: string[]; cells: [number, number, number][] };
  top_cities: Record<string, NamedCount[]>;
  tests: {
    spearman: TestBase & { trend_line: { slope: number; intercept: number } };
    kruskal: TestBase & {
      df: number;
      effect_size_epsilon2: number;
      medians: { role: string; n: number; median: number }[];
    };
    chi_square: TestBase & {
      df: number;
      cramers_v: number;
      cells_expected_below_5: number;
      cells_total: number;
      roles: string[];
      regions: string[];
      observed: number[][];
      expected: number[][];
    };
  };
  outliers: Omit<BoxStats, "group" | "outliers"> & {
    n_low: number;
    n_high: number;
    n_outliers: number;
    outliers: { salary_lpa: number; role: string; source: string }[];
  };
}
