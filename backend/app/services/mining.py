"""Read stored mining results (written by mining/run.py) for the API."""

from decimal import Decimal

from sqlalchemy import Connection, text

from etl.transform import load_recommend_exclude, load_umbrella_skills

MIN_SHARE_IN = 0.05  # a cluster term must appear in at least 5% of the cluster's postings
NAME_MAX_SHARE_OUT = 0.05  # name terms: rare outside the cluster (< 5% of other postings)
SHOWN_TERMS = 6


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


def rules(
    conn: Connection,
    scope: str,
    skill: str | None,
    min_lift: float,
    limit: int,
    hide_umbrella: bool = True,
) -> dict:
    """Association rules of a scope (optionally with `skill` in the antecedent), by lift.

    hide_umbrella drops rules made only of umbrella terms (etl/maps/umbrella_skills.csv),
    e.g. {machine learning} -> {artificial intelligence}. A display filter: the stored
    rules are not re-mined.
    """
    skill_filter = "AND :skill = ANY(antecedent)" if skill else ""
    umbrella_filter = (
        "AND NOT (antecedent || consequent) <@ CAST(:umbrella AS text[])" if hide_umbrella else ""
    )
    params = {
        "scope": scope,
        "skill": skill,
        "min_lift": min_lift,
        "limit": limit,
        "umbrella": sorted(load_umbrella_skills()),
    }
    where = f"scope = :scope AND lift >= :min_lift {skill_filter}"
    found = _rows(
        conn,
        f"""
        SELECT antecedent, consequent, support, confidence, lift FROM warehouse.mining_rule
        WHERE {where} {umbrella_filter}
        ORDER BY lift DESC, confidence DESC LIMIT :limit
    """,
        params,
    )
    counts = conn.execute(
        text(f"""
        SELECT COUNT(*) AS total,
               COUNT(*) FILTER (WHERE (antecedent || consequent) <@ CAST(:umbrella AS text[]))
                 AS umbrella_only
        FROM warehouse.mining_rule WHERE {where}
    """),
        params,
    ).one()
    run_params = conn.execute(
        text("""
        SELECT params FROM warehouse.mining_run WHERE task = 'rules' AND scope = :scope
    """),
        {"scope": scope},
    ).scalar_one()
    return {
        "scope": scope,
        **run_params,
        "total_rules": counts.total,
        "umbrella_only_rules": counts.umbrella_only,
        "rules": found,
    }


def cluster_skill_contrast(conn: Connection) -> list[dict]:
    """Per cluster and skill: share of the cluster's postings vs share of all other postings.

    Cluster evaluation / description: a skill is distinctive for a cluster when it is
    common inside (share_in) and rare outside (share_out). Uses the stored cluster
    assignment, so clustering is not re-run.
    """
    return _rows(
        conn,
        """
        WITH sizes AS (
            SELECT cluster_id, COUNT(*) AS n FROM warehouse.mining_job_cluster GROUP BY cluster_id
        ), counts AS (
            SELECT jc.cluster_id, s.skill_name AS skill, COUNT(DISTINCT jc.job_key) AS c
            FROM warehouse.mining_job_cluster jc
            JOIN warehouse.bridge_job_skill b USING (job_key)
            JOIN warehouse.dim_skill s USING (skill_key)
            GROUP BY 1, 2
        ), overall AS (SELECT skill, SUM(c) AS c FROM counts GROUP BY skill)
        SELECT k.cluster_id, k.skill,
               k.c::float / z.n AS share_in,
               (o.c - k.c)::float / ((SELECT SUM(n) FROM sizes) - z.n) AS share_out
        FROM counts k JOIN sizes z USING (cluster_id) JOIN overall o USING (skill)
        WHERE k.c::float / z.n >= :min_share_in
        ORDER BY k.cluster_id, k.c::float / z.n - (o.c - k.c)::float
                 / ((SELECT SUM(n) FROM sizes) - z.n) DESC
    """,
        {"min_share_in": MIN_SHARE_IN},
    )


def _contains(longer: str, term: str) -> bool:
    return longer != term and f" {term} " in f" {longer} "


def pick_terms(ranked: list[str], n: int) -> list[str]:
    """Top n terms in rank order, dropping a term when another shown term contains it as
    a whole word ('azure' when 'azure data factory' is shown)."""
    shown: list[str] = []
    for term in ranked:
        if any(_contains(s, term) for s in shown):
            continue
        shown = [s for s in shown if not _contains(term, s)] + [term]
        if len(shown) == n:
            break
    return shown


def describe_cluster(cluster: dict, contrast: list[dict]) -> dict:
    """Display fields for one cluster: distinctive skills and a short readable name.

    Terms are ranked by share_in - share_out (percentage-point difference), so two
    clusters with the same dominant role show their different tool stacks. Generic
    terms (recommend_exclude) are skipped. Name = dominant role + up to 2 terms that
    are rare outside the cluster.
    """
    generic = load_recommend_exclude()
    role = cluster["dominant_role"]
    candidates = [c for c in contrast if c["skill"] not in generic and c["skill"] != role]
    shown = pick_terms([c["skill"] for c in candidates], SHOWN_TERMS)
    terms = [c for c in candidates if c["skill"] in shown]
    name_terms = [c["skill"] for c in terms if c["share_out"] < NAME_MAX_SHARE_OUT][:2]
    return {
        **cluster,
        "name": " · ".join([role, ", ".join(name_terms)]) if name_terms else role,
        "name_terms": name_terms,
        "distinctive_terms": [
            {
                k: round(c[k], 4) if k != "skill" else c[k]
                for k in ("skill", "share_in", "share_out")
            }
            for c in terms
        ],
    }


def clustering(conn: Connection) -> dict:
    """Chosen k, its scores, the silhouette for every k tried, and cluster profiles."""
    contrast = cluster_skill_contrast(conn)
    params = conn.execute(
        text("SELECT params FROM warehouse.mining_run WHERE task = 'clustering'")
    ).scalar_one()
    return {
        "k": params["k"],
        "silhouette": params["silhouette"],
        "ari_vs_role": params["ari_vs_role"],
        "random_state": params.get("random_state"),
        "seeds": params.get("seeds", []),
        "preferred_k": params.get("preferred_k"),
        "ari_tolerance": params.get("ari_tolerance"),
        "k_selection": _rows(conn, "SELECT * FROM warehouse.mining_k_selection ORDER BY k"),
        "clusters": [
            describe_cluster(c, [t for t in contrast if t["cluster_id"] == c["cluster_id"]])
            for c in _rows(conn, "SELECT * FROM warehouse.mining_cluster ORDER BY size DESC")
        ],
    }
