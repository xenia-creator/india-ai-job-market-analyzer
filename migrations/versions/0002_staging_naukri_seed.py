"""Create staging.naukri_seed: the seed CSV stored as is (all TEXT) plus lineage columns.

KDD step: data integration (raw landing zone; never edited by hand).

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Original CSV header -> staging column (snake_case so SQL needs no quoting).
RAW_COLUMNS = [
    "row_index",  # unnamed first CSV column
    "title",
    "company_name",
    "location",
    "tags_and_skills",
    "experience",
    "minimum_experience",
    "maximum_experience",
    "job_description",
    "skills_list",
    "role_category",
    "all_skills",
    "skill_set",
    "exp_bucket",
]


def upgrade() -> None:
    op.create_table(
        "naukri_seed",
        sa.Column("staging_id", sa.Integer, primary_key=True, autoincrement=True),
        *[sa.Column(name, sa.Text) for name in RAW_COLUMNS],
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), nullable=False),
        schema="staging",
    )


def downgrade() -> None:
    op.drop_table("naukri_seed", schema="staging")
