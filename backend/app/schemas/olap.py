"""Pydantic models for the OLAP API (roll up, drill down, slice, dice, pivot)."""

from typing import Literal

from pydantic import BaseModel, Field

Dimension = Literal["location", "date", "role", "experience", "skill"]
Measure = Literal[
    "postings", "salary_postings", "avg_salary", "rated_postings", "avg_rating", "skill_links"
]


class OlapQuery(BaseModel):
    """The state of an OLAP view: which level each dimension is shown at, and filters.

    A dimension missing from `levels` is rolled up to ALL. Filters map a level name
    (e.g. "state") to the values to keep: one value is a slice, several are a dice.
    """

    levels: dict[Dimension, str] = Field(default_factory=dict, examples=[{"location": "state"}])
    filters: dict[str, list[str]] = Field(default_factory=dict, examples=[{"year": ["2026"]}])
    exclude_agencies: bool = False


class OlapResult(BaseModel):
    operation: str
    cube: str
    query: OlapQuery
    columns: list[str]
    rows: list[dict[str, str | int | float | None]]


class RollUpRequest(BaseModel):
    query: OlapQuery = Field(default_factory=OlapQuery)
    dimension: Dimension


class DrillDownRequest(BaseModel):
    query: OlapQuery = Field(default_factory=OlapQuery)
    dimension: Dimension


class SliceRequest(BaseModel):
    query: OlapQuery = Field(default_factory=OlapQuery)
    level: str = Field(examples=["state"])
    value: str = Field(examples=["Karnataka"])


class DiceRequest(BaseModel):
    query: OlapQuery = Field(default_factory=OlapQuery)
    filters: dict[str, list[str]] = Field(
        examples=[{"state": ["Karnataka", "Maharashtra"], "role_family": ["AI & ML"]}]
    )


class PivotRequest(BaseModel):
    query: OlapQuery = Field(default_factory=OlapQuery)
    rows: Dimension
    columns: Dimension
    measure: Measure = "postings"


class PivotResult(BaseModel):
    cube: str
    query: OlapQuery
    row_level: str
    column_level: str
    measure: Measure
    row_headers: list[str]
    column_headers: list[str]
    cells: list[list[float | int | None]]


class CubeInfo(BaseModel):
    name: str
    description: str
    cuboids: int
    cells: int


class TrendResult(BaseModel):
    """A time trend as shares, with the per-quarter selection-bias caveat columns."""

    metric: str
    caveat: str
    rows: list[dict[str, str | int | float | bool | None]]
