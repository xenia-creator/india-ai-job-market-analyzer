# CLAUDE.md

Read this file at the start of every session. Then read `docs/PROGRESS.md` to see where we are. Do not read other docs unless the session prompt asks for them.

## Project

**AI/ML Job Market Analyzer (India)**: a KDD semester project (BMSCE, 5th sem, Knowledge Discovery course).

Problem: the AI/ML job market in India changes faster than students can track, and the data is scattered across job portals in inconsistent formats. We apply the full KDD process (integration, cleaning, selection, transformation, mining, evaluation) to job postings from multiple sources, build a star schema data warehouse with OLAP cubes, mine frequent skill patterns, and match a user's resume against role skill profiles.

The examiner grades this against the KDD syllabus. Every feature must map visibly to a syllabus concept and be explainable in a viva:
1. KDD process and data preprocessing
2. Data warehouse, star schema, data warehouse models
3. OLAP operations: roll up, drill down, slice, dice, pivot
4. Data cube computation: full cube, iceberg cube, materialized views
5. Frequent pattern mining: Apriori, FP growth, support, confidence, lift
6. Clustering of roles

## Stack (fixed, do not change without asking)

1. Python 3.14, virtual env in `.venv`, dependencies in `requirements.txt` and `requirements-dev.txt` (pinned versions)
2. Backend: FastAPI, Pydantic v2, pydantic-settings for config
3. Database: local PostgreSQL (installed on the Mac, managed with pgAdmin, no Docker), database `jobmarket`, connection string in `.env` as `DATABASE_URL`, SQLAlchemy 2.x, Alembic migrations
4. ORM for app tables only. Warehouse and cube queries use SQLAlchemy Core or raw SQL files in `warehouse/sql/`
5. Scraping: requests + BeautifulSoup, Selenium only where a page needs JavaScript
6. Mining: pandas, mlxtend (validated against our own Apriori), scikit-learn, rapidfuzz for entity resolution
7. Frontend: React + Vite + TypeScript, ECharts for charts, plain CSS with design tokens. No UI component library.
8. Tooling: ruff (lint and format), pytest

## Repository layout

```
backend/app/          FastAPI app
  api/                routers (one file per feature)
  core/               config, logging
  db/                 engine, session, ORM models (schema `app`)
  schemas/            Pydantic models
  services/           business logic (olap, mining, resume)
etl/
  scrapers/           one module per source
  extract.py transform.py load.py
warehouse/sql/        DDL, views, cube SQL (numbered: 001_..., 002_...)
mining/               pattern mining and clustering
frontend/             React app
data/raw/             raw scraped files and HTML cache (gitignored)
data/seed/            indian_jobs.csv (original Naukri scrape, 1,301 rows)
docs/                 PROGRESS.md, DECISIONS.md
tests/
```

## Database: three Postgres schemas

1. `staging`: raw data as extracted, one table per source, never edited by hand
2. `warehouse`: cleaned star schema. Fact: `fact_job_posting`. Dimensions: `dim_date`, `dim_location`, `dim_company`, `dim_role`, `dim_experience`, `dim_source`, `dim_skill`. Bridges: `bridge_job_skill` (jobs and skills are many to many), `bridge_job_location` (a job can be listed in several cities). In all cubes, count postings with `COUNT(DISTINCT job_key)` so a job listed in 3 cities is counted once when rolling up to state or all India
3. `app`: scrape runs, upload logs

The flow staging to warehouse IS the KDD preprocessing. Keep each step a separate, named, logged function so it can be shown in the viva.

## Known data facts (seed file)

1. 1,301 Naukri postings, 14 columns, no posting date, no salary, no source column
2. Locations are multi valued and messy (bangalore/bengaluru, gurgaon/gurugram, "hybrid - pune", "(all areas)")
3. `role_category` is 32% "other"
4. `minimumExperience`/`maximumExperience` are 30% null but recoverable from `experience` ("3-7 Yrs")
5. `skills_list`, `all_skills`, `skill_set` overlap and are stored as strings
6. 1,632 unique skills with noise ("data", "analytical") and aliases (ml / machine learning)

## Rules

1. Work in steps. At every STOP, write a SHORT report and wait. Hard limit: 15 lines.
   ## Step N
   Done: 3 to 5 bullets, one line each
   Decisions: only ones that change the data model, the results or the cost of later work. One line each: option you recommend + one alternative. Max 3.
   Questions: only if blocked.
   No tables, no file lists, no code, no samples unless I ask. Max 3 sample rows if needed.
2. Decide small things yourself (naming, file placement, config style, minor defaults) using common practice. Log them in docs/DECISIONS.md, don't ask me.
3. Log every accepted decision in `docs/DECISIONS.md` (one line: date, decision, reason).
4. At the end of a session, update `docs/PROGRESS.md`: what is done, what is next, open issues. Keep it under 40 lines.
5. Token discipline: never print or read whole data files. Use `head`, `wc -l`, or pandas `.info()` / `.head()`. Do not re-read files you already read this session. Keep reports short.
6. Scraping ethics: public pages only, no LinkedIn scraping, respect robots.txt, at least 2 seconds between requests, cache raw HTML in `data/raw/` so we never re-fetch the same page.
7. Resumes: extract skills in memory, never store the uploaded file or personal details.
8. Secrets only in `.env` (gitignored). Commit `.env.example`.
9. Commit after each accepted step with a clear message (`feat:`, `fix:`, `chore:`, `docs:`). Do not push.
10. Write code a student can explain: small functions, clear names, docstrings on anything KDD related saying which KDD step or syllabus concept it implements.

## Commands

```
source .venv/bin/activate
uvicorn backend.app.main:app --reload   # API on :8000
alembic upgrade head
pytest -q
ruff check . && ruff format .
cd frontend && npm run dev              # UI on :5173
```
