"""Create staging.naukri_hf and add AmbitionBox rating columns to dim_company.

KDD step: data integration. naukri_hf holds the Hugging Face Naukri dataset
(muhammetakkurt/naukri-jobs-dataset, CC BY-NC 4.0) with the seed's raw columns plus the
fields only this source provides. Rating columns come from warehouse/sql/002_company_rating.sql.

Revision ID: 0005
Revises: 0004
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

DDL_FILE = Path(__file__).resolve().parents[2] / "warehouse" / "sql" / "002_company_rating.sql"
SEED_COLUMNS = [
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
        "naukri_hf",
        sa.Column("staging_id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.Text, nullable=False),  # not unique in the file (12 repeats)
        *[sa.Column(name, sa.Text) for name in SEED_COLUMNS],
        sa.Column("company_id", sa.BigInteger),
        sa.Column("salary_text", sa.Text),  # e.g. "12-15 Lacs PA", "Not disclosed"
        sa.Column("is_consultant", sa.Boolean),  # posted by a recruitment consultant
        sa.Column("ambitionbox_rating", sa.Numeric(2, 1)),
        sa.Column("ambitionbox_reviews", sa.Integer),
        sa.Column("jd_url", sa.Text),
        sa.Column("created_raw", sa.Text),  # createdDate as sent
        sa.Column("posted_date", sa.Date),
        sa.Column("scrape_date", sa.Date, nullable=False),
        sa.Column("date_is_approximate", sa.Boolean, nullable=False),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), nullable=False),
        schema="staging",
    )
    op.execute(DDL_FILE.read_text())


def downgrade() -> None:
    op.execute("ALTER TABLE warehouse.dim_company DROP COLUMN rating, DROP COLUMN review_count")
    op.drop_table("naukri_hf", schema="staging")
