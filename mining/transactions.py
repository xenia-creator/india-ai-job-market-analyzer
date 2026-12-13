"""Skill transactions from the warehouse.

KDD step: data selection / transformation for mining. One transaction = the set of
skills of one posting (bridge_job_skill); postings without skills are left out.
"""

import pandas as pd
from sqlalchemy import Connection, text


def load_skill_transactions(conn: Connection) -> pd.DataFrame:
    """One row per posting with skills: job_key, role, role_family, title, skills (set)."""
    rows = pd.read_sql(
        text("""
            SELECT f.job_key, f.title, r.role_name AS role, r.role_family, s.skill_name
            FROM warehouse.bridge_job_skill b
            JOIN warehouse.fact_job_posting f USING (job_key)
            JOIN warehouse.dim_role r USING (role_key)
            JOIN warehouse.dim_skill s USING (skill_key)
        """),
        conn,
    )
    grouped = rows.groupby(["job_key", "title", "role", "role_family"])["skill_name"]
    return grouped.apply(set).rename("skills").reset_index()


def one_hot(transactions: list[set[str]]) -> pd.DataFrame:
    """Boolean posting x skill matrix, the input format mlxtend expects."""
    items = sorted({i for t in transactions for i in t})
    index = {item: j for j, item in enumerate(items)}
    matrix = [[False] * len(items) for _ in transactions]
    for row, t in zip(matrix, transactions, strict=True):
        for item in t:
            row[index[item]] = True
    return pd.DataFrame(matrix, columns=items)
