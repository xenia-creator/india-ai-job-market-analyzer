"""OLAP operations over the precomputed cubes (materialized views in warehouse/sql/011).

Syllabus: OLAP operations on a data cube.
  roll up    - climb a concept hierarchy (city -> state -> region -> ALL)
  drill down - descend it (ALL -> region -> state -> city)
  slice      - fix one dimension to one value
  dice       - keep a sub-cube: several values on one or more dimensions
  pivot      - rotate the result into a 2-D table (rows x columns)

Every answer is read from one cuboid of a materialized view, never recomputed from the
fact table: that is the point of materializing the cube. Because the views hold
COUNT(DISTINCT job_key) per cell, results are exact even for jobs listed in several cities.
"""

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import Connection, text

from backend.app.schemas.olap import Dimension, OlapQuery

# Concept hierarchies, coarse -> fine. Level names are also the cube column names.
HIERARCHIES: dict[str, list[str]] = {
    "location": ["region", "state", "city"],
    "date": ["year", "quarter", "month"],
    "role": ["role_family", "role"],
    "experience": ["experience"],
    "skill": ["skill_category", "skill"],
}


@dataclass(frozen=True)
class Cube:
    view: str
    hierarchies: dict[str, list[str]]
    measures: list[str]


POSTING_CUBE = Cube(
    view="warehouse.mv_cube_hier",
    hierarchies={d: HIERARCHIES[d] for d in ("location", "date", "role", "experience")},
    measures=["postings", "salary_postings", "avg_salary", "rated_postings", "avg_rating"],
)
SKILL_CUBE = Cube(
    view="warehouse.mv_cube_hier_skill",
    hierarchies={
        "skill": HIERARCHIES["skill"],
        "date": ["year", "quarter"],  # no month: seed dates are quarter level only
        "role": HIERARCHIES["role"],
    },
    measures=["postings", "skill_links"],
)


class OlapError(ValueError):
    """A request the cube cannot answer (unknown level, already at top, ...)."""


def dimension_of(level: str) -> str:
    """Return the dimension a level belongs to, e.g. 'state' -> 'location'."""
    for dimension, levels in HIERARCHIES.items():
        if level in levels:
            return dimension
    raise OlapError(f"unknown level '{level}'")


def choose_cube(query: OlapQuery) -> Cube:
    """Skill questions go to the skill cube (via bridge_job_skill), all others to postings."""
    dims = set(query.levels) | {dimension_of(level) for level in query.filters}
    return SKILL_CUBE if "skill" in dims else POSTING_CUBE


def normalise(query: OlapQuery) -> OlapQuery:
    """Validate a query and make filtered dimensions visible.

    A filter on a level finer than the level shown (or on a dimension rolled up to ALL)
    lowers that dimension to the filter's level: slicing state = Karnataka shows the
    Karnataka cell, it cannot be read from the region or ALL cell.
    """
    levels = dict(query.levels)
    for dimension, level in levels.items():
        if level not in HIERARCHIES[dimension]:
            raise OlapError(f"'{level}' is not a level of {dimension}: {HIERARCHIES[dimension]}")
    for level, values in query.filters.items():
        if not values:
            raise OlapError(f"filter on '{level}' has no values")
        dimension = dimension_of(level)
        order = HIERARCHIES[dimension]
        shown = levels.get(dimension)
        if shown is None or order.index(level) > order.index(shown):
            levels[dimension] = level
    normalised = query.model_copy(update={"levels": levels})
    cube = choose_cube(normalised)
    for dimension, level in levels.items():
        if dimension not in cube.hierarchies or level not in cube.hierarchies[dimension]:
            raise OlapError(f"{cube.view} has no level '{level}' for {dimension}")
    return normalised


def build_sql(query: OlapQuery) -> tuple[Cube, str, dict]:
    """Translate a query into SQL that reads exactly one cuboid of the cube.

    For each dimension shown at level L: column L is not 'ALL' and the next finer level
    is 'ALL'. For a dimension not shown: its top level is 'ALL'. Column names come only
    from the fixed hierarchies, values are bound parameters.
    """
    query = normalise(query)
    cube = choose_cube(query)
    where, columns = [], []
    for dimension, order in cube.hierarchies.items():
        level = query.levels.get(dimension)
        if level is None:
            where.append(f"{order[0]} = 'ALL'")
            continue
        i = order.index(level)
        columns.extend(order[: i + 1])  # show the parents too (Karnataka -> South)
        where.append(f"{level} <> 'ALL'")
        if i + 1 < len(order):
            where.append(f"{order[i + 1]} = 'ALL'")
    where.append("employer_type = :employer_type")
    params: dict = {"employer_type": "direct" if query.exclude_agencies else "ALL"}
    for n, (level, values) in enumerate(sorted(query.filters.items())):
        where.append(f"{level} = ANY(:f{n})")
        params[f"f{n}"] = list(values)
    sql = (
        f"SELECT {', '.join(columns + cube.measures)} FROM {cube.view} "
        f"WHERE {' AND '.join(where)} ORDER BY postings DESC, {', '.join(columns or ['1'])}"
    )
    return cube, sql, params


def _plain(value):
    """Decimal -> float so results serialise as JSON numbers."""
    return float(value) if isinstance(value, Decimal) else value


def run_query(conn: Connection, query: OlapQuery, operation: str = "query") -> dict:
    """Execute a query and return rows as dicts, plus the normalised query."""
    cube, sql, params = build_sql(query)
    result = conn.execute(text(sql), params)
    rows = [{k: _plain(v) for k, v in row.items()} for row in result.mappings()]
    return {
        "operation": operation,
        "cube": cube.view,
        "query": normalise(query),
        "columns": list(result.keys()),
        "rows": rows,
    }


def roll_up(query: OlapQuery, dimension: Dimension) -> OlapQuery:
    """Climb one level of a dimension's hierarchy; from its top level, roll up to ALL."""
    query = normalise(query)
    level = query.levels.get(dimension)
    if level is None:
        raise OlapError(f"{dimension} is already rolled up to ALL")
    if any(dimension_of(f) == dimension for f in query.filters):
        raise OlapError(f"{dimension} is sliced or diced; remove its filter to roll it up")
    order = HIERARCHIES[dimension]
    levels = dict(query.levels)
    i = order.index(level)
    if i == 0:
        del levels[dimension]
    else:
        levels[dimension] = order[i - 1]
    return query.model_copy(update={"levels": levels})


def drill_down(query: OlapQuery, dimension: Dimension) -> OlapQuery:
    """Descend one level of a dimension's hierarchy; from ALL, go to its top level."""
    query = normalise(query)
    order = choose_cube(query).hierarchies.get(dimension, HIERARCHIES[dimension])
    level = query.levels.get(dimension)
    levels = dict(query.levels)
    if level is None:
        levels[dimension] = order[0]
    elif order.index(level) + 1 >= len(order):
        raise OlapError(f"{dimension} is already at its finest level '{level}'")
    else:
        levels[dimension] = order[order.index(level) + 1]
    return query.model_copy(update={"levels": levels})


def slice_(query: OlapQuery, level: str, value: str) -> OlapQuery:
    """Fix one level to a single value (a slice removes one dimension of variation)."""
    dimension_of(level)
    return query.model_copy(update={"filters": {**query.filters, level: [value]}})


def dice(query: OlapQuery, filters: dict[str, list[str]]) -> OlapQuery:
    """Keep a sub-cube: a set of values on one or more levels."""
    for level in filters:
        dimension_of(level)
    return query.model_copy(update={"filters": {**query.filters, **filters}})


def pivot(conn: Connection, query: OlapQuery, rows: str, columns: str, measure: str) -> dict:
    """Rotate the view: one dimension on rows, one on columns, a measure in the cells.

    Other dimensions must be ALL or sliced to a single value, so every cell is one
    cube cell.
    """
    if rows == columns:
        raise OlapError("rows and columns must be different dimensions")
    query = normalise(query)
    for dimension, level in query.levels.items():
        if dimension not in (rows, columns) and len(query.filters.get(level, [])) != 1:
            raise OlapError(f"{dimension} must be rolled up or sliced to one value to pivot")
    levels = dict(query.levels)
    for dimension in (rows, columns):
        levels.setdefault(dimension, HIERARCHIES[dimension][0])
    query = query.model_copy(update={"levels": levels})
    cube = choose_cube(query)
    if measure not in cube.measures:
        raise OlapError(f"{cube.view} has no measure '{measure}': {cube.measures}")
    result = run_query(conn, query, "pivot")
    row_level, column_level = levels[rows], levels[columns]
    row_headers = sorted({r[row_level] for r in result["rows"]})
    column_headers = sorted({r[column_level] for r in result["rows"]})
    lookup = {(r[row_level], r[column_level]): r[measure] for r in result["rows"]}
    cells = [[lookup.get((rh, ch)) for ch in column_headers] for rh in row_headers]
    return {
        "cube": cube.view,
        "query": result["query"],
        "row_level": row_level,
        "column_level": column_level,
        "measure": measure,
        "row_headers": row_headers,
        "column_headers": column_headers,
        "cells": cells,
    }


CUBE_DESCRIPTIONS = {
    "mv_cube_full": "CUBE(role, state, experience, quarter, employer_type): 2^5 cuboids",
    "mv_cube_iceberg": "same as mv_cube_full, HAVING postings >= 10",
    "mv_cube_skill": "CUBE(skill_category, role, quarter, employer_type): 2^4 cuboids",
    "mv_cube_hier": "ROLLUP(region,state,city) x ROLLUP(year,quarter,month) x "
    "ROLLUP(role_family,role) x CUBE(experience,employer_type): 4*4*3*4 cuboids",
    "mv_cube_hier_skill": "ROLLUP(skill_category,skill) x ROLLUP(year,quarter) x "
    "ROLLUP(role_family,role) x CUBE(employer_type): 3*3*3*2 cuboids",
}


def cube_summary(conn: Connection) -> list[dict]:
    """Number of cuboids and cells per materialized cube (full vs iceberg vs rollup)."""
    out = []
    for name, description in CUBE_DESCRIPTIONS.items():
        cuboids, cells = conn.execute(
            text(f"SELECT COUNT(DISTINCT grouping_id), COUNT(*) FROM warehouse.{name}")
        ).one()
        out.append({"name": name, "description": description, "cuboids": cuboids, "cells": cells})
    return out


ROLE_FAMILIES = ("AI & ML", "Data")

TREND_CAVEAT = (
    "Each quarter comes almost entirely from one source. is_query_biased = most of the "
    "quarter's postings were collected by role-targeted searches (naukri_hf: 'data "
    "scientist'; Adzuna: 6 queries incl. 'generative ai'). Compare shares within a role."
)


def skill_penetration(
    conn: Connection,
    role: str = "ALL",
    skill_category: str | None = None,
    exclude_agencies: bool = False,
) -> list[dict]:
    """Share of a role's postings per quarter that mention each skill category.

    KDD evaluation: the main trend metric. role may be a role, a role family or 'ALL'.
    """
    if role == "ALL":
        role_filter = "role = 'ALL' AND role_family = 'ALL'"
    elif role in ROLE_FAMILIES:
        role_filter = "role = 'ALL' AND role_family = :role"
    else:
        role_filter = "role = :role"
    category_filter = "AND skill_category = :category" if skill_category else ""
    sql = f"""
        SELECT quarter, role_family, role, skill_category, mentioning, postings, share,
               share_excl_genai_query, is_query_biased, dominant_source
        FROM warehouse.v_trend_skill_penetration
        WHERE employer_type = :employer_type AND {role_filter} {category_filter}
        ORDER BY skill_category, quarter
    """
    params = {
        "employer_type": "direct" if exclude_agencies else "ALL",
        "role": role,
        "category": skill_category,
    }
    rows = conn.execute(text(sql), params).mappings()
    return [{k: _plain(v) for k, v in r.items()} for r in rows]


def role_share(conn: Connection, exclude_agencies: bool = False) -> list[dict]:
    """Share of each quarter's postings per role, with the selection-bias flag."""
    rows = conn.execute(
        text("""
            SELECT quarter, role, postings, quarter_postings, share, is_query_biased,
                   dominant_source, search_queries
            FROM warehouse.v_trend_role_share
            WHERE employer_type = :employer_type
            ORDER BY quarter, share DESC
        """),
        {"employer_type": "direct" if exclude_agencies else "ALL"},
    ).mappings()
    return [{k: _plain(v) for k, v in r.items()} for r in rows]
