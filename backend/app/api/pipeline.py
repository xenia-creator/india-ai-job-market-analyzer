"""KDD pipeline endpoint: what each preprocessing step did, and what the warehouse holds."""

from fastapi import APIRouter
from pydantic import BaseModel

from backend.app.db.engine import get_engine
from backend.app.services import pipeline

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


class Step(BaseModel):
    source: str
    step_order: int
    step: str
    stage: str
    rows_in: int
    rows_out: int
    details: str


class Source(BaseModel):
    source: str
    source_type: str
    licence: str | None
    postings: int


class PipelineSummary(BaseModel):
    steps: list[Step]
    sources: list[Source]
    warehouse: dict[str, int]
    mining: dict[str, int]


@router.get("", response_model=PipelineSummary)
def summary() -> dict:
    """Before/after counts per step and source, warehouse and mining sizes."""
    with get_engine().connect() as conn:
        return pipeline.summary(conn)
