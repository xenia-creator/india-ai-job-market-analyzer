-- 010_cubes.sql
-- Syllabus: data cube computation (full cube, iceberg cube, materialized views),
-- OLAP over a star schema, distributive vs algebraic measures.
--
-- Conventions
--   * A rolled-up dimension shows the value 'ALL' (Gray et al. data cube operator);
--     grouping_id is the GROUPING() bitmask (1 bit per dimension, 1 = rolled up).
--   * Postings are always counted with COUNT(DISTINCT job_key): one job listed in
--     three states is one posting in the 'ALL' state cell.
--   * employer_type ('agency' / 'direct') is a cube dimension, so "exclude staffing
--     agencies" is a slice (employer_type = 'direct') and "include" is 'ALL'.
--
-- Number of cuboids: GROUP BY CUBE over n dimensions computes 2^n cuboids.
--   mv_cube_full    : role, state, experience, quarter, employer_type -> 2^5 = 32
--                     (16 per employer_type setting, as in the 4-dimension design)
--   mv_cube_iceberg : same 32 cuboids, only cells with postings >= 10 kept
--   mv_cube_skill   : skill_category, role, quarter, employer_type   -> 2^4 = 16

-- ---------------------------------------------------------------------------
-- Base relation: one row per (job, state). A job is in each state once, even when
-- listed in several cities of that state. state_weight = 1 / number of states of
-- the job, used to keep averages exact when state is rolled up.
-- ---------------------------------------------------------------------------
CREATE VIEW warehouse.v_cube_base AS
WITH job_state AS (
    SELECT DISTINCT b.job_key, l.state
    FROM warehouse.bridge_job_location b
    JOIN warehouse.dim_location l USING (location_key)
)
SELECT
    f.job_key,
    r.role_name                                            AS role,
    js.state,
    e.bucket                                               AS experience,
    d.year_quarter                                         AS quarter,
    CASE WHEN c.is_staffing_agency THEN 'agency' ELSE 'direct' END AS employer_type,
    -- salary midpoint, INR per year; NULL when no advertised salary
    (COALESCE(f.salary_min, f.salary_max) + COALESCE(f.salary_max, f.salary_min)) / 2
                                                           AS salary_mid,
    c.rating,
    1.0 / COUNT(*) OVER (PARTITION BY f.job_key)           AS state_weight
FROM warehouse.fact_job_posting f
JOIN job_state js                  USING (job_key)
JOIN warehouse.dim_role r          USING (role_key)
JOIN warehouse.dim_experience e    USING (experience_key)
JOIN warehouse.dim_date d          USING (date_key)
JOIN warehouse.dim_company c       USING (company_key);

-- ---------------------------------------------------------------------------
-- Full cube: all 2^5 = 32 group-bys in one statement.
-- AVG is an algebraic measure (SUM / COUNT). When state is a grouping column a job
-- appears once per cell, so plain AVG is exact. When state is rolled up a job
-- appears once per state it is listed in, so each row is weighted by 1/n_states.
-- ---------------------------------------------------------------------------
CREATE MATERIALIZED VIEW warehouse.mv_cube_full AS
SELECT
    GROUPING(role, state, experience, quarter, employer_type)          AS grouping_id,
    CASE WHEN GROUPING(role) = 1          THEN 'ALL' ELSE role          END AS role,
    CASE WHEN GROUPING(state) = 1         THEN 'ALL' ELSE state         END AS state,
    CASE WHEN GROUPING(experience) = 1    THEN 'ALL' ELSE experience    END AS experience,
    CASE WHEN GROUPING(quarter) = 1       THEN 'ALL' ELSE quarter       END AS quarter,
    CASE WHEN GROUPING(employer_type) = 1 THEN 'ALL' ELSE employer_type END AS employer_type,
    COUNT(DISTINCT job_key)                                            AS postings,
    COUNT(DISTINCT job_key) FILTER (WHERE salary_mid IS NOT NULL)      AS salary_postings,
    ROUND(CASE WHEN GROUPING(state) = 0 THEN AVG(salary_mid)
               ELSE SUM(salary_mid * state_weight)
                    / NULLIF(SUM(state_weight) FILTER (WHERE salary_mid IS NOT NULL), 0)
          END, 0)                                                      AS avg_salary,
    COUNT(DISTINCT job_key) FILTER (WHERE rating IS NOT NULL)          AS rated_postings,
    ROUND(CASE WHEN GROUPING(state) = 0 THEN AVG(rating)
               ELSE SUM(rating * state_weight)
                    / NULLIF(SUM(state_weight) FILTER (WHERE rating IS NOT NULL), 0)
          END, 2)                                                      AS avg_rating
FROM warehouse.v_cube_base
GROUP BY CUBE (role, state, experience, quarter, employer_type);

CREATE UNIQUE INDEX ux_mv_cube_full
    ON warehouse.mv_cube_full (role, state, experience, quarter, employer_type);

-- ---------------------------------------------------------------------------
-- Iceberg cube: same group-bys, but only cells with at least k = 10 postings.
-- k = 10: an average salary or rating over fewer than 10 postings is not reliable,
-- and the iceberg condition is anti-monotone (a cell below k has no child above k),
-- which is what lets iceberg algorithms (BUC) prune.
-- ---------------------------------------------------------------------------
CREATE MATERIALIZED VIEW warehouse.mv_cube_iceberg AS
SELECT
    GROUPING(role, state, experience, quarter, employer_type)          AS grouping_id,
    CASE WHEN GROUPING(role) = 1          THEN 'ALL' ELSE role          END AS role,
    CASE WHEN GROUPING(state) = 1         THEN 'ALL' ELSE state         END AS state,
    CASE WHEN GROUPING(experience) = 1    THEN 'ALL' ELSE experience    END AS experience,
    CASE WHEN GROUPING(quarter) = 1       THEN 'ALL' ELSE quarter       END AS quarter,
    CASE WHEN GROUPING(employer_type) = 1 THEN 'ALL' ELSE employer_type END AS employer_type,
    COUNT(DISTINCT job_key)                                            AS postings,
    COUNT(DISTINCT job_key) FILTER (WHERE salary_mid IS NOT NULL)      AS salary_postings,
    ROUND(CASE WHEN GROUPING(state) = 0 THEN AVG(salary_mid)
               ELSE SUM(salary_mid * state_weight)
                    / NULLIF(SUM(state_weight) FILTER (WHERE salary_mid IS NOT NULL), 0)
          END, 0)                                                      AS avg_salary,
    COUNT(DISTINCT job_key) FILTER (WHERE rating IS NOT NULL)          AS rated_postings,
    ROUND(CASE WHEN GROUPING(state) = 0 THEN AVG(rating)
               ELSE SUM(rating * state_weight)
                    / NULLIF(SUM(state_weight) FILTER (WHERE rating IS NOT NULL), 0)
          END, 2)                                                      AS avg_rating
FROM warehouse.v_cube_base
GROUP BY CUBE (role, state, experience, quarter, employer_type)
HAVING COUNT(DISTINCT job_key) >= 10;

CREATE UNIQUE INDEX ux_mv_cube_iceberg
    ON warehouse.mv_cube_iceberg (role, state, experience, quarter, employer_type);

-- ---------------------------------------------------------------------------
-- Skill cube: skill_category x role x quarter x employer_type through bridge_job_skill.
-- A job with three 'database' skills is one posting in the 'database' cell
-- (COUNT DISTINCT); skill_links counts the job-skill pairs.
-- ---------------------------------------------------------------------------
CREATE MATERIALIZED VIEW warehouse.mv_cube_skill AS
WITH base AS (
    SELECT
        f.job_key,
        s.skill_category,
        r.role_name   AS role,
        d.year_quarter AS quarter,
        CASE WHEN c.is_staffing_agency THEN 'agency' ELSE 'direct' END AS employer_type
    FROM warehouse.bridge_job_skill b
    JOIN warehouse.fact_job_posting f USING (job_key)
    JOIN warehouse.dim_skill s        USING (skill_key)
    JOIN warehouse.dim_role r         USING (role_key)
    JOIN warehouse.dim_date d         USING (date_key)
    JOIN warehouse.dim_company c      USING (company_key)
)
SELECT
    GROUPING(skill_category, role, quarter, employer_type)               AS grouping_id,
    CASE WHEN GROUPING(skill_category) = 1 THEN 'ALL' ELSE skill_category END AS skill_category,
    CASE WHEN GROUPING(role) = 1           THEN 'ALL' ELSE role           END AS role,
    CASE WHEN GROUPING(quarter) = 1        THEN 'ALL' ELSE quarter        END AS quarter,
    CASE WHEN GROUPING(employer_type) = 1  THEN 'ALL' ELSE employer_type  END AS employer_type,
    COUNT(DISTINCT job_key)                                              AS postings,
    COUNT(*)                                                             AS skill_links
FROM base
GROUP BY CUBE (skill_category, role, quarter, employer_type);

CREATE UNIQUE INDEX ux_mv_cube_skill
    ON warehouse.mv_cube_skill (skill_category, role, quarter, employer_type);

-- ---------------------------------------------------------------------------
-- Quarter trends as share of postings (sources differ in size per quarter, so raw
-- counts mostly show which source was active; shares are comparable).
-- ---------------------------------------------------------------------------

-- Share of a quarter's postings that are in each role.
CREATE VIEW warehouse.v_trend_role_share AS
SELECT
    c.quarter,
    c.employer_type,
    c.role,
    c.postings,
    t.postings                                         AS quarter_postings,
    ROUND(c.postings::numeric / t.postings, 4)         AS share
FROM warehouse.mv_cube_full c
JOIN warehouse.mv_cube_full t
  ON  t.quarter = c.quarter AND t.employer_type = c.employer_type
  AND t.role = 'ALL' AND t.state = 'ALL' AND t.experience = 'ALL'
WHERE c.state = 'ALL' AND c.experience = 'ALL'
  AND c.role <> 'ALL' AND c.quarter <> 'ALL';

-- Share of a quarter's postings (for one role or 'ALL') that ask for a skill category.
-- Denominator is all postings of that role and quarter, skills or not.
CREATE VIEW warehouse.v_trend_skill_category_share AS
SELECT
    s.quarter,
    s.employer_type,
    s.role,
    s.skill_category,
    s.postings,
    t.postings                                         AS quarter_postings,
    ROUND(s.postings::numeric / t.postings, 4)         AS share
FROM warehouse.mv_cube_skill s
JOIN warehouse.mv_cube_full t
  ON  t.quarter = s.quarter AND t.employer_type = s.employer_type AND t.role = s.role
  AND t.state = 'ALL' AND t.experience = 'ALL'
WHERE s.skill_category <> 'ALL' AND s.quarter <> 'ALL';

-- ---------------------------------------------------------------------------
-- Refresh: materialized views are snapshots; call after every warehouse load.
-- ---------------------------------------------------------------------------
CREATE FUNCTION warehouse.refresh_cubes() RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_full;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_iceberg;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_skill;
END;
$$;
