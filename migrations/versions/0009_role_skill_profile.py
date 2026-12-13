"""Create the role skill profile view from warehouse/sql/021_role_skill_profile.sql.

Used by resume matching (weighted Jaccard against role profiles).

Revision ID: 0009
Revises: 0008
"""

from pathlib import Path

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

SQL_FILE = Path(__file__).resolve().parents[2] / "warehouse" / "sql" / "021_role_skill_profile.sql"
REFRESH_011 = """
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
$$
"""


def upgrade() -> None:
    op.execute(SQL_FILE.read_text())


def downgrade() -> None:
    op.execute(REFRESH_011)
    op.execute("DROP MATERIALIZED VIEW IF EXISTS warehouse.mv_role_skill_profile")
