"""Own Apriori: textbook example (Han & Kamber, Table 6.1) and agreement with mlxtend."""

import random

import pytest

from mining.apriori import apriori, association_rules, generate_candidates
from mining.validate import compare_algorithms

# AllElectronics: 9 transactions, min support count 2 (2/9)
HAN_KAMBER = [
    {"I1", "I2", "I5"},
    {"I2", "I4"},
    {"I2", "I3"},
    {"I1", "I2", "I4"},
    {"I1", "I3"},
    {"I2", "I3"},
    {"I1", "I3"},
    {"I1", "I2", "I3", "I5"},
    {"I1", "I2", "I3"},
]


def test_textbook_frequent_itemsets():
    result = apriori(HAN_KAMBER, min_support=2 / 9)
    sizes = [sum(1 for i in result if len(i) == k) for k in (1, 2, 3)]
    assert sizes == [5, 6, 2]
    assert {i for i in result if len(i) == 3} == {("I1", "I2", "I3"), ("I1", "I2", "I5")}
    assert result[("I1", "I2")] == pytest.approx(4 / 9)


def test_join_and_prune():
    l2 = [("I1", "I2"), ("I1", "I3"), ("I1", "I5"), ("I2", "I3"), ("I2", "I4"), ("I2", "I5")]
    # join gives {I1,I2,I3}, {I1,I2,I5}, {I1,I3,I5}, {I2,I3,I4}, {I2,I3,I5}, {I2,I4,I5};
    # prune removes every candidate with an infrequent 2-subset
    assert generate_candidates(l2, 3) == {("I1", "I2", "I3"), ("I1", "I2", "I5")}


def test_rule_confidence_and_lift():
    result = apriori(HAN_KAMBER, min_support=2 / 9)
    rules = association_rules(result, min_confidence=0.0)
    rule = next(r for r in rules if r["antecedent"] == ("I5",) and r["consequent"] == ("I1", "I2"))
    assert rule["confidence"] == pytest.approx(1.0)  # every I5 basket has I1 and I2
    assert rule["lift"] == pytest.approx(1.0 / (4 / 9))
    assert all(r["confidence"] >= 0.7 for r in association_rules(result, min_confidence=0.7))


def test_matches_mlxtend_on_random_baskets():
    rng = random.Random(0)
    items = [f"s{i}" for i in range(15)]
    baskets = [set(rng.sample(items, rng.randint(1, 6))) for _ in range(300)]
    report = compare_algorithms(baskets, min_support=0.05, repeats=1)
    assert all(r["matches_own"] for r in report)
    assert len({r["itemsets"] for r in report}) == 1
