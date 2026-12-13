# Progress

## Done
- S1: deps, config, layout; FastAPI /health; Alembic schemas; seed in staging.naukri_seed;
  etl/transform.py KDD steps; seed 1,301 -> 1,276 postings
- S2: Naukri/AmbitionBox block Claude in robots.txt -> Adzuna API (cached);
  staging.adzuna_jobs 1,135 -> 1,038 clean; text skill + experience extraction
- S3: star schema (warehouse/sql/001, migration 0004); entity resolution with overrides and
  staffing agencies; etl/load.py re-runnable upsert load; skill noise/aliases/categories
- S3b: third source naukri_hf (HF Naukri 'data scientist' dataset, CC BY-NC 4.0), migration
  0005: 13,691 staged -> 10,436 in window (>= 2024-07-01) -> 9,941 clean.
  New steps select_posting_window, skills_from_tags; 365-day filter Adzuna-only.
  dim_company.rating/review_count from AmbitionBox (2,208 of 4,114 companies rated).
  Fuzzy threshold 92 -> 95. Warehouse: fact 12,255 (seed 1,276, Adzuna 1,038, HF 9,941),
  dates 2024-07-01 .. 2026-12-13, dim_skill 6,480, dim_location 70. pytest 25 pass

## Next (session 4)
- OLAP: cube SQL in warehouse/sql/ (roll up, drill down, slice, dice, pivot), always
  COUNT(DISTINCT job_key); full cube vs iceberg cube; materialized views
- Time trends as each quarter's share of postings; seed dates at quarter level only
- FastAPI endpoints for cubes

## Open issues
- naukri_hf dominates (81% of facts) and is from one 'data scientist' search: 25% role
  'other', 28% data engineering; compare sources by share, not count
- Time gap: no postings 2025-01 .. 2025-11 (HF ends 2024-12, Adzuna starts 2025-12)
- naukri_hf salary_text not parsed ("12-15 Lacs PA" in 1,203 kept rows); is_consultant
  (1,502 rows) not yet used for is_staffing_agency
- Skill long tail: 3,590 of 6,480 skills used once - use min support in mining
- 87+ postings without skills; 831 Adzuna experience 'unknown'; ~1,000 without city
- Cross-source duplicates not checked (103 title+company pairs appear in 2+ sources)
- Only 267 Adzuna postings have salary; salary_is_predicted false for all
- Postgres password appeared once in session 1 tool output; consider rotating
