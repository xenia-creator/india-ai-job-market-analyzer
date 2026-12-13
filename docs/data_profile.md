# Data profile: staging.naukri_seed

Source: `data/seed/indian_jobs.csv`, loaded as is (all TEXT) by `etl/extract.py`, plus `source`, `loaded_at`.

| Item | Finding |
|---|---|
| Rows / raw columns | 1,301 / 14 (first column is an unnamed pandas index, stored as `row_index`) |
| Nulls | company_name 2, location 2, experience 4, minimum/maximum_experience 391 each (30%) |
| Experience text | `N-N Yrs` 1,288, `N Yrs` 9, missing 4; min/max recoverable for 389 of the 391 nulls |
| exp_bucket | fresher 159, mid 441, senior 701, but **inconsistent**: `5-10 Yrs` appears as both mid and senior. Recompute, don't trust |
| role_category | data engineering 450, **other 416 (32%)**, data science 239, ml 175, nlp 21 |
| Location | 418 rows multi-valued; 106 distinct tokens (split on commas outside parentheses); `hybrid - ` prefix, `(all areas)`, locality suffixes, aliases (bangalore/bengaluru, gurgaon/gurugram/gurugaon), `remote`, `india` |
| Skills | `skills_list`, `all_skills`, `skill_set` hold the **same set** in all 1,301 rows (list/list/set-literal strings); `tags_and_skills` is the un-abbreviated comma string (1,638 unique) |
| Unique skills | 1,632 in skills_list; 925 occur once; noise ("data" 188, "analytical" 65, "machine" 63); aliases (ml, dl, microsoft azure/azure, data bricks/databricks) |
| Duplicates | 0 exact; 25 rows repeat title+company+description but differ in location (same job posted per city) |
| Missing entirely | posting date, salary, source column |
