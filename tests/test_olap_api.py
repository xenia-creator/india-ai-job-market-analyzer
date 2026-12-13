"""OLAP API tests against the local warehouse (needs the jobmarket database and cubes)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.app.db.engine import get_engine
from backend.app.main import app

client = TestClient(app)


def scalar(sql: str):
    with get_engine().connect() as conn:
        return conn.execute(text(sql)).scalar()


@pytest.fixture(scope="module")
def fact_count() -> int:
    return scalar("SELECT COUNT(*) FROM warehouse.fact_job_posting")


def test_apex_cell_counts_every_posting_once(fact_count):
    body = client.post("/olap/query", json={}).json()
    assert body["rows"][0]["postings"] == fact_count


def test_exclude_agencies_is_a_slice_on_employer_type():
    direct = scalar("""SELECT COUNT(*) FROM warehouse.fact_job_posting
                       JOIN warehouse.dim_company USING (company_key)
                       WHERE NOT is_staffing_agency""")
    body = client.post("/olap/query", json={"exclude_agencies": True}).json()
    assert body["rows"][0]["postings"] == direct


def test_drill_down_region_to_states_of_south():
    region = client.post(
        "/olap/slice", json={"query": {}, "level": "region", "value": "South"}
    ).json()
    south = region["rows"][0]["postings"]
    states = client.post(
        "/olap/drill-down", json={"query": region["query"], "dimension": "location"}
    ).json()
    assert states["query"]["levels"]["location"] == "state"
    counts = [r["postings"] for r in states["rows"]]
    assert all(r["region"] == "South" for r in states["rows"])
    # COUNT DISTINCT is not additive: multi-state jobs make the sum >= the region total
    assert max(counts) <= south <= sum(counts)


def test_roll_up_month_to_quarter_matches_quarter_query():
    by_month = {"levels": {"date": "month"}}
    rolled = client.post("/olap/roll-up", json={"query": by_month, "dimension": "date"}).json()
    direct = client.post("/olap/query", json={"levels": {"date": "quarter"}}).json()
    assert rolled["rows"] == direct["rows"]


def test_dice_keeps_only_requested_values():
    body = client.post(
        "/olap/dice",
        json={"filters": {"state": ["Karnataka", "Maharashtra"], "role_family": ["AI & ML"]}},
    ).json()
    assert {r["state"] for r in body["rows"]} <= {"Karnataka", "Maharashtra"}
    assert {r["role_family"] for r in body["rows"]} == {"AI & ML"}


def test_pivot_role_family_by_year(fact_count):
    body = client.post(
        "/olap/pivot", json={"rows": "role", "columns": "date", "measure": "postings"}
    ).json()
    assert body["row_headers"] == ["AI & ML", "Data"]
    assert body["column_headers"] == ["2024", "2025", "2026"]
    assert sum(c or 0 for row in body["cells"] for c in row) == fact_count


def test_pivot_rejects_unsliced_third_dimension():
    response = client.post(
        "/olap/pivot",
        json={"query": {"levels": {"experience": "experience"}}, "rows": "role", "columns": "date"},
    )
    assert response.status_code == 422


def test_skill_drill_down_category_to_skills():
    body = client.post(
        "/olap/slice",
        json={
            "query": {"levels": {"skill": "skill"}},
            "level": "skill_category",
            "value": "generative ai",
        },
    ).json()
    assert body["cube"] == "warehouse.mv_cube_hier_skill"
    assert body["rows"] and all(r["skill_category"] == "generative ai" for r in body["rows"])


def test_invalid_operation_returns_422():
    response = client.post("/olap/roll-up", json={"query": {}, "dimension": "location"})
    assert response.status_code == 422


def test_cube_summary_reports_cuboid_counts():
    cubes = {c["name"]: c for c in client.get("/olap/cubes").json()}
    assert cubes["mv_cube_full"]["cuboids"] == 32
    assert cubes["mv_cube_hier"]["cuboids"] == 192
    assert cubes["mv_cube_hier_skill"]["cuboids"] == 54
    assert cubes["mv_cube_iceberg"]["cells"] < cubes["mv_cube_full"]["cells"]


def test_skill_penetration_carries_bias_flag():
    body = client.get(
        "/olap/trends/skill-penetration",
        params={"role": "data science", "skill_category": "generative ai"},
    ).json()
    assert body["caveat"]
    assert body["rows"] and all(0 <= r["share"] <= 1 for r in body["rows"])
    assert {"is_query_biased", "share_excl_genai_query"} <= set(body["rows"][0])


def test_role_share_sums_to_one_per_quarter():
    rows = client.get("/olap/trends/role-share").json()["rows"]
    totals = {}
    for r in rows:
        totals[r["quarter"]] = totals.get(r["quarter"], 0) + r["share"]
    assert all(abs(t - 1) < 0.01 for t in totals.values())
