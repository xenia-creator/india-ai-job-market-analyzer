"""Our own Apriori and association rules, written to be read.

Syllabus: frequent pattern mining - Apriori, support, confidence, lift.

Apriori property (anti-monotone): every subset of a frequent itemset is frequent.
So frequent k-itemsets are built only from frequent (k-1)-itemsets:
  1. count single items, keep those with support >= min_support   -> L1
  2. join L(k-1) with itself to make candidate k-itemsets           -> Ck
  3. prune candidates that have an infrequent (k-1)-subset
  4. scan the transactions to count each candidate, keep frequent  -> Lk
  5. repeat until no candidate is frequent
"""

from collections import Counter
from itertools import combinations

Itemset = tuple[str, ...]  # items kept sorted so the same set has one spelling


def frequent_single_items(transactions: list[set[str]], min_support: float) -> dict[Itemset, int]:
    """Step 1: L1, the single items with support >= min_support (as counts)."""
    n = len(transactions)
    counts = Counter(item for t in transactions for item in t)
    return {(item,): c for item, c in counts.items() if c / n >= min_support}


def generate_candidates(frequent: list[Itemset], k: int) -> set[Itemset]:
    """Steps 2 and 3: join L(k-1) with itself, then prune by the Apriori property.

    Two sorted (k-1)-itemsets are joined when their first k-2 items are equal,
    e.g. (python, sql) + (python, spark) -> (python, spark, sql).
    """
    previous = set(frequent)
    ordered = sorted(frequent)
    candidates = set()
    for i, a in enumerate(ordered):
        for b in ordered[i + 1 :]:
            if a[: k - 2] != b[: k - 2]:
                break  # sorted order: no later b shares the prefix either
            candidate = tuple(sorted(set(a) | set(b)))
            if all(sub in previous for sub in combinations(candidate, k - 1)):
                candidates.add(candidate)
    return candidates


def count_candidates(transactions: list[set[str]], candidates: set[Itemset], k: int) -> Counter:
    """Step 4: one pass over the data; each transaction adds 1 to the candidates it contains."""
    items_in_candidates = {item for c in candidates for item in c}
    counts: Counter = Counter()
    for t in transactions:
        relevant = sorted(t & items_in_candidates)
        for subset in combinations(relevant, k):
            if subset in candidates:
                counts[subset] += 1
    return counts


def apriori(
    transactions: list[set[str]], min_support: float, max_len: int | None = None
) -> dict[Itemset, float]:
    """All frequent itemsets with their support (fraction of transactions)."""
    n = len(transactions)
    level = frequent_single_items(transactions, min_support)
    result = dict(level)
    k = 2
    while level and (max_len is None or k <= max_len):
        candidates = generate_candidates(list(level), k)
        counts = count_candidates(transactions, candidates, k)
        level = {c: cnt for c, cnt in counts.items() if cnt / n >= min_support}
        result.update(level)
        k += 1
    return {itemset: count / n for itemset, count in result.items()}


def association_rules(
    itemsets: dict[Itemset, float], min_confidence: float, min_lift: float = 0.0
) -> list[dict]:
    """Rules A -> C from every frequent itemset I = A u C (A, C non-empty, disjoint).

    support(A -> C)    = support(I)
    confidence(A -> C) = support(I) / support(A)        P(C | A)
    lift(A -> C)       = confidence / support(C)        > 1: A and C occur together
                                                          more often than by chance
    All subsets of a frequent itemset are frequent, so their supports are known.
    """
    rules = []
    for itemset, support in itemsets.items():
        for size in range(1, len(itemset)):
            for antecedent in combinations(itemset, size):
                consequent = tuple(i for i in itemset if i not in antecedent)
                confidence = support / itemsets[antecedent]
                lift = confidence / itemsets[consequent]
                if confidence >= min_confidence and lift >= min_lift:
                    rules.append(
                        {
                            "antecedent": antecedent,
                            "consequent": consequent,
                            "support": support,
                            "confidence": confidence,
                            "lift": lift,
                        }
                    )
    return sorted(rules, key=lambda r: (-r["lift"], -r["confidence"], r["antecedent"]))
