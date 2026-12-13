"""Clustering helpers on a tiny synthetic corpus with two obvious groups."""

import pandas as pd

from mining.clustering import (
    build_documents,
    choose_k,
    describe_clusters,
    fit_clusters,
    select_k,
    silhouette_peaks,
    vectorise,
)


def test_choose_k_takes_the_peak_with_best_ari():
    scores = pd.DataFrame(
        {
            "k": [4, 5, 6, 7, 8, 9],
            "silhouette": [0.05, 0.06, 0.04, 0.07, 0.06, 0.08],
            "ari_vs_role": [0.3, 0.2, 0.3, 0.4, 0.3, 0.5],
        }
    )
    assert silhouette_peaks(scores) == [5, 7]
    assert choose_k(scores) == 7


def test_choose_k_falls_back_to_best_silhouette():
    scores = pd.DataFrame({"k": [2, 3, 4], "silhouette": [0.1, 0.2, 0.3], "ari_vs_role": [0] * 3})
    assert choose_k(scores) == 4


def test_two_clear_groups_are_found():
    rows = [{"title": "Data Engineer", "skills": {"spark", "airflow", "sql"}, "role": "de"}] * 15
    rows += [{"title": "NLP Scientist", "skills": {"pytorch", "transformers"}, "role": "nlp"}] * 15
    postings = pd.DataFrame(rows)
    matrix, vectoriser = vectorise(build_documents(postings))
    scores = select_k(matrix, range(2, 4), postings["role"])
    assert scores.loc[scores["silhouette"].idxmax(), "k"] == 2
    clusters = describe_clusters(fit_clusters(matrix, 2), vectoriser, postings)
    assert sorted(clusters["size"]) == [15, 15]
    assert set(clusters["role_purity"]) == {1.0}
