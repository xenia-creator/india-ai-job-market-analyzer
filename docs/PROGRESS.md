# Progress

## Done
- S1-S3: config, staging, KDD transform steps, Adzuna + naukri_hf sources, star schema,
  entity resolution, staffing agencies, re-runnable load. Fact 9,453 postings, 2024-07..2026-12
- S4 OLAP: full CUBE (32 cuboids), iceberg k=10, skill cube, ROLLUP hierarchy cubes (192, 54),
  exact multi-city averages, skill penetration trend with query-bias flag; /olap API
- S4 mining: own Apriori = mlxtend apriori = fpgrowth; rules sup 0.02 / conf 0.4 / lift 1.5
  (ALL 34, AI & ML 137, Data 24); k-means TF-IDF, k=9 fixed (sil 0.054, ARI 0.355)
- S5 resume: POST /resume/analyze, PDF in memory only; weighted Jaccard ranking, coverage
  shown; roles need >= 100 postings; "To add" skips recommend_exclude + soft skills; Why rules
  point at To-add skills, by confidence, umbrella-only dropped
- S5 data: title-like terms as noise; plural aliases merged (dim_skill 4,757 distinct skills);
  app.pipeline_step records per-step row counts on every load
- S5 frontend (React + Vite + ECharts, tokens.css): Dashboard, Trends, Cube Explorer, Skill
  Patterns (umbrella toggle), Role Clusters (distinctive skills, named cards), Resume Check
  (sample resume), KDD Pipeline (horizontal step bars). Loading/empty/error states on every
  page, per-page error boundary. pytest 77 pass, tsc clean
- Run: python -m etl.load; python -m mining.run; uvicorn backend.app.main:app; cd frontend && npm run dev

## Next
- Viva prep: walkthrough script per syllabus unit; screenshots of each page
- Optional: k=7 vs k=9 decision (ARI peaks at 7 after the alias merge)

## Open issues
- Each quarter is ~one source; trends only as within-role shares with the bias flag.
  2025-Q4 / 2026-Q1 have < 30 postings (drawn faded)
- GenAI penetration: data science 0.6% -> 19.8%, ML 1.0% -> 31.0% (2024-Q3 -> 2026-Q4)
- naukri_hf is 77% of facts, so 'ALL' rules lean towards data science
- Silhouette flat (0.046-0.060) and rises with k; k=9 is a readability choice
- Chrome screenshots time out in this environment; UI verified through DOM checks only
- JS bundle ~1 MB (ECharts); not split, local app
- Seed has no salary; ~1,000 postings without city; cross-source duplicates not checked
- Postgres password appeared once in session 1 tool output; consider rotating
