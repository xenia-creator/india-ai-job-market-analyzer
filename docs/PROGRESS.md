# Progress

## Done
- S1: deps, config, layout; FastAPI /health; Alembic schemas; seed in staging.naukri_seed;
  etl/transform.py KDD steps; seed 1,301 -> 1,276 postings
- S2: Naukri/AmbitionBox block Claude in robots.txt -> Adzuna API (24/25 calls, cached);
  staging.adzuna_jobs 1,135 -> 1,038 clean; text skill + experience extraction
- S3 Step 1: Kaggle aijobs_dataset.csv has 88 India rows (< 100) -> skipped, two sources;
  star schema in docs/star_schema.md (mermaid + DDL)
- S3 Step 2: warehouse/sql/001_star_schema.sql + migration 0004 (7 dims, fact, 2 bridges);
  etl/entity_resolution.py: 1,268 raw company names -> 1,213 entities; company_overrides.csv,
  staffing_agencies.csv (19 recruiters, dim_company.is_staffing_agency)
- S3 Step 3: new transform step clean_salary; etl/load.py (`python -m etl.load`), re-runnable.
  Rows: fact 2,314 (seed 1,276 + Adzuna 1,038, matches clean counts), dim_company 1,213,
  dim_skill 1,487, dim_location 44, dim_date 360, bridge_job_skill 12,408,
  bridge_job_location 3,163. Bridges rebuilt each load; unused skills removed
- S3 Step 4: 64 noise terms + 10 aliases; category rules extended: 'other' 21% -> 7.7% of
  job-skill links (787 of 1,487 skills, all rare). pytest 19 pass, ruff clean

## Next (session 4)
- OLAP: cube SQL in warehouse/sql/ (roll up, drill down, slice, dice, pivot), always
  COUNT(DISTINCT job_key); full cube vs iceberg cube; materialized views
- Time trends as each quarter's share of postings; seed dates at quarter level only
- FastAPI endpoints for cubes

## Open issues
- Long tail of rare 'other' skills (veeva, snowpipe, ...) - fine for mining with min support
- 87 postings have no skills; 831 Adzuna postings experience 'unknown'
- 380 postings with location Unspecified (mostly Adzuna "India" only)
- Adzuna dates skewed: most in 2026 Q4 (expired listings vanish)
- Cross-source duplicates (same job on seed and Adzuna) not checked
- Only 267 Adzuna postings have salary; salary_is_predicted false for all
- Company overrides: only 2 manual fixes; exact-core merges (e.g. Krazy Mantra IT/HR) unchecked
- Postgres password appeared once in session 1 tool output; consider rotating
