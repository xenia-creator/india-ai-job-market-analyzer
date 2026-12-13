-- 011_hierarchy_cubes.sql
-- Syllabus: concept hierarchies, roll-up / drill-down, ROLLUP vs CUBE, materialized views.
--
-- ROLLUP vs CUBE
--   CUBE(a, b, c)    -> every subset of {a, b, c}: 2^3 = 8 group-bys. Right for independent
--                       dimensions (010_cubes.sql).
--   ROLLUP(a, b, c)  -> only the prefixes (a,b,c), (a,b), (a), (): 3 + 1 = 4 group-bys.
--                       Right for a concept hierarchy: (city) without (state) is never needed,
--                       because a city has exactly one state.
--   Mixing them, the number of cuboids is the product over dimensions of (levels + 1)
--   (Han & Kamber: T = prod(L_i + 1)).
--
--   mv_cube_hier       ROLLUP(region, state, city)        4
--                    x ROLLUP(year, quarter, month)       4
--                    x ROLLUP(role_family, role)          3
--                    x CUBE(experience, employer_type)    4   -> 192 cuboids
--   mv_cube_hier_skill ROLLUP(skill_category, skill)      3
--                    x ROLLUP(year, quarter)              3
--                    x ROLLUP(role_family, role)          3
--                    x CUBE(employer_type)                2   -> 54 cuboids
--
-- Seed postings have only an approximate date (quarter level): their month is 'unknown'.

-- ---------------------------------------------------------------------------
-- Base relation: one row per (job, city). Weights keep averages exact at every
-- location level: a job in n cities of one state gets 1/n in the state cell, etc.
-- ---------------------------------------------------------------------------
CREATE VIEW warehouse.v_hier_base AS
SELECT
    f.job_key,
    l.region, l.state, l.city,
    d.year::text                                         AS year,
    d.year_quarter                                       AS quarter,
    CASE WHEN f.date_is_approximate THEN 'unknown'
         ELSE to_char(d.full_date, 'YYYY-MM') END        AS month,
    r.role_family,
    r.role_name                                          AS role,
    e.bucket                                             AS experience,
    CASE WHEN c.is_staffing_agency THEN 'agency' ELSE 'direct' END AS employer_type,
    (COALESCE(f.salary_min, f.salary_max) + COALESCE(f.salary_max, f.salary_min)) / 2
                                                         AS salary_mid,
    c.rating,
    1.0 / COUNT(*) OVER (PARTITION BY f.job_key, l.state)  AS w_state,
    1.0 / COUNT(*) OVER (PARTITION BY f.job_key, l.region) AS w_region,
    1.0 / COUNT(*) OVER (PARTITION BY f.job_key)           AS w_all
FROM warehouse.fact_job_posting f
JOIN warehouse.bridge_job_location b USING (job_key)
JOIN warehouse.dim_location l        USING (location_key)
JOIN warehouse.dim_role r            USING (role_key)
JOIN warehouse.dim_experience e      USING (experience_key)
JOIN warehouse.dim_date d            USING (date_key)
JOIN warehouse.dim_company c         USING (company_key);

CREATE MATERIALIZED VIEW warehouse.mv_cube_hier AS
SELECT
    GROUPING(region, state, city, year, quarter, month, role_family, role,
             experience, employer_type)                                 AS grouping_id,
    CASE WHEN GROUPING(region) = 1        THEN 'ALL' ELSE region        END AS region,
    CASE WHEN GROUPING(state) = 1         THEN 'ALL' ELSE state         END AS state,
    CASE WHEN GROUPING(city) = 1          THEN 'ALL' ELSE city          END AS city,
    CASE WHEN GROUPING(year) = 1          THEN 'ALL' ELSE year          END AS year,
    CASE WHEN GROUPING(quarter) = 1       THEN 'ALL' ELSE quarter       END AS quarter,
    CASE WHEN GROUPING(month) = 1         THEN 'ALL' ELSE month         END AS month,
    CASE WHEN GROUPING(role_family) = 1   THEN 'ALL' ELSE role_family   END AS role_family,
    CASE WHEN GROUPING(role) = 1          THEN 'ALL' ELSE role          END AS role,
    CASE WHEN GROUPING(experience) = 1    THEN 'ALL' ELSE experience    END AS experience,
    CASE WHEN GROUPING(employer_type) = 1 THEN 'ALL' ELSE employer_type END AS employer_type,
    COUNT(DISTINCT job_key)                                             AS postings,
    COUNT(DISTINCT job_key) FILTER (WHERE salary_mid IS NOT NULL)       AS salary_postings,
    ROUND(CASE
        WHEN GROUPING(city) = 0   THEN AVG(salary_mid)
        WHEN GROUPING(state) = 0  THEN SUM(salary_mid * w_state)
            / NULLIF(SUM(w_state) FILTER (WHERE salary_mid IS NOT NULL), 0)
        WHEN GROUPING(region) = 0 THEN SUM(salary_mid * w_region)
            / NULLIF(SUM(w_region) FILTER (WHERE salary_mid IS NOT NULL), 0)
        ELSE SUM(salary_mid * w_all)
            / NULLIF(SUM(w_all) FILTER (WHERE salary_mid IS NOT NULL), 0)
    END, 0)                                                             AS avg_salary,
    COUNT(DISTINCT job_key) FILTER (WHERE rating IS NOT NULL)           AS rated_postings,
    ROUND(CASE
        WHEN GROUPING(city) = 0   THEN AVG(rating)
        WHEN GROUPING(state) = 0  THEN SUM(rating * w_state)
            / NULLIF(SUM(w_state) FILTER (WHERE rating IS NOT NULL), 0)
        WHEN GROUPING(region) = 0 THEN SUM(rating * w_region)
            / NULLIF(SUM(w_region) FILTER (WHERE rating IS NOT NULL), 0)
        ELSE SUM(rating * w_all)
            / NULLIF(SUM(w_all) FILTER (WHERE rating IS NOT NULL), 0)
    END, 2)                                                             AS avg_rating
FROM warehouse.v_hier_base
GROUP BY ROLLUP (region, state, city),
         ROLLUP (year, quarter, month),
         ROLLUP (role_family, role),
         CUBE (experience, employer_type);

CREATE UNIQUE INDEX ux_mv_cube_hier ON warehouse.mv_cube_hier
    (region, state, city, year, quarter, month, role_family, role, experience, employer_type);

-- Skill hierarchy (skill -> skill_category) x date (quarter -> year) x role hierarchy.
CREATE MATERIALIZED VIEW warehouse.mv_cube_hier_skill AS
WITH base AS (
    SELECT
        f.job_key,
        s.skill_category,
        s.skill_name                                     AS skill,
        d.year::text                                     AS year,
        d.year_quarter                                   AS quarter,
        r.role_family,
        r.role_name                                      AS role,
        CASE WHEN c.is_staffing_agency THEN 'agency' ELSE 'direct' END AS employer_type
    FROM warehouse.bridge_job_skill b
    JOIN warehouse.fact_job_posting f USING (job_key)
    JOIN warehouse.dim_skill s        USING (skill_key)
    JOIN warehouse.dim_role r         USING (role_key)
    JOIN warehouse.dim_date d         USING (date_key)
    JOIN warehouse.dim_company c      USING (company_key)
)
SELECT
    GROUPING(skill_category, skill, year, quarter, role_family, role, employer_type)
                                                                        AS grouping_id,
    CASE WHEN GROUPING(skill_category) = 1 THEN 'ALL' ELSE skill_category END AS skill_category,
    CASE WHEN GROUPING(skill) = 1          THEN 'ALL' ELSE skill          END AS skill,
    CASE WHEN GROUPING(year) = 1           THEN 'ALL' ELSE year           END AS year,
    CASE WHEN GROUPING(quarter) = 1        THEN 'ALL' ELSE quarter        END AS quarter,
    CASE WHEN GROUPING(role_family) = 1    THEN 'ALL' ELSE role_family    END AS role_family,
    CASE WHEN GROUPING(role) = 1           THEN 'ALL' ELSE role           END AS role,
    CASE WHEN GROUPING(employer_type) = 1  THEN 'ALL' ELSE employer_type  END AS employer_type,
    COUNT(DISTINCT job_key)                                             AS postings,
    COUNT(*)                                                            AS skill_links
FROM base
GROUP BY ROLLUP (skill_category, skill),
         ROLLUP (year, quarter),
         ROLLUP (role_family, role),
         CUBE (employer_type);

CREATE UNIQUE INDEX ux_mv_cube_hier_skill ON warehouse.mv_cube_hier_skill
    (skill_category, skill, year, quarter, role_family, role, employer_type);

-- ---------------------------------------------------------------------------
-- Selection-bias caveat per quarter (KDD evaluation: is a pattern real or an artefact
-- of how the data was collected?). Each quarter comes almost entirely from one source,
-- and most sources were collected with role-targeted searches.
-- ---------------------------------------------------------------------------
CREATE VIEW warehouse.v_quarter_collection AS
WITH p AS (
    SELECT d.year_quarter AS quarter, s.source_name, f.search_query
    FROM warehouse.fact_job_posting f
    JOIN warehouse.dim_date d   USING (date_key)
    JOIN warehouse.dim_source s USING (source_key)
),
by_source AS (
    SELECT quarter, source_name, COUNT(*) AS n,
           ROW_NUMBER() OVER (PARTITION BY quarter ORDER BY COUNT(*) DESC) AS rank
    FROM p GROUP BY quarter, source_name
)
SELECT
    p.quarter,
    COUNT(*)                                                     AS postings,
    MAX(b.source_name)                                           AS dominant_source,
    ROUND(MAX(b.n)::numeric / COUNT(*), 4)                       AS dominant_source_share,
    ROUND(AVG((p.search_query IS NOT NULL)::int), 4)             AS targeted_search_share,
    ROUND(AVG((p.search_query = 'generative ai')::int), 4)       AS genai_query_share,
    STRING_AGG(DISTINCT p.search_query, ', ')                    AS search_queries,
    AVG((p.search_query IS NOT NULL)::int) >= 0.5                AS is_query_biased
FROM p
JOIN by_source b ON b.quarter = p.quarter AND b.rank = 1
GROUP BY p.quarter;

-- Role share keeps its columns; caveat columns are appended.
CREATE OR REPLACE VIEW warehouse.v_trend_role_share AS
SELECT
    c.quarter,
    c.employer_type,
    c.role,
    c.postings,
    t.postings                                         AS quarter_postings,
    ROUND(c.postings::numeric / t.postings, 4)         AS share,
    q.is_query_biased,
    q.dominant_source,
    q.search_queries
FROM warehouse.mv_cube_full c
JOIN warehouse.mv_cube_full t
  ON  t.quarter = c.quarter AND t.employer_type = c.employer_type
  AND t.role = 'ALL' AND t.state = 'ALL' AND t.experience = 'ALL'
JOIN warehouse.v_quarter_collection q ON q.quarter = c.quarter
WHERE c.state = 'ALL' AND c.experience = 'ALL'
  AND c.role <> 'ALL' AND c.quarter <> 'ALL';

-- Replaced by the skill penetration cube below (same metric, plus role_family,
-- zero cells and a variant without the "generative ai" query).
DROP VIEW warehouse.v_trend_skill_category_share;

-- ---------------------------------------------------------------------------
-- Skill penetration: for each role (or role family, or ALL) and quarter, the share of
-- its postings that mention at least one skill of each category. Main trend metric:
-- it compares postings within a role, so the role mix of each source matters less.
-- share_excl_genai_query drops postings found by our "generative ai" Adzuna query.
-- ---------------------------------------------------------------------------
CREATE MATERIALIZED VIEW warehouse.mv_skill_penetration AS
WITH job AS (
    SELECT
        f.job_key,
        d.year_quarter                                   AS quarter,
        r.role_family,
        r.role_name                                      AS role,
        CASE WHEN c.is_staffing_agency THEN 'agency' ELSE 'direct' END AS employer_type,
        COALESCE(f.search_query = 'generative ai', false) AS from_genai_query
    FROM warehouse.fact_job_posting f
    JOIN warehouse.dim_date d    USING (date_key)
    JOIN warehouse.dim_role r    USING (role_key)
    JOIN warehouse.dim_company c USING (company_key)
),
job_category AS (
    SELECT DISTINCT b.job_key, s.skill_category
    FROM warehouse.bridge_job_skill b
    JOIN warehouse.dim_skill s USING (skill_key)
),
denominator AS (
    SELECT
        quarter,
        CASE WHEN GROUPING(role_family) = 1   THEN 'ALL' ELSE role_family   END AS role_family,
        CASE WHEN GROUPING(role) = 1          THEN 'ALL' ELSE role          END AS role,
        CASE WHEN GROUPING(employer_type) = 1 THEN 'ALL' ELSE employer_type END AS employer_type,
        COUNT(*)                                       AS postings,
        COUNT(*) FILTER (WHERE NOT from_genai_query)   AS postings_excl_genai_query
    FROM job
    GROUP BY quarter, ROLLUP (role_family, role), CUBE (employer_type)
),
numerator AS (
    SELECT
        quarter,
        skill_category,
        CASE WHEN GROUPING(role_family) = 1   THEN 'ALL' ELSE role_family   END AS role_family,
        CASE WHEN GROUPING(role) = 1          THEN 'ALL' ELSE role          END AS role,
        CASE WHEN GROUPING(employer_type) = 1 THEN 'ALL' ELSE employer_type END AS employer_type,
        COUNT(*)                                       AS mentioning,
        COUNT(*) FILTER (WHERE NOT from_genai_query)   AS mentioning_excl_genai_query
    FROM job JOIN job_category USING (job_key)
    GROUP BY quarter, skill_category, ROLLUP (role_family, role), CUBE (employer_type)
)
SELECT
    d.quarter, d.role_family, d.role, d.employer_type, k.skill_category,
    COALESCE(n.mentioning, 0)                                            AS mentioning,
    d.postings,
    ROUND(COALESCE(n.mentioning, 0)::numeric / d.postings, 4)            AS share,
    COALESCE(n.mentioning_excl_genai_query, 0)                           AS mentioning_excl_genai_query,
    d.postings_excl_genai_query,
    ROUND(COALESCE(n.mentioning_excl_genai_query, 0)::numeric
          / NULLIF(d.postings_excl_genai_query, 0), 4)                   AS share_excl_genai_query
FROM denominator d
CROSS JOIN (SELECT DISTINCT skill_category FROM warehouse.dim_skill) k
LEFT JOIN numerator n
  ON  n.quarter = d.quarter AND n.role_family = d.role_family AND n.role = d.role
  AND n.employer_type = d.employer_type AND n.skill_category = k.skill_category;

CREATE UNIQUE INDEX ux_mv_skill_penetration ON warehouse.mv_skill_penetration
    (quarter, role_family, role, employer_type, skill_category);

CREATE VIEW warehouse.v_trend_skill_penetration AS
SELECT s.*, q.is_query_biased, q.dominant_source, q.search_queries, q.genai_query_share
FROM warehouse.mv_skill_penetration s
JOIN warehouse.v_quarter_collection q USING (quarter);

-- Refresh all cubes after a load (replaces the 010 version).
CREATE OR REPLACE FUNCTION warehouse.refresh_cubes() RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_full;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_iceberg;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_skill;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_hier;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_hier_skill;
    REFRESH MATERIALIZED VIEW warehouse.mv_skill_penetration;
END;
$$;
