"""Create OLAP cubes (materialized views) from warehouse/sql/010_cubes.sql.

Syllabus: data cube computation - full cube, iceberg cube, materialized views.
The SQL lives in the file so it can be read on its own; this migration only executes it.

Revision ID: 0006
Revises: 0005
"""

from pathlib import Path

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

SQL_FILE = Path(__file__).resolve().parents[2] / "warehouse" / "sql" / "010_cubes.sql"


def upgrade() -> None:
    op.execute(SQL_FILE.read_text())


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS warehouse.refresh_cubes()")
    op.execute("DROP VIEW IF EXISTS warehouse.v_trend_skill_category_share")
    op.execute("DROP VIEW IF EXISTS warehouse.v_trend_role_share")
    for mv in ("mv_cube_skill", "mv_cube_iceberg", "mv_cube_full"):
        op.execute(f"DROP MATERIALIZED VIEW IF EXISTS warehouse.{mv}")
    op.execute("DROP VIEW IF EXISTS warehouse.v_cube_base")
