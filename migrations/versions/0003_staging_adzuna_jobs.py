"""Create staging.adzuna_jobs and add date lineage columns to staging.naukri_seed.

KDD step: data integration. adzuna_jobs uses the same raw columns as naukri_seed
(so one transform pipeline serves both) plus the fields only Adzuna provides.
The seed has no posting date: it was scraped around 2026-04-10, so both dates are set
to that day with date_is_approximate = true (cubes use it at quarter level only).

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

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
SEED_SCRAPE_DATE = "2026-04-10"


def upgrade() -> None:
    op.create_table(
        "adzuna_jobs",
        sa.Column("staging_id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("adzuna_id", sa.Text, nullable=False, unique=True),
        *[sa.Column(name, sa.Text) for name in SEED_COLUMNS],
        sa.Column("category", sa.Text),
        sa.Column("location_area", sa.Text),  # JSON list, e.g. ["India","Karnataka","Bangalore"]
        sa.Column("latitude", sa.Float),
        sa.Column("longitude", sa.Float),
        sa.Column("salary_min", sa.Float),
        sa.Column("salary_max", sa.Float),
        sa.Column("salary_is_predicted", sa.Boolean),
        sa.Column("contract_type", sa.Text),
        sa.Column("contract_time", sa.Text),
        sa.Column("redirect_url", sa.Text),
        sa.Column("created_raw", sa.Text),  # Adzuna 'created' timestamp as sent
        sa.Column("posted_date", sa.Date),
        sa.Column("scrape_date", sa.Date, nullable=False),
        sa.Column("date_is_approximate", sa.Boolean, nullable=False),
        sa.Column("search_query", sa.Text, nullable=False),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), nullable=False),
        schema="staging",
    )
    op.add_column("naukri_seed", sa.Column("posted_date", sa.Date), schema="staging")
    op.add_column("naukri_seed", sa.Column("scrape_date", sa.Date), schema="staging")
    op.add_column("naukri_seed", sa.Column("date_is_approximate", sa.Boolean), schema="staging")
    op.execute(
        f"UPDATE staging.naukri_seed SET posted_date = DATE '{SEED_SCRAPE_DATE}', "
        f"scrape_date = DATE '{SEED_SCRAPE_DATE}', date_is_approximate = true"
    )


def downgrade() -> None:
    for col in ("date_is_approximate", "scrape_date", "posted_date"):
        op.drop_column("naukri_seed", col, schema="staging")
    op.drop_table("adzuna_jobs", schema="staging")
