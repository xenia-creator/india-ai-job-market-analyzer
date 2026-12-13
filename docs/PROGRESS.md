# Progress

## Done
- S1: deps, config, layout; FastAPI /health; Alembic schemas; seed in staging.naukri_seed;
  etl/transform.py KDD steps; seed 1,301 -> 1,276 postings
- S2: Naukri/AmbitionBox block Claude in robots.txt -> Adzuna API (cached);
  staging.adzuna_jobs 1,135 -> 1,038 clean; text skill + experience extraction
- S3: star schema (warehouse/sql/001, migration 0004); entity resolution with overrides and
  staffing agencies; etl/load.py re-runnable upsert load; skill noise/aliases/categories
- S3b: third source naukri_hf (HF Naukri 'data scientist' dataset, CC BY-NC 4.0), migration
  0005. New steps: select_posting_window (>= 2024-07-01), skills_from_tags,
  parse_salary_text (Lacs PA), select_in_scope_roles (AI & ML + Data families only).
  365-day filter Adzuna-only. dim_company rating/review_count (AmbitionBox, 1,870 rated);
  is_staffing_agency = hand list OR consultant flag (404). Fuzzy threshold 92 -> 95.
  Warehouse: fact 9,453 (seed 1,213, Adzuna 957, HF 7,283 = 77%); dates 2024-07-01 ..
  2026-12-13; roles: data eng 41%, analytics 22%, data sci 17%, AI & ML 20%; salary on
  1,191 postings; dim_company 3,614, dim_skill 4,821, dim_location 70. pytest 30 pass

## Next (session 4)
- OLAP: cube SQL in warehouse/sql/ (roll up, drill down, slice, dice, pivot), always
  COUNT(DISTINCT job_key); full cube vs iceberg cube; materialized views
- Time trends as each quarter's share of postings; seed dates at quarter level only
- FastAPI endpoints for cubes

## Open issues
- naukri_hf is 77% of facts (one 'data scientist' search): always compare by share
- Time gap: no postings 2025-01 .. 2025-11 (HF ends 2024-12, Adzuna starts 2025-12)
- Seed has no salary; salary cubes rest on naukri_hf (939) + Adzuna (252)
- Skill long tail (4,821 skills, many used once) - use min support in mining
- 87+ postings without skills; 831 Adzuna experience 'unknown'; ~1,000 without city
- Cross-source duplicates not checked; bare 'Analyst' titles (113) dropped as out of scope
- Postgres password appeared once in session 1 tool output; consider rotating
