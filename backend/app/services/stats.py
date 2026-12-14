"""DAV statistics: serve the JSON saved by analysis/dav_analysis.ipynb, never recompute."""

import json
from functools import lru_cache
from pathlib import Path

STATS_JSON = Path(__file__).resolve().parents[3] / "analysis" / "output" / "dav_stats.json"


class StatsNotBuilt(Exception):
    """The notebook (or python -m analysis.dav_stats) has not written the JSON yet."""


@lru_cache(maxsize=1)
def _load(path: Path, mtime: float) -> dict:
    # mtime is part of the cache key, so a rebuilt file is picked up without a restart
    return json.loads(path.read_text())


def load_stats(path: Path | None = None) -> dict:
    """The saved statistics, read from disk once per file version."""
    path = path or STATS_JSON
    if not path.exists():
        raise StatsNotBuilt(f"{path.name} not found")
    return _load(path, path.stat().st_mtime)
