"""Mining pipeline: validate Apriori, mine itemsets and rules per scope, cluster roles.

KDD step: data mining, then pattern evaluation (thresholds, lift, silhouette). Results
replace the previous run in the warehouse mining_* tables (warehouse/sql/020).
Run with: python -m mining.run
"""

import json
import logging
import time

import pandas as pd
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sqlalchemy import Connection, text

from backend.app.core.logging import setup_logging
from backend.app.db.engine import get_engine
from mining.apriori import apriori, association_rules
from mining.clustering import (
    RANDOM_STATE,
    SEEDS,
    SILHOUETTE_SAMPLE,
    build_documents,
    choose_k,
    describe_clusters,
    fit_clusters,
    representative_seed,
    select_k,
    vectorise,
)
from mining.transactions import load_skill_transactions
from mining.validate import compare_algorithms

logger = logging.getLogger(__name__)

# Thresholds (evaluation step; see docs/DECISIONS.md)
MIN_SUPPORT = 0.02  # >= 2% of postings: ~188 overall, ~39 in AI & ML
MIN_CONFIDENCE = 0.4
MIN_LIFT = 1.5  # keep only clearly positive correlation
VALIDATION_SUPPORTS = (0.02, 0.01, 0.005)  # lower support = more itemsets = harder test
K_VALUES = range(4, 13)  # silhouette and ARI reported for each k (evaluation)
# k rule (user decision, session 5): silhouette is flat on this text data, so k is chosen
# on mean ARI over 5 seeds. Keep the readable k = 9 (separate Azure data engineering,
# vision and NLP clusters) while its mean ARI is within 0.02 of the best k; otherwise
# switch to the best k.
PREFERRED_K = 9
ARI_TOLERANCE = 0.02
SCOPES = ("ALL", "AI & ML", "Data")


def clear_results(conn: Connection) -> None:
    """Delete the previous run (results are rebuilt, like the bridges in etl/load.py)."""
    for table in (
        "mining_job_cluster",
        "mining_cluster",
        "mining_k_selection",
        "mining_rule",
        "mining_itemset",
        "mining_run",
    ):
        conn.execute(text(f"DELETE FROM warehouse.{table}"))


def record_run(conn: Connection, **run) -> None:
    run["params"] = json.dumps(run["params"])
    run.setdefault("matches_own", None)
    run.setdefault("runtime_ms", None)
    conn.execute(
        text("""
            INSERT INTO warehouse.mining_run (task, algorithm, scope, params, n_transactions,
                result_count, runtime_ms, matches_own)
            VALUES (:task, :algorithm, :scope, CAST(:params AS jsonb), :n_transactions,
                :result_count, :runtime_ms, :matches_own)
        """),
        run,
    )


def validate_apriori(conn: Connection, transactions: list[set[str]]) -> None:
    """Own Apriori vs mlxtend apriori and fpgrowth at several support levels."""
    for min_support in VALIDATION_SUPPORTS:
        for r in compare_algorithms(transactions, min_support):
            record_run(
                conn,
                task="validation",
                algorithm=r["algorithm"],
                scope="ALL",
                params={"min_support": min_support},
                n_transactions=len(transactions),
                result_count=r["itemsets"],
                runtime_ms=round(r["runtime_ms"], 1),
                matches_own=r["matches_own"],
            )
            logger.info(
                "validate %s @ %.3f: %d itemsets, %.0f ms, match=%s",
                r["algorithm"],
                min_support,
                r["itemsets"],
                r["runtime_ms"],
                r["matches_own"],
            )


def mine_scope(conn: Connection, scope: str, transactions: list[set[str]]) -> None:
    """Frequent itemsets and association rules for one scope, stored in the warehouse."""
    n = len(transactions)
    start = time.perf_counter()
    itemsets = apriori(transactions, MIN_SUPPORT)
    itemset_ms = (time.perf_counter() - start) * 1000
    rules = association_rules(itemsets, MIN_CONFIDENCE, MIN_LIFT)
    conn.execute(
        text("""INSERT INTO warehouse.mining_itemset (scope, items, size, support, support_count)
                VALUES (:scope, :items, :size, :support, :count)"""),
        [
            {
                "scope": scope,
                "items": list(i),
                "size": len(i),
                "support": round(s, 4),
                "count": round(s * n),
            }
            for i, s in itemsets.items()
        ],
    )
    if rules:
        conn.execute(
            text("""INSERT INTO warehouse.mining_rule
                    (scope, antecedent, consequent, support, confidence, lift)
                    VALUES (:scope, :antecedent, :consequent, :support, :confidence, :lift)"""),
            [
                {
                    "scope": scope,
                    "antecedent": list(r["antecedent"]),
                    "consequent": list(r["consequent"]),
                    "support": round(r["support"], 4),
                    "confidence": round(r["confidence"], 4),
                    "lift": round(r["lift"], 3),
                }
                for r in rules
            ],
        )
    params = {"min_support": MIN_SUPPORT}
    record_run(
        conn,
        task="itemsets",
        algorithm="own_apriori",
        scope=scope,
        params=params,
        n_transactions=n,
        result_count=len(itemsets),
        runtime_ms=round(itemset_ms, 1),
    )
    record_run(
        conn,
        task="rules",
        algorithm="own_apriori",
        scope=scope,
        params={**params, "min_confidence": MIN_CONFIDENCE, "min_lift": MIN_LIFT},
        n_transactions=n,
        result_count=len(rules),
    )
    logger.info(
        "mine %s: %d transactions, %d itemsets, %d rules", scope, n, len(itemsets), len(rules)
    )


def cluster_roles(conn: Connection, postings: pd.DataFrame) -> None:
    """TF-IDF + k-means: mean/std of silhouette and ARI over 5 seeds for every k in
    K_VALUES, k by the ARI rule, then the final model with the median-ARI seed (stored)."""
    matrix, vectoriser = vectorise(build_documents(postings))
    scores, runs = select_k(matrix, K_VALUES, postings["role"])
    k = choose_k(scores, PREFERRED_K, ARI_TOLERANCE)
    seed = representative_seed(runs, k)
    start = time.perf_counter()
    model = fit_clusters(matrix, k, random_state=seed)
    runtime_ms = (time.perf_counter() - start) * 1000
    clusters = describe_clusters(model, vectoriser, postings)
    final = {
        "silhouette": silhouette_score(
            matrix,
            model.labels_,
            metric="cosine",
            sample_size=min(SILHOUETTE_SAMPLE, matrix.shape[0]),
            random_state=RANDOM_STATE,
        ),
        "ari_vs_role": adjusted_rand_score(postings["role"], model.labels_),
    }

    conn.execute(
        text("""INSERT INTO warehouse.mining_k_selection
                (k, silhouette, silhouette_std, ari_vs_role, ari_std, n_seeds, is_chosen)
                VALUES (:k, :silhouette, :silhouette_std, :ari, :ari_std, :n_seeds, :chosen)"""),
        [
            {
                "k": int(r.k),
                "silhouette": round(r.silhouette, 4),
                "silhouette_std": round(r.silhouette_std, 4),
                "ari": round(r.ari_vs_role, 4),
                "ari_std": round(r.ari_std, 4),
                "n_seeds": int(r.n_seeds),
                "chosen": int(r.k) == k,
            }
            for r in scores.itertuples()
        ],
    )
    conn.execute(
        text("""INSERT INTO warehouse.mining_cluster
                (cluster_id, label, size, top_terms, dominant_role, role_purity)
                VALUES (:cluster_id, :label, :size, :top_terms, :dominant_role, :role_purity)"""),
        [{**r, "role_purity": round(r["role_purity"], 4)} for r in clusters.to_dict("records")],
    )
    conn.execute(
        text("INSERT INTO warehouse.mining_job_cluster (job_key, cluster_id) VALUES (:j, :c)"),
        [
            {"j": int(j), "c": int(c)}
            for j, c in zip(postings["job_key"], model.labels_, strict=True)
        ],
    )
    record_run(
        conn,
        task="clustering",
        algorithm="kmeans",
        scope="ALL",
        params={
            "k": k,
            "k_values": list(K_VALUES),
            "features": matrix.shape[1],
            "random_state": seed,
            "seeds": list(SEEDS),
            "preferred_k": PREFERRED_K,
            "ari_tolerance": ARI_TOLERANCE,
            "silhouette": round(float(final["silhouette"]), 4),
            "ari_vs_role": round(float(final["ari_vs_role"]), 4),
        },
        n_transactions=len(postings),
        result_count=k,
        runtime_ms=round(runtime_ms, 1),
    )
    logger.info(
        "cluster: k=%d silhouette=%.4f ari=%.3f, %d features",
        k,
        final["silhouette"],
        final["ari_vs_role"],
        matrix.shape[1],
    )


def run_mining() -> None:
    """Whole mining step in one transaction."""
    engine = get_engine()
    with engine.connect() as conn:
        postings = load_skill_transactions(conn)
    with engine.begin() as conn:
        clear_results(conn)
        validate_apriori(conn, list(postings["skills"]))
        for scope in SCOPES:
            subset = postings if scope == "ALL" else postings[postings["role_family"] == scope]
            mine_scope(conn, scope, list(subset["skills"]))
        cluster_roles(conn, postings)


if __name__ == "__main__":
    setup_logging()
    run_mining()
