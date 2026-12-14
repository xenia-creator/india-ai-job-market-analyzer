"""DAV statistics endpoint: descriptive stats, hypothesis tests and outliers (precomputed)."""

from fastapi import APIRouter, HTTPException

from backend.app.services import stats

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("")
def get_stats() -> dict:
    """Every number on the Statistics page, as saved by the analysis notebook."""
    try:
        return stats.load_stats()
    except stats.StatsNotBuilt as err:
        raise HTTPException(
            status_code=503,
            detail="Statistics not built yet: run analysis/dav_analysis.ipynb "
            "or python -m analysis.dav_stats.",
        ) from err
