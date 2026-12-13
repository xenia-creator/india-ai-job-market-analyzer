"""Unit tests for OLAP query logic (no database): hierarchies, operations, SQL."""

import pytest

from backend.app.schemas.olap import OlapQuery
from backend.app.services.olap import (
    SKILL_CUBE,
    OlapError,
    build_sql,
    dice,
    drill_down,
    normalise,
    roll_up,
    slice_,
)


def test_roll_up_climbs_location_hierarchy_to_all():
    q = OlapQuery(levels={"location": "city"})
    q = roll_up(q, "location")
    assert q.levels == {"location": "state"}
    q = roll_up(roll_up(q, "location"), "location")
    assert q.levels == {}
    with pytest.raises(OlapError):
        roll_up(q, "location")


def test_drill_down_descends_date_hierarchy():
    q = drill_down(OlapQuery(), "date")
    assert q.levels == {"date": "year"}
    q = drill_down(drill_down(q, "date"), "date")
    assert q.levels == {"date": "month"}
    with pytest.raises(OlapError):
        drill_down(q, "date")


def test_skill_cube_has_no_month_level():
    q = OlapQuery(levels={"skill": "skill_category", "date": "quarter"})
    with pytest.raises(OlapError):
        drill_down(q, "date")


def test_slice_lowers_level_to_the_filtered_level():
    q = normalise(slice_(OlapQuery(levels={"location": "region"}), "state", "Karnataka"))
    assert q.levels["location"] == "state"
    assert q.filters == {"state": ["Karnataka"]}


def test_cannot_roll_up_a_sliced_dimension():
    q = slice_(OlapQuery(), "state", "Karnataka")
    with pytest.raises(OlapError):
        roll_up(q, "location")


def test_dice_merges_filters():
    q = dice(slice_(OlapQuery(), "year", "2026"), {"role_family": ["AI & ML", "Data"]})
    assert q.filters == {"year": ["2026"], "role_family": ["AI & ML", "Data"]}


def test_unknown_level_is_rejected():
    with pytest.raises(OlapError):
        normalise(OlapQuery(levels={"location": "pincode"}))
    with pytest.raises(OlapError):
        slice_(OlapQuery(), "pincode", "560001")


def test_sql_reads_exactly_one_cuboid():
    _, sql, params = build_sql(OlapQuery(levels={"location": "state"}, exclude_agencies=True))
    assert "state <> 'ALL'" in sql and "city = 'ALL'" in sql
    assert "year = 'ALL'" in sql and "role_family = 'ALL'" in sql
    assert "SELECT region, state," in sql  # parents are shown too
    assert params["employer_type"] == "direct"


def test_filter_values_are_bound_parameters():
    _, sql, params = build_sql(slice_(OlapQuery(), "state", "x'; DROP TABLE y; --"))
    assert "DROP" not in sql
    assert params["f0"] == ["x'; DROP TABLE y; --"]


def test_skill_dimension_selects_skill_cube():
    cube, sql, _ = build_sql(OlapQuery(levels={"skill": "skill"}))
    assert cube is SKILL_CUBE
    assert "skill_links" in sql
