# Progress

## Done
- S1: deps, config, layout; FastAPI /health; Alembic schemas; seed in staging.naukri_seed;
  etl/transform.py KDD steps; seed 1,301 -> 1,276 postings
- S2: Adzuna API (Naukri/AmbitionBox block Claude in robots.txt); text skill + experience extraction
- S3: star schema, entity resolution, staffing agencies, re-runnable load; skill cleanup
- S3b: third source naukri_hf; posting window; salary text; role scope (AI & ML + Data).
  Warehouse: fact 9,453 (seed 1,213, Adzuna 957, HF 7,283); dates 2024-07 .. 2026-12
- S4 OLAP: 010_cubes.sql CUBE(role, state, experience, quarter, employer_type) = 32 cuboids,
  iceberg k=10 (6,198 -> 2,378 cells), skill_category cube (16). 011: ROLLUP hierarchy cubes
  (192 and 54 cuboids), averages exact for multi-city jobs (1/n weights), fact.search_query,
  v_quarter_collection bias flag, skill penetration (main trend metric). refresh_cubes()
  runs at end of etl/load.py. API /olap: query, roll-up, drill-down, slice, dice, pivot,
  cubes, trends (exclude_agencies everywhere)
- S4 mining: own Apriori = mlxtend apriori = fpgrowth at 3 support levels; rules overall and
  per role family (sup 0.02, conf 0.4, lift 1.5: 34 / 136 / 25 rules); k-means on TF-IDF,
  k=9 = silhouette peak with best ARI
  (silhouette 0.057, ARI 0.36; 9 clusters incl. GenAI, NLP, Azure data eng). Run: python -m mining.run. API /mining: validation,
  itemsets, rules (by lift, limit), clusters. pytest 65 pass

## Next (session 5)
- Resume matching: extract skills in memory, compare with role skill profiles
- Frontend (React + Vite + ECharts): OLAP explorer, trends with caveat, rules, clusters

## Open issues
- Each quarter is ~one source; time trends only as within-role shares, always show the
  is_query_biased flag. 2025-Q4 / 2026-Q1 have < 30 postings
- GenAI skill penetration: data science 0.6% -> 19.8%, ML 1.0% -> 31.0% (2024-Q3 -> 2026-Q4)
- naukri_hf is 77% of facts, so 'ALL' rules lean towards data science
- Silhouette rises with k on text data; peaks at k=5 and 9, k=9 picked by ARI
- mlxtend fpgrowth slower than apriori here (pure-Python tree, short transactions)
- Seed has no salary; ~1,000 postings without city; cross-source duplicates not checked
- Postgres password appeared once in session 1 tool output; consider rotating
