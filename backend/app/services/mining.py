"""Read stored mining results (written by mining/run.py) for the API."""

from decimal import Decimal

from sqlalchemy import Connection, text


def _rows(conn: Connection, sql: str, params: dict | None = None) -> list[dict]:
    result = conn.execute(text(sql), params or {}).mappings()
    return [{k: float(v) if isinstance(v, Decimal) else v for k, v in r.items()} for r in result]


def validation(conn: Connection) -> list[dict]:
    """Own Apriori vs mlxtend apriori / fpgrowth: itemset count, runtime, match."""
    return _rows(
        conn,
        """
        SELECT algorithm, (params->>'min_support')::float AS min_support,
               result_count AS itemsets, runtime_ms, matches_own
        FROM warehouse.mining_run WHERE task = 'validation'
        ORDER BY min_support DESC, run_id
    """,
    )


def itemsets(conn: Connection, scope: str, min_size: int, limit: int) -> list[dict]:
    """Frequent itemsets of a scope, most supported first."""
    return _rows(
        conn,
        """
        SELECT items, size, support, support_count FROM warehouse.mining_itemset
        WHERE scope = :scope AND size >= :min_size
        ORDER BY support DESC, items LIMIT :limit
    """,
        {"scope": scope, "min_size": min_size, "limit": limit},
    )


def rules(conn: Connection, scope: str, skill: str | None, min_lift: float, limit: int) -> dict:
    """Association rules of a scope (optionally with `skill` in the antecedent), by lift."""
    skill_filter = "AND :skill = ANY(antecedent)" if skill else ""
    found = _rows(
        conn,
        f"""
        SELECT antecedent, consequent, support, confidence, lift FROM warehouse.mining_rule
        WHERE scope = :scope AND lift >= :min_lift {skill_filter}
        ORDER BY lift DESC, confidence DESC LIMIT :limit
    """,
        {"scope": scope, "skill": skill, "min_lift": min_lift, "limit": limit},
    )
    params = conn.execute(
        text("""
        SELECT params FROM warehouse.mining_run WHERE task = 'rules' AND scope = :scope
    """),
        {"scope": scope},
    ).scalar_one()
    return {"scope": scope, **params, "rules": found}


def clustering(conn: Connection) -> dict:
    """Chosen k, its scores, the silhouette for every k tried, and cluster profiles."""
    params = conn.execute(
        text("SELECT params FROM warehouse.mining_run WHERE task = 'clustering'")
    ).scalar_one()
    return {
        "k": params["k"],
        "silhouette": params["silhouette"],
        "ari_vs_role": params["ari_vs_role"],
        "k_selection": _rows(conn, "SELECT * FROM warehouse.mining_k_selection ORDER BY k"),
        "clusters": _rows(conn, "SELECT * FROM warehouse.mining_cluster ORDER BY size DESC"),
    }
