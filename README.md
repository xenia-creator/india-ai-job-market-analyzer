# AI/ML Job Market Analyzer (India)

A semester project for the Knowledge Discovery course (BMSCE, 5th semester), with a Data
Analytics and Visualization (DAV) add-on. It takes about 16,000 AI/ML and data job postings
in India from three sources and runs them through the full KDD process: integration,
cleaning, selection, transformation, mining and evaluation. The result is 9,453 clean
postings. On top of them the project builds:

- a star schema data warehouse in PostgreSQL, with OLAP cubes stored as materialized views
- frequent skill patterns: our own Apriori, checked against mlxtend apriori and FP-growth
- k-means clusters of roles by their skills
- a resume check that matches your skills against each role's skill profile
- statistics and hypothesis tests on salary, experience, role and region (DAV)

## Pages

| Page | What it shows | Syllabus link |
|---|---|---|
| Dashboard | Headline numbers, roles, cities, skills | Data warehouse |
| Trends | Role share and skill penetration by quarter | OLAP roll-up, time hierarchy |
| Cube Explorer | Roll up, drill down, slice, dice and pivot on the cube | OLAP, full and iceberg cubes |
| Skill Patterns | Frequent itemsets and association rules (support, confidence, lift) | Frequent pattern mining |
| Role Clusters | k-means clusters of postings by skills, how k was chosen | Clustering |
| Statistics | Distributions, comparisons, hypothesis tests, IQR outliers | DAV |
| Resume Check | Upload a PDF; skills are matched to roles in memory and the file is never stored | Application |
| KDD Pipeline | Rows in and out at each preprocessing step, per source | KDD process |

The DAV analysis is also a notebook, `analysis/dav_analysis.ipynb`. Its figures are in
`docs/dav/figures/`, its findings in `docs/dav/findings.md`, and a Tableau Public guide in
`docs/dav/tableau_guide.md`.

## Stack

Python 3.14, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL (local), pandas, mlxtend,
scikit-learn, scipy, rapidfuzz. Frontend: React + Vite + TypeScript, ECharts.

## Run it

You need PostgreSQL running locally with an empty database named `jobmarket`.

```
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                    # set DATABASE_URL (and Adzuna keys to fetch new data)
alembic upgrade head                    # schemas, tables, cube views

# data: put the source files in place first (see Data below)
python -m etl.extract                   # seed CSV and HF JSONL -> staging
python -m etl.scrapers.adzuna --load    # cached Adzuna JSON -> staging
python -m etl.load                      # KDD preprocessing -> star schema
python -m mining.run                    # Apriori, rules, clustering
python -m analysis.dav_stats            # statistics JSON for the Statistics page
python -m analysis.tableau_export       # optional: CSVs for Tableau (exports/tableau/)

uvicorn backend.app.main:app --reload   # API on :8000
cd frontend && npm install && npm run dev   # UI on :5173
```

Tests and lint: `pytest -q` and `ruff check . && ruff format .`.

## Data

The source data files are **not in this repository**. Put them in `data/seed/` yourself:

| Source | File | Where to get it |
|---|---|---|
| Naukri seed | `data/seed/indian_jobs.csv` | Original scrape of 1,301 Naukri postings (not redistributed) |
| Naukri HF | `data/seed/naukri_data_scientist.jsonl` | Hugging Face dataset [muhammetakkurt/naukri-jobs-dataset](https://huggingface.co/datasets/muhammetakkurt/naukri-jobs-dataset), licence CC BY-NC 4.0 (non-commercial, with attribution) |
| Adzuna | `data/raw/adzuna/` (cached API responses) | The official [Adzuna API](https://developer.adzuna.com/) (country `in`); set `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` in `.env`, then run `python -m etl.scrapers.adzuna --run` |

LinkedIn is not scraped. Naukri and AmbitionBox block automated agents in robots.txt, so new
postings come only from the Adzuna API. Only 1,191 of the 9,453 postings advertise a salary,
and every salary result in the app and the notebook says so.
