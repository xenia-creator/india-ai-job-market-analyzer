# Progress

## Done
- S1-S3: config, staging, KDD transform steps, Adzuna + naukri_hf sources, star schema,
  entity resolution, staffing agencies, re-runnable load. Fact 9,453 postings, 2024-07..2026-12
- S4 OLAP: full CUBE (32 cuboids), iceberg k=10, skill cube, ROLLUP hierarchy cubes; /olap API
- S4-S5 mining: own Apriori = mlxtend = fpgrowth; rules sup 0.02 / conf 0.4 / lift 1.5;
  k-means TF-IDF, k by mean ARI over 5 seeds
- S5 resume: POST /resume/analyze, PDF in memory only, weighted Jaccard, To-add + Why rules
- S5 frontend: Dashboard, Trends, Cube Explorer, Skill Patterns, Role Clusters, Resume Check,
  KDD Pipeline; loading/empty/error states, per-page error boundary
- S7 DAV: analysis/dav_analysis.ipynb (data quality, descriptive stats, 11 figures in
  docs/dav/figures, Spearman / Kruskal-Wallis / chi-square, IQR outliers), findings.md;
  JSON analysis/output/dav_stats.json served by GET /stats; Statistics page (5 sections,
  role filter, per-role trend lines); Tableau export (python -m analysis.tableau_export)
  + docs/dav/tableau_guide.md; README.md. pytest 88 pass, tsc clean
- Run: etl.load; mining.run; analysis.dav_stats; uvicorn backend.app.main:app; npm run dev

## Final figures
- Postings 9,453; companies 3,614; agencies 404; skills 4,757; salary in 1,191 postings
- Rules (all / umbrella hidden): ALL 34 / 25, AI & ML 137 / 129, Data 24 / 20
- k = 4 (mean ARI 0.39 ± 0.08); final model random_state 46: silhouette 0.050, ARI 0.42
- DAV: median salary 15.0 LPA; Spearman rho 0.59 (n 1,034); Kruskal H 192.6, eps² 0.16;
  chi-square 234.4, Cramér's V 0.09 (weak); 35 IQR outliers, all > 42 LPA

## Next
- Decide on data files tracked in git (README says they are not in the repo)
- Build the Tableau Public dashboard from the guide; viva and DAV report screenshots

## Open issues
- data/seed/indian_jobs.csv and naukri_data_scientist.jsonl are tracked and already on GitHub
- Each quarter is ~one source; 2025-Q4/2026-Q1 < 30 postings; naukri_hf 77% of facts
- k=4 ARI unstable across seeds (± 0.08); merges vision, NLP and GenAI into one cluster
- Chrome screenshots time out here (UI checked via DOM); JS bundle ~1 MB, not split
- Dashboard salary KPI uses 1,187 (salary_min only), Statistics 1,191 (min or max)
- Postgres password appeared once in session 1 tool output; consider rotating
