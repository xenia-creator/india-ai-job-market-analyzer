-- 020_mining_results.sql
-- Syllabus: frequent pattern mining (Apriori, FP-growth, support / confidence / lift),
-- clustering. Results of mining/run.py, rebuilt on every run (old rows deleted).
-- scope = 'ALL' or a role_family ('AI & ML', 'Data').

-- One row per algorithm run: thresholds, size of input, runtime, validation outcome.
CREATE TABLE warehouse.mining_run (
    run_id          serial PRIMARY KEY,
    task            text NOT NULL,            -- validation / itemsets / rules / clustering
    algorithm       text NOT NULL,            -- own_apriori, mlxtend_apriori, mlxtend_fpgrowth, kmeans
    scope           text NOT NULL,
    params          jsonb NOT NULL,           -- min_support, min_confidence, k, ...
    n_transactions  integer NOT NULL,
    result_count    integer NOT NULL,
    runtime_ms      numeric(10, 1),
    matches_own     boolean,                  -- same itemsets and supports as own_apriori
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE warehouse.mining_itemset (
    scope          text     NOT NULL,
    items          text[]   NOT NULL,         -- sorted skill names
    size           smallint NOT NULL,
    support        numeric(6, 4) NOT NULL,
    support_count  integer  NOT NULL,
    PRIMARY KEY (scope, items)
);

CREATE TABLE warehouse.mining_rule (
    scope        text   NOT NULL,
    antecedent   text[] NOT NULL,
    consequent   text[] NOT NULL,
    support      numeric(6, 4) NOT NULL,
    confidence   numeric(6, 4) NOT NULL,
    lift         numeric(8, 3) NOT NULL,
    PRIMARY KEY (scope, antecedent, consequent)
);
CREATE INDEX ix_mining_rule_antecedent ON warehouse.mining_rule USING gin (antecedent);

-- Silhouette and agreement with role labels for each k tried.
CREATE TABLE warehouse.mining_k_selection (
    k            smallint PRIMARY KEY,
    silhouette   numeric(6, 4) NOT NULL,
    ari_vs_role  numeric(6, 4) NOT NULL,
    is_chosen    boolean NOT NULL
);

CREATE TABLE warehouse.mining_cluster (
    cluster_id     smallint PRIMARY KEY,
    label          text     NOT NULL,         -- top 3 centroid terms
    size           integer  NOT NULL,
    top_terms      text[]   NOT NULL,
    dominant_role  text     NOT NULL,
    role_purity    numeric(5, 4) NOT NULL     -- share of the cluster in its dominant role
);

-- Cluster of each posting (postings with skills only).
CREATE TABLE warehouse.mining_job_cluster (
    job_key     integer  PRIMARY KEY REFERENCES warehouse.fact_job_posting ON DELETE CASCADE,
    cluster_id  smallint NOT NULL REFERENCES warehouse.mining_cluster ON DELETE CASCADE
);
CREATE INDEX ix_mining_job_cluster ON warehouse.mining_job_cluster (cluster_id);
