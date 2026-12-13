# Decisions

One line each: date | decision | reason

2026-12-13 | Postgres driver psycopg 3 (psycopg[binary]) | maintained, native SQLAlchemy 2.x support
2026-12-13 | Pin all later-phase packages now (selenium, mlxtend, scikit-learn, pypdf) | one stable environment
2026-12-13 | Alembic in migrations/ at repo root, alembic.ini at root | matches `alembic upgrade head` in CLAUDE.md
2026-12-13 | Ruff and pytest config in pyproject.toml | single config file
2026-12-13 | Resumes: PDF only via pypdf | enough for now, DOCX can be added later
2026-12-13 | Staging columns in snake_case (mapping in etl/extract.py) | SQL needs no quoting
2026-12-13 | Multi-city jobs: one fact row per job + bridge_job_location | fact grain stays one posting; mirrors bridge_job_skill
2026-12-13 | All cubes count postings with COUNT(DISTINCT job_key) | a job in 3 cities counts once at state / all-India level
2026-12-13 | Merge same title+company+description postings, union their locations | 25 rows are one job posted per city
2026-12-13 | work_mode: hybrid/remote if stated, else unspecified; hybrid on any token applies to the posting | data does not say onsite
2026-12-13 | Canonical skills use full names (machine learning, not ml) | readable in charts and viva
2026-12-13 | Role rules re-classify every row (word-boundary regexes), fall back to original label | consistent taxonomy for seed and scraped data
2026-12-13 | Experience buckets from min years: fresher 0-1, mid 2-5, senior 6+ | seed exp_bucket inconsistent
2026-12-13 | Commit map generator as etl/maps/build_draft_maps.py | shows how maps were drafted
2026-12-13 | Skills taken from skills_list | already a parsed list, same as all_skills/skill_set
2026-12-13 | Role rules: specialised roles (computer vision, generative ai, nlp) before ml / data science | sharper taxonomy for clustering
2026-12-13 | Postings with no city get one dim_location row "Unspecified"/"Unspecified" | keeps location cube totals equal to fact totals
2026-12-13 | Ignore Starlette httpx TestClient deprecation warning for now | harmless; switch to httpx2 when required
