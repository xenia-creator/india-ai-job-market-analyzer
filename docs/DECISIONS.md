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
2026-12-13 | New postings from Adzuna API (country in), not Naukri; AmbitionBox dropped | both sites block Claude agents in robots.txt
2026-12-13 | Adzuna hard budget 25 calls ever: call ledger in data/raw/adzuna/, client refuses past 25, cached pages never re-requested | free-tier limit set by user
2026-12-13 | staging.adzuna_jobs = seed columns + Adzuna fields (category, salary, posted_date, scrape_date, search_query) | one transform pipeline for both sources
2026-12-13 | Seed posted_date = scrape_date = 2026-04-10, date_is_approximate = true, quarter level only | seed has no dates; file creation date
2026-12-13 | Adzuna skills via extract_skills_from_text (word-boundary match of skill map on title + description), skip ambiguous short terms (c, r, sr, ...) | Adzuna has no skills field
2026-12-13 | Adzuna calls use max_days_old=365 (test page fetched without it; 29 older rows dropped in transform by the same rule) | time dimension spans the last year
2026-12-13 | Text skill vocabulary = seed skills with >=5 occurrences + emerging_skills.csv, minus skill_noise + text_noise.csv | tags vocabulary is too noisy for prose; emerging AI skills are the trend we show
2026-12-13 | emerging_skills.csv aliases also override skill_map (e.g. large language model -> large language models) | same canonical names across seed and Adzuna
2026-12-13 | 25th Adzuna call kept spare (24/25 used) | user budget rule
2026-12-13 | Time trends shown as each quarter's share of postings, not raw counts | Adzuna drops expired listings, so recent quarters dominate raw counts
2026-12-13 | filter_recent_postings: drop postings > 365 days old at scrape time (undated kept) | one-year time window, same as Adzuna max_days_old
2026-12-13 | clean_locations skips country/state tokens (except city-states like Delhi) | Adzuna writes "Bangalore, Karnataka"
2026-12-13 | Adzuna location is one place: keep first resolved city ("Noida, Ghaziabad" -> Noida) | Adzuna format is place, parent area
2026-12-13 | Added 11 smaller cities to location_map.csv (occurrences 0 = from Adzuna) | resolve Adzuna places missing from seed map
2026-12-13 | Adzuna postings listed only as "India" -> dim_location Unspecified | 397 rows give no city or state
2026-12-13 | extract_experience_from_text: first "N / N-M / N+ years" within 40 chars of "experience", max 30 years, written as seed text ("3-5 Yrs") | Adzuna has no experience field
2026-12-13 | experience_bucket 'unknown' when no years (was NULL) | explicit category in cubes
2026-12-13 | Kaggle "AI and ML Job Postings (Weekly Updated)" (mannacharya, CC0) as 3rd source only if > 100 India rows | 2023 Naukri set skipped: unknown licence, outside window
2026-12-13 | Kaggle aijobs_dataset.csv skipped: 88 India rows (of 7,066), below the 100 threshold | stay with two sources (seed + Adzuna)
2026-12-13 | dim_date key = YYYYMMDD integer, one row per calendar day over the data window | readable keys, standard warehouse practice
2026-12-13 | Star schema documented in docs/star_schema.md (mermaid erDiagram + DDL) | viva diagram
2026-12-13 | dim_role.role_family and dim_skill.skill_category from CSV maps | gives role and skill dimensions a roll-up level
2026-12-13 | fact natural key posting_hash = md5(source|title|company|description) | idempotent re-runs; seed has no stable id
2026-12-13 | Salary on fact as INR/year; salary_min/max only for real (advertised) salaries, NULL when Adzuna predicted it; salary_is_predicted flag kept | averages not based on Adzuna's own estimates
2026-12-13 | Migration 0004 executes warehouse/sql/001_star_schema.sql | one source of truth for DDL, readable in the viva
2026-12-13 | Company resolution: rule pass (lower, ascii, strip legal suffixes) then rapidfuzz ratio on core name (generic words removed), threshold 92, cores < 5 chars exact only | token_sort_ratio on full names merged unrelated "X Technologies" firms; 90-91 gave false merges
2026-12-13 | Entity display name = most frequent raw spelling (title-cased if all caps) | readable labels in charts
2026-12-13 | Missing company -> dim_company "Unknown" | fact company_key stays NOT NULL
2026-12-13 | etl/maps/company_overrides.csv pins entities before fuzzy matching (Wissen Infotech, The Career Next kept separate) | 2 wrong merges out of 24; manual fixes stay explainable
2026-12-13 | dim_company.is_staffing_agency from etl/maps/staffing_agencies.csv (19 recruiters from top-50 review + seen names) | "top hiring companies" can exclude recruiters
2026-12-13 | role_family: AI & ML (ml, generative ai, computer vision, nlp, ai engineering), Data (data science, data engineering, data analytics), Other | two meaningful families for roll-up
2026-12-13 | state -> region map (North/South/West/East/Central) in etl/maps/state_region.csv | location hierarchy city -> state -> region
2026-12-13 | skill_category by ordered regex rules in etl/maps/skill_category.csv, default 'other' | 1,558 skills too many to label by hand
2026-12-13 | clean_salary: bounds outside 50k-2Cr INR/yr and predicted salaries set NULL | 0 / 1,440 / 3,000 are not yearly pay; all 1,200 raw Adzuna salaries are advertised (predicted = 0)
2026-12-13 | load.py: dimensions and fact upserted on natural keys, stale facts deleted, bridges truncated and rebuilt, one transaction | re-runnable without duplicates
2026-12-13 | dim_date spans oldest to newest posting, one row per day | complete calendar for roll-up
2026-12-13 | Bridges truncated and rebuilt on every load | simpler than per-row diffing, same result at this size
2026-12-13 | 64 more noise terms (job titles, fragments: senior, computer, bricks, data scientist, ...) and 10 aliases (datafactory -> azure data factory, ...) | minimum support would not remove frequent junk
2026-12-13 | normalise_skills checks noise on raw and canonical name | an alias could map into a noise word
2026-12-13 | Skill categories extended, new 'business and domain'; 'other' 21% -> 7.7% of job-skill links | target < 10% for readable category cubes
2026-12-13 | load removes dim_skill rows no posting uses | newly marked noise must not stay in the dimension
2026-12-13 | Map CSVs keep CRLF line endings when rewritten | avoids whole-file diffs
2026-12-13 | Third source naukri_hf (Hugging Face muhammetakkurt/naukri-jobs-dataset, CC BY-NC 4.0) in staging.naukri_hf, all 13,691 rows landed | staging stays raw; selection happens in transform
2026-12-13 | naukri_hf job descriptions: HTML stripped to text at extract | seed and Adzuna descriptions are plain text; skill/experience regexes need the same format
2026-12-13 | naukri_hf scrape_date = newest createdDate (2024-12-23), date_is_approximate = false | createdDate is an exact posting time; dataset has no collection date
2026-12-13 | New transform step select_posting_window: naukri_hf keeps posted_date >= 2024-07-01 (3,255 dropped, 56 of them 1970) | old and placeholder dates would distort time cubes
2026-12-13 | filter_recent_postings (365 days) applies to Adzuna only | user rule; seed and naukri_hf have their own windows
2026-12-13 | New transform step skills_from_tags: tagsAndSkills -> skills_list where empty | naukri_hf has tags but no skills_list; same format as seed
2026-12-13 | dim_company.rating, review_count from AmbitionBox (warehouse/sql/002_company_rating.sql); per entity the rating with most reviews wins | several raw names can resolve to one entity
2026-12-13 | Fuzzy company threshold 92 -> 95; L&T pinned by override | at 4,300 names, 92-94 merged different firms (Neuron7/Neuron, Zensark/Zensar, Insight Global/Nsight)
2026-12-13 | load removes dim_company rows no fact uses | entity changes must not leave orphan companies
2026-12-13 | 31 city aliases added to location_map.csv (delhi ncr, trivandrum, mohali, ...); foreign countries stay unmapped | top unknown tokens in naukri_hf
2026-12-13 | New transform step parse_salary_text: Naukri "X-Y Lacs PA" -> salary_min/max INR/yr (1 lakh = 100,000, 1 Cr = 10,000,000; a bound with a thousands comma is rupees) | 967 naukri_hf salaries vs 252 from Adzuna
2026-12-13 | is_staffing_agency = staffing_agencies.csv OR any posting with Naukri consultant flag (404 companies) | user decision; flag covers recruiters the hand list missed
2026-12-13 | Compare sources and periods by share of postings; no sampling of naukri_hf | user decision; keep all data
2026-12-13 | Role rules extended (data platform/modelling/ops/steward, tableau/BI, scientist, generic \bai\b, \bml\b); "_" read as space in titles | 'other' was 25% of naukri_hf
2026-12-13 | New selection step select_in_scope_roles: keep role families AI & ML and Data; drop 'other' and 'software engineering' (3,021 rows) | user decision: outside project scope; generic software roles are not data/AI/ML
2026-12-13 | Bare title "Analyst" (113) left as 'other' and dropped | mostly finance/operations analysts in this data
2026-12-13 | load removes dim_role rows no fact uses | dropped roles must not stay in the dimension
2026-12-13 | Approved: software engineering and bare "Analyst" titles stay out of scope (dropped by select_in_scope_roles) | user confirmed at end of session 3b
2026-12-13 | Cubes in warehouse/sql/010_cubes.sql (migration 0006): mv_cube_full, mv_cube_iceberg, mv_cube_skill, refresh via warehouse.refresh_cubes() called at end of etl/load.py | precomputed cuboids served to the API
2026-12-13 | Rolled-up dimension stored as 'ALL' plus grouping_id = GROUPING() bitmask | Gray et al. cube notation; unique index on dimension columns
2026-12-13 | employer_type (agency/direct) is a 5th cube dimension: 32 cuboids; "exclude agencies" = slice employer_type='direct' | keeps COUNT DISTINCT and iceberg HAVING exact without summing partitions
2026-12-13 | Cube base grain is (job, state); avg salary/rating weighted 1/n_states when state is rolled up | 18% of jobs are in >1 state; plain AVG would count them several times (verified: apex equals per-job average)
2026-12-13 | Salary measure = midpoint of advertised min/max, INR/yr; rating = posting-weighted AmbitionBox rating | one number per posting
2026-12-13 | Iceberg threshold k = 10 postings: 6,198 -> 2,378 cells | averages over < 10 postings are unreliable; base cuboid keeps 256 of 1,176 cells
2026-12-13 | Skill-category share denominator = all postings of that role and quarter (from mv_cube_full) | "share of postings asking for X", including postings without skills
2026-12-13 | Approved: iceberg k = 10; employer_type as 5th cube dimension; extra hierarchy cube with GROUP BY ROLLUP | user decision at step 1
2026-12-13 | fact_job_posting.search_query (degenerate dimension, warehouse/sql/003): Adzuna query per posting, naukri_hf 'data scientist', seed NULL | trends must be checked for selection bias from our search queries
2026-12-13 | v_quarter_collection: dominant source, targeted-search share, 'generative ai' query share, is_query_biased (>= 50% from targeted searches) per quarter; appended to v_trend_role_share | user asked for a source/query caveat flag
2026-12-13 | v_trend_skill_category_share replaced by mv_skill_penetration / v_trend_skill_penetration (role, role_family or ALL; zero cells kept; share_excl_genai_query) | user: skill penetration within role is the main trend metric
2026-12-13 | mv_cube_hier = ROLLUP(region,state,city) x ROLLUP(year,quarter,month) x ROLLUP(role_family,role) x CUBE(experience,employer_type) = 192 cuboids, 62,903 cells | one cube answers every roll-up/drill-down; shows ROLLUP vs CUBE
2026-12-13 | mv_cube_hier_skill = ROLLUP(skill_category,skill) x ROLLUP(year,quarter) x ROLLUP(role_family,role) x CUBE(employer_type) = 54 cuboids, 147,655 cells | skill -> category drill-down; no month level for skills
2026-12-13 | Seed postings get month = 'unknown' in mv_cube_hier | seed dates are quarter level only
2026-12-13 | Hierarchy cube base grain (job, city) with weights 1/n per state, region and all-India | averages stay exact at every location level (Karnataka matches mv_cube_full)
2026-12-13 | OLAP API is stateless: each POST takes the current OlapQuery and returns the new one plus cells | client chains operations; server keeps no session
2026-12-13 | A filter on a finer level than shown lowers the dimension to that level; a sliced dimension cannot be rolled up | each answer must be one cube cell (COUNT DISTINCT is not additive)
2026-12-13 | Pivot requires other dimensions rolled up or sliced to one value | every pivot cell is one cube cell
2026-12-13 | Approved: slice/dice fixes cells, a sliced dimension is rolled up only after removing its filter; quarter is the lowest skill time level | user decision at step 2
2026-12-13 | Own Apriori (mining/apriori.py) counts candidates by enumerating each transaction's k-subsets of frequent items | readable and fast; avg 6.4 skills per posting
2026-12-13 | Validation at min_support 0.02 / 0.01 / 0.005 vs mlxtend apriori and fpgrowth: identical itemsets and supports (108 / 311 / 758) | one support level is a weak test
2026-12-13 | Mining thresholds: min_support 0.02, min_confidence 0.4, min_lift 1.5, same for ALL and per role family | 54 frequent skills overall, 50 in AI & ML; 34 / 136 / 25 rules
2026-12-13 | Clustering: TF-IDF (words + bigrams, min_df 10, sublinear tf) of title + skills, k-means, k = best cosine silhouette in 4..12, ARI vs role labels stored | silhouette rises with k without a peak, so the range is fixed around our 8 roles
2026-12-13 | Mining results in warehouse.mining_* tables (warehouse/sql/020, migration 0008), rebuilt by python -m mining.run | same rebuild pattern as bridges
2026-12-13 | Approved: thresholds support 0.02, confidence 0.4, lift 1.5 for all scopes; /mining/rules sorted by lift with limit (top N) | user decision at step 3
2026-12-13 | k = 9 chosen by rule "among local silhouette peaks in 4..12 (k = 5, 9), the one with the best ARI vs role labels" (silhouette 0.057, ARI 0.36); replaces best-silhouette k = 12 | user chose k = 9; the step 3 report wrongly called 9 the first peak (it is 5), so the rule states the real reason
2026-12-13 | Role skill profile = mv_role_skill_profile (021, migration 0009): weight = share of role's postings with the skill, kept if >= 0.02; refreshed by refresh_cubes() | same threshold as mining min_support; long tail would dilute matching
2026-12-13 | Resume skill vocabulary = ETL free-text vocabulary (frequent skill-map terms + emerging skills) + all profile skills, minus noise/ambiguous terms | all of dim_skill picked up generic words (building, sales, text)
2026-12-13 | Resume match: rank by weighted Jaccard (resume 0/1 vs profile weights); also return coverage (share of the role's weighted skill demand covered) | Jaccard penalises off-role skills; coverage is easier to read
2026-12-13 | Missing skills = top 10 profile skills not on the resume by weight; rules = mining_rule (role family or ALL) with antecedent inside resume skills and consequent touching a missing skill, top 5 by lift | rules explain why a skill is suggested
2026-12-13 | Resume upload: PDF only, max 5 MB, magic-bytes check, read in memory, no logging of text or skills; tests use fictional resumes rendered to PDF in tests/sample_resumes.py | privacy rule 7; no binary fixtures
2026-12-13 | Approved: UI shows coverage as "Skill coverage" %, weighted Jaccard in a tooltip; design tokens and page list from session 5 step 1 | user decision
2026-12-13 | 6 title-like skills added to skill_noise.csv (business analyst, data analyst, azure data engineer, technical lead, data architect, architect); reloaded, mining re-run (107/200/97 itemsets, 34/136/24 rules) | job titles are not skills
2026-12-13 | k-means k fixed at CHOSEN_K = 9 (no selection rule); silhouette and ARI still stored for k = 4..12 | after the noise fix the "peak with best ARI" rule gave k = 7: silhouette is flat (0.047-0.063), peaks are noise; k = 9 has the best ARI (0.32)
2026-12-13 | Resume matching only uses roles with >= 100 postings (MIN_ROLE_POSTINGS); excluded roles returned in the response | holdout test: NLP (80 postings) predicted 8.6% vs 1.2% actual; size normalisation (coverage, cosine) did not fix it; min 100 raised top-1 accuracy 60.3% -> 62.5%
2026-12-13 | app.pipeline_step (ORM model, migration 0010): before/after counts of every transform step per source, written by etl/load.py; served at GET /pipeline | KDD Pipeline page needs persisted step counts, not logs
2026-12-13 | Frontend: hash router (no router library), Vite proxy /api -> :8000 (no CORS), Inter self-hosted via @fontsource-variable/inter, ECharts core with only used charts registered, npm versions pinned with --save-exact | fewer dependencies; no requests to Google Fonts
2026-12-13 | Small quarters (< 30 postings) flagged "(few)" on chart axes; role-share quarters from targeted searches flagged "(searched)" | bias and low-n visible on every trend chart
2026-12-14 | Keep "(few)"/"(searched)" flags on chart axes and explain them in the tooltip | user decision: visible at a glance, explained on hover
2026-12-14 | No per-page bundle splitting (about 1 MB JS) | user decision: local app, load time is not a concern
2026-12-14 | Singular/plural skill duplicates merged in skill_map.csv (method 'plural', majority form wins; ssis, ssas, gis, dms, oops etc. kept apart); warehouse reloaded, 58 skills merged, dim_skill 4,815 -> 4,757 | user request: api/apis and similar were counted twice
2026-12-14 | Mining re-run once after the alias merge (random_state 42); page, chart and docs all read that run: k=9 silhouette 0.054, ARI 0.355; ARI peaks at k=7 (0.40), silhouette rises to 0.060 at k=12 | rules and clusters must match the merged skills; the "Why k" note is computed from the stored run so it cannot drift
2026-12-14 | k stays 9 although ARI now peaks at k=7 | user decision from S4; to revisit (alternative: switch to k=7)
2026-12-14 | "Distinct skills" = rows of dim_skill (canonical skills after alias + noise cleaning, all 3 sources, each used by >= 1 posting) | 1,558 was the seed-only count from S2 before Adzuna and naukri_hf were added
2026-12-14 | Cluster cards: distinctive skills from stored assignments, ranked by share in cluster - share in other postings; generic terms skipped; whole-word fragments dropped; name = dominant role + up to 2 terms with < 5% share outside | display only, clustering not re-run; separates the three data engineering stacks
2026-12-14 | etl/maps/umbrella_skills.csv (AI, ML, DL, NLP, data science); rules made only of these hidden by default (API hide_umbrella=true); ALL 25/34, AI & ML 129/137, Data 20/24 remain | filter only, mining unchanged
2026-12-14 | etl/maps/recommend_exclude.csv (degrees, agile/scrum, generic activities) + soft-skill category never suggested in resume "To add" | separate from noise so counts, cubes and mining do not change
2026-12-14 | Resume "Why" rules: consequent must be a "To add" skill, ranked by confidence, umbrella-only rules dropped, one rule per antecedent and per missing skill | rules must explain the gaps shown; one rule per gap avoids three "-> tensorflow" rows
2026-12-14 | Resume vocabulary adds technical-category skills with >= 5 postings | fastapi and flask were in dim_skill but not detected (seed count < 5); opencv, fine tuning, LLMs were already detected
2026-12-14 | Sparse "(few)" quarters drawn as faded dashed segments; stacked role shares forced to sum to 100; heatmap legend 0..max with hover label off; bias callout moved above the GenAI chart | visual review fixes
2026-12-14 | PageBoundary per page + Async isEmpty/empty props for consistent loading, empty and error states | an empty API response blanked the whole app (no error boundary)
2026-12-14 | Fictional sample resume at frontend/public/sample-resume.pdf ("Alex Example", generated with tests/sample_resumes.make_pdf) | demo without a real person's data
2026-12-14 | k chosen from 5 k-means seeds per k (random_state 42-46), mean ± std of silhouette and ARI stored (migration 0011, 022_k_selection_seeds.sql) | one run per k ranked k by luck (S5 step 3 run had ARI peak at 7, seed spread up to 0.12)
2026-12-14 | k rule: keep k=9 if its mean ARI is within 0.02 of the best k, else take the best k -> k = 4 (mean ARI 0.39 ± 0.08 vs k=9 0.30 ± 0.03); supersedes "k fixed at 9" | user decision
2026-12-14 | Final k-means model uses the seed with the median ARI at the chosen k (46 at k=4: silhouette 0.050, ARI 0.42), stored in mining_run params | seed 42 was an outlier at k=4 (ARI 0.25); a fixed 42 would not represent the k that was chosen
2026-12-14 | "Choosing k" chart shows means with ± 1 std error bars (ECharts custom series); KPI silhouette/ARI are the final model's | the chart compares k values, the KPIs describe the clusters shown
2026-12-14 | DAV: stats code in analysis/dav_stats.py, notebook analysis/dav_analysis.ipynb calls it and draws matplotlib figures; JSON at analysis/output/dav_stats.json (committed), also rebuilt by `python -m analysis.dav_stats` | one source of numbers for notebook, report and web page
2026-12-14 | DAV salary = midpoint of advertised min/max (min alone if no max), in LPA; n = 1,191 (incl. 4 with max only) | one number per posting, readable unit
2026-12-14 | DAV region per posting: its region if all cities share one, else Multi-region; no city = Unspecified. Chi-square and region boxplots use single-region postings (7,411) | each posting in exactly one cell of the contingency table
2026-12-14 | DAV: non-parametric tests (Spearman, Kruskal-Wallis) | salary right-skewed (mean 17.3 > median 15.0)
2026-12-14 | DAV: Kruskal-Wallis needs >= 5 salaries per role (NLP, n=4, left out); heatmap leaves out skill category 'other' | tiny group / uncategorised long tail
2026-12-14 | DAV: data-quality "before" = raw staging fields, "after" = cleaned facts of that source; fixes and dropped rows from app.pipeline_step | the pipeline log is the record of what each step did
2026-12-14 | DAV analysis deps (scipy, matplotlib, nbformat, nbconvert, ipykernel) in requirements-dev.txt | backend only serves the saved JSON
2026-12-15 | Accepted: single-region postings for region analyses, NLP excluded from Kruskal-Wallis, salary = midpoint in LPA | user decision
2026-12-15 | GET /stats serves analysis/output/dav_stats.json as-is (cached by file mtime), 503 with a rebuild hint if missing | no recomputation per request
2026-12-15 | Test conclusions (one line each) generated in analysis/dav_stats.py and stored in the JSON | notebook and page show the same wording
2026-12-15 | Statistics page: one page-level role filter (histograms, bands, scatter, cities; highlight in bar/box charts); chi-square card has its own role picker; scatter trend line is the all-roles fit | one control, test chart stays tied to the test
2026-12-15 | BoxplotChart registered in the shared ECharts wrapper | needed for salary boxplots; other pages unchanged
2026-12-15 | Accepted: test conclusions generated and stored in the JSON | user decision
2026-12-15 | Scatter trend line per role (trend_lines in dav_stats.json: slope, intercept, n); role with n < 30 shows the all-roles line labelled "too few salaries"; n = postings with salary and min experience (the points the line is fitted on) | user decision; threshold counts what the fit uses
2026-12-15 | Tableau export: postings.csv / posting_skills.csv / posting_locations.csv related on posting_id (relationships, not joins); weight = 1 / n cities | Tableau Public cannot read Postgres; keeps each table at its own grain
2026-12-15 | first_city = the posting's city with most postings overall (ties alphabetical), state/region from it | bridge_job_location keeps no listing order
2026-12-15 | exports/ gitignored; Tableau guide warns that Tableau Public publishes the data (HF CC BY-NC, Adzuna terms) | publishing is the user's call
2026-12-15 | Untracked data/seed/indian_jobs.csv and naukri_data_scientist.jsonl (git rm --cached), both in .gitignore; history left as is | user decision; user rewrites history
