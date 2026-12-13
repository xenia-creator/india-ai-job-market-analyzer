# Progress

## Done
- S1-S3: config, staging, KDD transform steps, Adzuna + naukri_hf sources, star schema,
  entity resolution, staffing agencies, re-runnable load. Fact 9,453 postings, 2024-07..2026-12
- S4 OLAP: full CUBE (32 cuboids), iceberg k=10, skill cube, ROLLUP hierarchy cubes (192, 54),
  exact multi-city averages, skill penetration trend with query-bias flag; /olap API
- S4 mining: own Apriori = mlxtend apriori = fpgrowth; rules sup 0.02 / conf 0.4 / lift 1.5
  (ALL 34, AI & ML 137, Data 24); k-means TF-IDF, k by mean ARI over 5 seeds (S5)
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

## Final figures (after the 58-skill merge and 5-seed k selection)
- Postings 9,453; companies 3,614; staffing agencies 404; distinct skills 4,757
- Rules (all / umbrella hidden): ALL 34 / 25, AI & ML 137 / 129, Data 24 / 20
- k = 4 (rule: k=9 mean ARI 0.30 ± 0.03 vs best k=4 0.39 ± 0.08); final model
  random_state 46: silhouette 0.050, ARI 0.42
- GenAI penetration 2024-Q3 -> 2026-Q4 (excl. GenAI query): ML 1.0% -> 31.0% (28.1%),
  data science 0.6% -> 19.8% (19.2%)

## Next
- Viva prep: walkthrough script per syllabus unit; screenshots of each page

## Open issues
- Each quarter is ~one source; trends only as within-role shares with the bias flag.
  2025-Q4 / 2026-Q1 have < 30 postings (drawn faded)
- GenAI penetration: data science 0.6% -> 19.8%, ML 1.0% -> 31.0% (2024-Q3 -> 2026-Q4)
- naukri_hf is 77% of facts, so 'ALL' rules lean towards data science
- Silhouette flat (0.047-0.060), rises with k; k=4 ARI unstable across seeds (± 0.08);
  k=4 merges vision, NLP and GenAI into one AI cluster (Azure DE stays separate)
- Chrome screenshots time out in this environment; UI verified through DOM checks only
- JS bundle ~1 MB (ECharts); not split, local app
- Seed has no salary; ~1,000 postings without city; cross-source duplicates not checked
- Postgres password appeared once in session 1 tool output; consider rotating
