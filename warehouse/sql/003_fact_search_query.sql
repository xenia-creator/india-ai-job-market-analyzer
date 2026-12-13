-- 003_fact_search_query.sql
-- Degenerate dimension: the search query that collected a posting (data lineage).
-- Adzuna: one of our 6 queries; naukri_hf: "data scientist"; seed: unknown (NULL).
-- Used to flag selection bias in time trends (a quarter collected by role-targeted
-- searches over-represents those roles and their skills).
ALTER TABLE warehouse.fact_job_posting ADD COLUMN IF NOT EXISTS search_query text;
