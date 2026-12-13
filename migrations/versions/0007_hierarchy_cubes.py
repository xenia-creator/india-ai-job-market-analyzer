"""Add fact.search_query and the hierarchy (ROLLUP) cubes and skill penetration cube.

Syllabus: concept hierarchies, ROLLUP vs CUBE, materialized views; KDD evaluation
(selection-bias caveat). SQL lives in warehouse/sql/003_fact_search_query.sql and
warehouse/sql/011_hierarchy_cubes.sql; this migration only executes it.

Revision ID: 0007
Revises: 0006
"""

from pathlib import Path

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

SQL_DIR = Path(__file__).resolve().parents[2] / "warehouse" / "sql"
TREND_ROLE_SHARE_010 = """
CREATE VIEW warehouse.v_trend_role_share AS
SELECT c.quarter, c.employer_type, c.role, c.postings, t.postings AS quarter_postings,
       ROUND(c.postings::numeric / t.postings, 4) AS share
FROM warehouse.mv_cube_full c
JOIN warehouse.mv_cube_full t
  ON t.quarter = c.quarter AND t.employer_type = c.employer_type
 AND t.role = 'ALL' AND t.state = 'ALL' AND t.experience = 'ALL'
WHERE c.state = 'ALL' AND c.experience = 'ALL' AND c.role <> 'ALL' AND c.quarter <> 'ALL'
"""
SKILL_CATEGORY_SHARE_010 = """
CREATE VIEW warehouse.v_trend_skill_category_share AS
SELECT s.quarter, s.employer_type, s.role, s.skill_category, s.postings,
       t.postings AS quarter_postings, ROUND(s.postings::numeric / t.postings, 4) AS share
FROM warehouse.mv_cube_skill s
JOIN warehouse.mv_cube_full t
  ON t.quarter = s.quarter AND t.employer_type = s.employer_type AND t.role = s.role
 AND t.state = 'ALL' AND t.experience = 'ALL'
WHERE s.skill_category <> 'ALL' AND s.quarter <> 'ALL'
"""
REFRESH_010 = """
CREATE OR REPLACE FUNCTION warehouse.refresh_cubes() RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_full;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_iceberg;
    REFRESH MATERIALIZED VIEW warehouse.mv_cube_skill;
END;
$$
"""


def upgrade() -> None:
    op.execute((SQL_DIR / "003_fact_search_query.sql").read_text())
    op.execute((SQL_DIR / "011_hierarchy_cubes.sql").read_text())


def downgrade() -> None:
    op.execute(REFRESH_010)
    op.execute("DROP VIEW IF EXISTS warehouse.v_trend_skill_penetration")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS warehouse.mv_skill_penetration")
    op.execute("DROP VIEW IF EXISTS warehouse.v_trend_role_share")
    op.execute(TREND_ROLE_SHARE_010)
    op.execute("DROP VIEW IF EXISTS warehouse.v_quarter_collection")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS warehouse.mv_cube_hier_skill")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS warehouse.mv_cube_hier")
    op.execute("DROP VIEW IF EXISTS warehouse.v_hier_base")
    op.execute(SKILL_CATEGORY_SHARE_010)
    op.execute("ALTER TABLE warehouse.fact_job_posting DROP COLUMN IF EXISTS search_query")
