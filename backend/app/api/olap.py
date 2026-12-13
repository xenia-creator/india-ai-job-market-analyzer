"""OLAP endpoints: roll up, drill down, slice, dice, pivot over the materialized cubes.

Each operation takes the current view (OlapQuery), applies one OLAP operation and returns
the new view with its cells, so a client can chain operations.
"""

from fastapi import APIRouter, HTTPException

from backend.app.db.engine import get_engine
from backend.app.schemas.olap import (
    CubeInfo,
    DiceRequest,
    DrillDownRequest,
    OlapQuery,
    OlapResult,
    PivotRequest,
    PivotResult,
    RollUpRequest,
    SliceRequest,
    TrendResult,
)
from backend.app.services import olap

router = APIRouter(prefix="/olap", tags=["olap"])


def _run(query: OlapQuery, operation: str) -> dict:
    try:
        with get_engine().connect() as conn:
            return olap.run_query(conn, query, operation)
    except olap.OlapError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def _apply(operation, *args):
    try:
        return operation(*args)
    except olap.OlapError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/query", response_model=OlapResult)
def query(body: OlapQuery) -> dict:
    """Read the cuboid described by the query as it is."""
    return _run(body, "query")


@router.post("/roll-up", response_model=OlapResult)
def roll_up(body: RollUpRequest) -> dict:
    """Climb one level of a hierarchy (e.g. city -> state)."""
    return _run(_apply(olap.roll_up, body.query, body.dimension), "roll-up")


@router.post("/drill-down", response_model=OlapResult)
def drill_down(body: DrillDownRequest) -> dict:
    """Descend one level of a hierarchy (e.g. quarter -> month)."""
    return _run(_apply(olap.drill_down, body.query, body.dimension), "drill-down")


@router.post("/slice", response_model=OlapResult)
def slice_(body: SliceRequest) -> dict:
    """Fix one level to one value (e.g. state = Karnataka)."""
    return _run(_apply(olap.slice_, body.query, body.level, body.value), "slice")


@router.post("/dice", response_model=OlapResult)
def dice(body: DiceRequest) -> dict:
    """Keep a sub-cube: several values on one or more levels."""
    return _run(_apply(olap.dice, body.query, body.filters), "dice")


@router.post("/pivot", response_model=PivotResult)
def pivot(body: PivotRequest) -> dict:
    """Rotate the view into a rows x columns table of one measure."""
    try:
        with get_engine().connect() as conn:
            return olap.pivot(conn, body.query, body.rows, body.columns, body.measure)
    except olap.OlapError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/cubes", response_model=list[CubeInfo])
def cubes() -> list[dict]:
    """Cuboid and cell counts per materialized cube (full vs iceberg vs ROLLUP)."""
    with get_engine().connect() as conn:
        return olap.cube_summary(conn)


@router.get("/trends/skill-penetration", response_model=TrendResult)
def skill_penetration(
    role: str = "ALL", skill_category: str | None = None, exclude_agencies: bool = False
) -> dict:
    """Main trend metric: share of a role's postings mentioning each skill category."""
    with get_engine().connect() as conn:
        rows = olap.skill_penetration(conn, role, skill_category, exclude_agencies)
    return {"metric": "skill_penetration", "caveat": olap.TREND_CAVEAT, "rows": rows}


@router.get("/trends/role-share", response_model=TrendResult)
def role_share(exclude_agencies: bool = False) -> dict:
    """Share of each quarter's postings per role (biased by search queries, see caveat)."""
    with get_engine().connect() as conn:
        rows = olap.role_share(conn, exclude_agencies)
    return {"metric": "role_share", "caveat": olap.TREND_CAVEAT, "rows": rows}
