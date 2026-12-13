"""Mining API tests against stored results (run `python -m mining.run` first)."""

import pandas as pd
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.mining import pick_terms
from etl.transform import load_umbrella_skills
from mining.clustering import choose_k, representative_seed

client = TestClient(app)


def test_validation_all_algorithms_match():
    runs = client.get("/mining/validation").json()
    assert {r["algorithm"] for r in runs} == {"own_apriori", "mlxtend_apriori", "mlxtend_fpgrowth"}
    assert all(r["matches_own"] for r in runs)


def test_itemsets_respect_min_support():
    items = client.get("/mining/itemsets", params={"scope": "AI & ML", "min_size": 2}).json()
    assert items and all(i["size"] >= 2 and i["support"] >= 0.02 for i in items)


def test_rules_meet_thresholds_and_filter_by_skill():
    params = {"scope": "ALL", "skill": "deep learning", "hide_umbrella": False}
    body = client.get("/mining/rules", params=params).json()
    assert body["min_confidence"] == 0.4
    assert body["rules"]
    for r in body["rules"]:
        assert "deep learning" in r["antecedent"]
        assert r["confidence"] >= 0.4 and r["lift"] >= 1.5


def test_umbrella_only_rules_are_hidden_by_default():
    shown = client.get("/mining/rules", params={"scope": "ALL", "limit": 500}).json()
    everything = client.get(
        "/mining/rules", params={"scope": "ALL", "limit": 500, "hide_umbrella": False}
    ).json()
    umbrella = load_umbrella_skills()
    assert shown["umbrella_only_rules"] > 0
    assert len(shown["rules"]) == shown["total_rules"] - shown["umbrella_only_rules"]
    assert len(everything["rules"]) == everything["total_rules"]
    for r in shown["rules"]:
        assert not set(r["antecedent"]) | set(r["consequent"]) <= umbrella


def test_bad_scope_is_rejected():
    assert client.get("/mining/rules", params={"scope": "Marketing"}).status_code == 422


def test_clusters_report_chosen_k():
    body = client.get("/mining/clusters").json()
    assert len(body["clusters"]) == body["k"]
    chosen = [s for s in body["k_selection"] if s["is_chosen"]]
    assert chosen[0]["k"] == body["k"]
    assert len(body["k_selection"]) == 9  # k = 4..12 all evaluated
    assert all(s["n_seeds"] == 5 and s["ari_std"] >= 0 for s in body["k_selection"])
    # k rule: preferred k unless its mean ARI is more than the tolerance below the best
    by_k = {s["k"]: s["ari_vs_role"] for s in body["k_selection"]}
    best_k = max(by_k, key=by_k.get)
    preferred, tol = body["preferred_k"], body["ari_tolerance"]
    expected = preferred if by_k[preferred] >= by_k[best_k] - tol else best_k
    assert body["k"] == expected
    assert body["random_state"] in body["seeds"]


def test_cluster_cards_have_names_and_no_fragment_terms():
    for c in client.get("/mining/clusters").json()["clusters"]:
        assert c["name"].startswith(c["dominant_role"])
        terms = [t["skill"] for t in c["distinctive_terms"]]
        assert terms and len(terms) <= 6
        for t in terms:  # no term is a whole-word part of another shown term
            assert not any(t != o and f" {t} " in f" {o} " for o in terms)
        assert all(t["share_in"] > t["share_out"] for t in c["distinctive_terms"])


def test_pick_terms_drops_fragments():
    ranked = ["azure", "azure data factory", "data", "pyspark", "spark"]
    assert pick_terms(ranked, 3) == ["azure data factory", "pyspark", "spark"]


def test_choose_k_rule_and_median_seed():
    scores = pd.DataFrame({"k": [4, 9], "ari_vs_role": [0.40, 0.39]})
    assert choose_k(scores, preferred=9, tolerance=0.02) == 9
    scores = pd.DataFrame({"k": [4, 9], "ari_vs_role": [0.40, 0.30]})
    assert choose_k(scores, preferred=9, tolerance=0.02) == 4
    runs = pd.DataFrame(
        {"k": [4] * 5, "seed": [1, 2, 3, 4, 5], "ari_vs_role": [0.2, 0.4, 0.3, 0.5, 0.1]}
    )
    assert representative_seed(runs, 4) == 3  # ARI 0.3 is the median
