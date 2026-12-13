"""Add mean/std over several seeds to warehouse.mining_k_selection (022_k_selection_seeds.sql).

Revision ID: 0011
Revises: 0010
"""

from pathlib import Path

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

SQL_FILE = Path(__file__).resolve().parents[2] / "warehouse" / "sql" / "022_k_selection_seeds.sql"


def upgrade() -> None:
    op.execute(SQL_FILE.read_text())


def downgrade() -> None:
    op.execute(
        "ALTER TABLE warehouse.mining_k_selection "
        "DROP COLUMN IF EXISTS silhouette_std, DROP COLUMN IF EXISTS ari_std, "
        "DROP COLUMN IF EXISTS n_seeds"
    )
