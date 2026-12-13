"""Pydantic models for frequent pattern mining and clustering results."""

from typing import Literal

from pydantic import BaseModel

Scope = Literal["ALL", "AI & ML", "Data"]


class ValidationRun(BaseModel):
    algorithm: str
    min_support: float
    itemsets: int
    runtime_ms: float
    matches_own: bool


class Itemset(BaseModel):
    items: list[str]
    size: int
    support: float
    support_count: int


class Rule(BaseModel):
    antecedent: list[str]
    consequent: list[str]
    support: float
    confidence: float
    lift: float


class RulesResult(BaseModel):
    scope: Scope
    min_support: float
    min_confidence: float
    min_lift: float
    rules: list[Rule]


class KScore(BaseModel):
    k: int
    silhouette: float
    ari_vs_role: float
    is_chosen: bool


class Cluster(BaseModel):
    cluster_id: int
    label: str
    size: int
    top_terms: list[str]
    dominant_role: str
    role_purity: float


class ClusteringResult(BaseModel):
    k: int
    silhouette: float
    ari_vs_role: float
    k_selection: list[KScore]
    clusters: list[Cluster]
