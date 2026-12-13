"""Mining API tests against stored results (run `python -m mining.run` first)."""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_validation_all_algorithms_match():
    runs = client.get("/mining/validation").json()
    assert {r["algorithm"] for r in runs} == {"own_apriori", "mlxtend_apriori", "mlxtend_fpgrowth"}
    assert all(r["matches_own"] for r in runs)


def test_itemsets_respect_min_support():
    items = client.get("/mining/itemsets", params={"scope": "AI & ML", "min_size": 2}).json()
    assert items and all(i["size"] >= 2 and i["support"] >= 0.02 for i in items)


def test_rules_meet_thresholds_and_filter_by_skill():
    body = client.get("/mining/rules", params={"scope": "ALL", "skill": "deep learning"}).json()
    assert body["min_confidence"] == 0.4
    assert body["rules"]
    for r in body["rules"]:
        assert "deep learning" in r["antecedent"]
        assert r["confidence"] >= 0.4 and r["lift"] >= 1.5


def test_bad_scope_is_rejected():
    assert client.get("/mining/rules", params={"scope": "Marketing"}).status_code == 422


def test_clusters_report_chosen_k():
    body = client.get("/mining/clusters").json()
    assert len(body["clusters"]) == body["k"]
    chosen = [s for s in body["k_selection"] if s["is_chosen"]]
    assert chosen[0]["k"] == body["k"]
    scores = {s["k"]: s["silhouette"] for s in body["k_selection"]}
    k = body["k"]
    assert scores[k] > scores[k - 1] and scores[k] > scores[k + 1]  # a local peak
