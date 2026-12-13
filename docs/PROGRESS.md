# Progress

## Done
- Step 1: dependencies pinned (Python 3.14), config, layout (decisions logged)
- Step 2: FastAPI GET /health (DB check), Alembic 0001 schemas + 0002 staging.naukri_seed,
  seed loaded (1,301 rows) via `python -m etl.extract`, docs/data_profile.md,
  cleaning maps in etl/maps/ (drafted by `python -m etl.maps.build_draft_maps`)
- Step 3: etl/transform.py with 5 logged KDD steps (`python -m etl.transform`):
  parse_experience, clean_locations, normalise_skills, reclassify_roles, remove_duplicates.
  Seed result: 1,301 -> 1,276 postings, 33 cities, 1,563 canonical skills, 'other' 416 -> 20.
  pytest: /health + one test per step (6 pass); ruff clean

## Next
- Warehouse DDL in warehouse/sql/ (star schema + bridge_job_skill + bridge_job_location)
- etl/load.py: clean postings -> warehouse dimensions, fact, bridges
- Scrapers for further sources

## Open issues
- 6 postings have no city (only "india"/"remote"); how to store in bridge_job_location
- 2 postings have no experience at all (bucket NULL)
- Starlette warns httpx TestClient is deprecated in favour of httpx2
- Postgres password appeared once in session tool output; consider rotating
