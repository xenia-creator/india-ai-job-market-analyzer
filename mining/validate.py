"""Validate our Apriori against mlxtend apriori and fpgrowth (same itemsets, same support).

Syllabus: Apriori vs FP-growth. FP-growth compresses the transactions into an FP-tree
and mines it without candidate generation, so it should be faster on the same data.
"""

import time

from mlxtend.frequent_patterns import apriori as mlx_apriori
from mlxtend.frequent_patterns import fpgrowth as mlx_fpgrowth

from mining.apriori import Itemset, apriori
from mining.transactions import one_hot


def _as_dict(frame) -> dict[Itemset, float]:
    return {
        tuple(sorted(s)): float(v) for s, v in zip(frame["itemsets"], frame["support"], strict=True)
    }


def same_itemsets(a: dict[Itemset, float], b: dict[Itemset, float], tol: float = 1e-9) -> bool:
    """True when both results hold the same itemsets with equal support."""
    return a.keys() == b.keys() and all(abs(a[k] - b[k]) <= tol for k in a)


def _timed(func, repeats: int):
    """Run func `repeats` times, return (result, best runtime in ms)."""
    best, result = float("inf"), None
    for _ in range(repeats):
        start = time.perf_counter()
        result = func()
        best = min(best, (time.perf_counter() - start) * 1000)
    return result, best


def compare_algorithms(
    transactions: list[set[str]], min_support: float, repeats: int = 3
) -> list[dict]:
    """Run the three algorithms; report runtime, itemset count and match with ours."""
    encoded = one_hot(transactions)
    ours, ours_ms = _timed(lambda: apriori(transactions, min_support), repeats)
    report = [
        {
            "algorithm": "own_apriori",
            "runtime_ms": ours_ms,
            "itemsets": len(ours),
            "matches_own": True,
        }
    ]
    for name, func in (("mlxtend_apriori", mlx_apriori), ("mlxtend_fpgrowth", mlx_fpgrowth)):
        frame, ms = _timed(
            lambda f=func: f(encoded, min_support=min_support, use_colnames=True), repeats
        )
        theirs = _as_dict(frame)
        report.append(
            {
                "algorithm": name,
                "runtime_ms": ms,
                "itemsets": len(theirs),
                "matches_own": same_itemsets(ours, theirs),
            }
        )
    return report
