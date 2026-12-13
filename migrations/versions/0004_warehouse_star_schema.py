"""Create the warehouse star schema from warehouse/sql/001_star_schema.sql.

Syllabus: data warehouse, star schema. The DDL lives in the SQL file so it can be
read on its own; this migration only executes it.

Revision ID: 0004
Revises: 0003
"""

from pathlib import Path

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

DDL_FILE = Path(__file__).resolve().parents[2] / "warehouse" / "sql" / "001_star_schema.sql"
TABLES = (
    "bridge_job_location",
    "bridge_job_skill",
    "fact_job_posting",
    "dim_skill",
    "dim_source",
    "dim_experience",
    "dim_role",
    "dim_company",
    "dim_location",
    "dim_date",
)


def upgrade() -> None:
    op.execute(DDL_FILE.read_text())


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS warehouse.{table}")
