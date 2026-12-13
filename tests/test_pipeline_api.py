"""KDD pipeline endpoint (needs a completed `python -m etl.load`)."""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_steps_chain_and_end_at_fact_counts():
    body = client.get("/pipeline").json()
    by_source: dict[str, list[dict]] = {}
    for step in body["steps"]:
        by_source.setdefault(step["source"], []).append(step)
    facts = {s["source"]: s["postings"] for s in body["sources"]}
    for source, steps in by_source.items():
        for before, after in zip(steps, steps[1:], strict=False):
            assert after["rows_in"] == before["rows_out"]
        assert steps[-1]["rows_out"] == facts[source]
    assert body["warehouse"]["fact_job_posting"] == sum(facts.values())
    assert {s["stage"] for s in body["steps"]} == {"selection", "cleaning", "transformation"}
