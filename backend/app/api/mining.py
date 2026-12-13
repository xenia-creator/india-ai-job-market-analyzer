"""Mining endpoints: Apriori validation, frequent itemsets, association rules, clusters."""

from fastapi import APIRouter, Query

from backend.app.db.engine import get_engine
from backend.app.schemas.mining import (
    ClusteringResult,
    Itemset,
    RulesResult,
    Scope,
    ValidationRun,
)
from backend.app.services import mining

router = APIRouter(prefix="/mining", tags=["mining"])


@router.get("/validation", response_model=list[ValidationRun])
def validation() -> list[dict]:
    """Our Apriori vs mlxtend apriori and fpgrowth: same itemsets? how fast?"""
    with get_engine().connect() as conn:
        return mining.validation(conn)


@router.get("/itemsets", response_model=list[Itemset])
def itemsets(
    scope: Scope = "ALL", min_size: int = Query(1, ge=1), limit: int = Query(50, ge=1, le=500)
) -> list[dict]:
    """Frequent skill sets (support >= min_support) overall or per role family."""
    with get_engine().connect() as conn:
        return mining.itemsets(conn, scope, min_size, limit)


@router.get("/rules", response_model=RulesResult)
def rules(
    scope: Scope = "ALL",
    skill: str | None = None,
    min_lift: float = Query(1.5, ge=0),
    limit: int = Query(50, ge=1, le=500),
    hide_umbrella: bool = True,
) -> dict:
    """Association rules A -> C with support, confidence, lift; filter by antecedent skill.

    hide_umbrella (default on) hides rules made only of umbrella terms.
    """
    with get_engine().connect() as conn:
        return mining.rules(conn, scope, skill, min_lift, limit, hide_umbrella)


@router.get("/clusters", response_model=ClusteringResult)
def clusters() -> dict:
    """K-means role clusters on TF-IDF of title + skills, with silhouette per k."""
    with get_engine().connect() as conn:
        return mining.clustering(conn)
