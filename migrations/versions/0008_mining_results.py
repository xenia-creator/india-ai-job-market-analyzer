"""Create the mining result tables from warehouse/sql/020_mining_results.sql.

Syllabus: frequent pattern mining, clustering. This migration only executes the SQL file.

Revision ID: 0008
Revises: 0007
"""

from pathlib import Path

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

SQL_FILE = Path(__file__).resolve().parents[2] / "warehouse" / "sql" / "020_mining_results.sql"
TABLES = (
    "mining_job_cluster",
    "mining_cluster",
    "mining_k_selection",
    "mining_rule",
    "mining_itemset",
    "mining_run",
)


def upgrade() -> None:
    op.execute(SQL_FILE.read_text())


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS warehouse.{table}")
