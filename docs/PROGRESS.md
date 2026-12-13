# Progress

## Done
- S1 Step 1-3: deps, config, layout; FastAPI /health; Alembic schemas; seed in staging.naukri_seed;
  etl/transform.py KDD steps; seed 1,301 -> 1,276 postings, 33 cities
- S2 Step 1: Naukri and AmbitionBox both block Claude agents in robots.txt -> not scraped
- S2 Step 2: etl/scrapers/adzuna.py (Adzuna API, country in); 24/25 calls used, 25th spare,
  all pages cached in data/raw/adzuna/ with call ledger; staging.adzuna_jobs 1,135 unique rows;
  migration 0003 adds posted/scrape date + date_is_approximate (seed = 2026-04-10, approximate)
- S2 Step 3: new steps filter_recent_postings, extract_skills_from_text (seed skills >=5 +
  emerging_skills.csv - text_noise.csv); `python -m etl.transform` runs both sources.
  Adzuna 1,135 -> 1,106 (29 > 365 days) -> 1,038 after dedup; seed unchanged at 1,276.
  extract_experience_from_text: years found for 275/1,106 Adzuna postings, rest bucket 'unknown'.
  pytest 10 pass, ruff clean

## Next (session 3)
- Warehouse DDL in warehouse/sql/ (star schema, bridge_job_skill, bridge_job_location, dim_source)
- etl/load.py: both sources -> dimensions, fact, bridges; seed dates used at quarter level only
- Time trends as share of postings per quarter, not raw counts
- FIRST: user puts the CSV of Kaggle "AI and ML Job Postings (Weekly Updated)"
  (mannacharya/ai-job-listings-bi-weekly-updated, CC0, v6) in data/seed/; count India rows
  (country/location columns); > 100 -> add as 3rd source, else stay with two sources

## Open issues
- 831 Adzuna postings have experience bucket 'unknown' (no years in truncated description)
- Adzuna descriptions truncated to ~500 chars: 92 postings with no skill found
- 408 Adzuna postings have no city (397 say only "India") -> Unspecified
- Adzuna dates skewed: 68% in 2026 Q4 (expired listings vanish)
- Cross-source duplicates (same job on seed and Adzuna) not checked yet
- Only 26% of Adzuna postings have salary
- 6 seed postings with no city; 2 with no experience
- Postgres password appeared once in session 1 tool output; consider rotating
