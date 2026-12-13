"""KDD process summary: preprocessing steps with before/after counts, warehouse sizes."""

from sqlalchemy import Connection, select, text
from sqlalchemy.orm import Session

from backend.app.db.models import PipelineStep

# Which KDD stage each preprocessing function implements (Han & Kamber, ch. 1 and 3).
STEP_STAGE = {
    "select_posting_window": "selection",
    "filter_recent_postings": "selection",
    "skills_from_tags": "transformation",
    "extract_skills_from_text": "transformation",
    "extract_experience_from_text": "cleaning",
    "parse_experience": "cleaning",
    "clean_locations": "cleaning",
    "normalise_skills": "cleaning",
    "reclassify_roles": "transformation",
    "select_in_scope_roles": "selection",
    "parse_salary_text": "transformation",
    "clean_salary": "cleaning",
    "remove_duplicates": "cleaning",
}

WAREHOUSE_COUNTS = {
    "fact_job_posting": "SELECT COUNT(*) FROM warehouse.fact_job_posting",
    "dim_company": "SELECT COUNT(*) FROM warehouse.dim_company",
    "dim_skill": "SELECT COUNT(*) FROM warehouse.dim_skill",
    "dim_location": "SELECT COUNT(*) FROM warehouse.dim_location",
    "dim_role": "SELECT COUNT(*) FROM warehouse.dim_role",
    "dim_date": "SELECT COUNT(*) FROM warehouse.dim_date",
    "bridge_job_skill": "SELECT COUNT(*) FROM warehouse.bridge_job_skill",
    "bridge_job_location": "SELECT COUNT(*) FROM warehouse.bridge_job_location",
    "staffing_agencies": "SELECT COUNT(*) FROM warehouse.dim_company WHERE is_staffing_agency",
    "postings_with_salary": (
        "SELECT COUNT(*) FROM warehouse.fact_job_posting WHERE salary_min IS NOT NULL"
    ),
}


def steps(conn: Connection) -> list[dict]:
    """Every recorded preprocessing step per source, in run order."""
    with Session(bind=conn) as session:
        rows = session.scalars(
            select(PipelineStep).order_by(PipelineStep.source, PipelineStep.step_order)
        ).all()
        return [
            {
                "source": r.source,
                "step_order": r.step_order,
                "step": r.step,
                "stage": STEP_STAGE.get(r.step, "transformation"),
                "rows_in": r.rows_in,
                "rows_out": r.rows_out,
                "details": r.details,
            }
            for r in rows
        ]


def summary(conn: Connection) -> dict:
    """Steps, warehouse table sizes, postings per source, cube and mining sizes."""
    warehouse = {name: conn.execute(text(sql)).scalar() for name, sql in WAREHOUSE_COUNTS.items()}
    sources = conn.execute(
        text("""
        SELECT s.source_name AS source, s.source_type, s.licence, COUNT(*) AS postings
        FROM warehouse.fact_job_posting f JOIN warehouse.dim_source s USING (source_key)
        GROUP BY 1, 2, 3 ORDER BY postings DESC
    """)
    ).mappings()
    mining = (
        conn.execute(
            text("""
        SELECT (SELECT COUNT(*) FROM warehouse.mining_itemset) AS itemsets,
               (SELECT COUNT(*) FROM warehouse.mining_rule) AS rules,
               (SELECT COUNT(*) FROM warehouse.mining_cluster) AS clusters
    """)
        )
        .mappings()
        .one()
    )
    return {
        "steps": steps(conn),
        "sources": [dict(r) for r in sources],
        "warehouse": warehouse,
        "mining": dict(mining),
    }
