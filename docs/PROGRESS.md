# Progress

## Done
- Step 1: dependencies pinned (Python 3.14), config, layout (decisions logged)
- Step 2: scaffold, FastAPI GET /health (DB check), Alembic 0001 schemas + 0002 staging.naukri_seed,
  seed loaded (1,301 rows) via `python -m etl.extract`, docs/data_profile.md,
  draft maps in etl/maps/ (location, skill + noise, role rules, experience patterns)

## Next
- Step 3: etl/transform.py preprocessing functions + pytest, ruff, commit

## Open issues
- exp_bucket in seed is inconsistent; recompute from parsed experience
- Postgres password appeared once in session tool output; consider rotating
