"""Clustering helpers on a tiny synthetic corpus with two obvious groups."""

import pandas as pd

from mining.clustering import (
    build_documents,
    describe_clusters,
    fit_clusters,
    select_k,
    vectorise,
)


def test_two_clear_groups_are_found():
    rows = [{"title": "Data Engineer", "skills": {"spark", "airflow", "sql"}, "role": "de"}] * 15
    rows += [{"title": "NLP Scientist", "skills": {"pytorch", "transformers"}, "role": "nlp"}] * 15
    postings = pd.DataFrame(rows)
    matrix, vectoriser = vectorise(build_documents(postings))
    scores, _ = select_k(matrix, range(2, 4), postings["role"])
    assert scores.loc[scores["silhouette"].idxmax(), "k"] == 2
    clusters = describe_clusters(fit_clusters(matrix, 2), vectoriser, postings)
    assert sorted(clusters["size"]) == [15, 15]
    assert set(clusters["role_purity"]) == {1.0}
