-- 021_role_skill_profile.sql
-- Role skill profiles for resume matching.
-- Weight of a skill in a role = share of the role's postings (with skills) that ask for it.
-- Kept only when share >= 0.02, the same threshold as min_support in pattern mining,
-- so the long tail of one-off skills does not dilute the profile.

CREATE MATERIALIZED VIEW warehouse.mv_role_skill_profile AS
WITH job_skill AS (
    SELECT r.role_name AS role, r.role_family, b.job_key, s.skill_name AS skill,
           s.skill_category
    FROM warehouse.bridge_job_skill b
    JOIN warehouse.fact_job_posting f USING (job_key)
    JOIN warehouse.dim_role r         USING (role_key)
    JOIN warehouse.dim_skill s        USING (skill_key)
),
role_size AS (
    SELECT role, COUNT(DISTINCT job_key) AS role_postings FROM job_skill GROUP BY role
)
SELECT
    j.role, j.role_family, j.skill, j.skill_category,
    COUNT(*)                                          AS postings,
    rs.role_postings,
    ROUND(COUNT(*)::numeric / rs.role_postings, 4)    AS weight
FROM job_skill j
JOIN role_size rs USING (role)
GROUP BY j.role, j.role_family, j.skill, j.skill_category, rs.role_postings
HAVING COUNT(*)::numeric / rs.role_postings >= 0.02;

CREATE UNIQUE INDEX ux_mv_role_skill_profile ON warehouse.mv_role_skill_profile (role, skill);

CREATE OR REPLACE FUNCTION warehouse.refresh_cubes() RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_full;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_iceberg;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_skill;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_hier;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_hier_skill;
    REFRESH MATERIALIZED VIEW warehouse.mv_skill_penetration;
    REFRESH MATERIALIZED VIEW warehouse.mv_role_skill_profile;
END;
$$;
