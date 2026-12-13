"""KMeans clustering of postings on TF-IDF of title + skills; k chosen by silhouette.

Syllabus: clustering (partitioning method, k-means), cluster evaluation (silhouette).
Compares the discovered clusters with our rule-based role labels (adjusted Rand index).
"""

import numpy as np
import pandas as pd
from scipy.sparse import spmatrix
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import adjusted_rand_score, silhouette_score

RANDOM_STATE = 42
SILHOUETTE_SAMPLE = 4000  # silhouette is O(n^2); a fixed random sample keeps it fast


def build_documents(postings: pd.DataFrame) -> pd.Series:
    """KDD transformation: one text per posting, 'title | skill | skill ...'."""
    skills = postings["skills"].map(lambda s: " | ".join(sorted(s)))
    return postings["title"].str.lower() + " | " + skills


def vectorise(documents: pd.Series) -> tuple[spmatrix, TfidfVectorizer]:
    """TF-IDF on words and word pairs (so 'machine learning' is one feature).

    min_df = 10 drops terms in fewer than 10 postings; sublinear tf damps repeats.
    Rows are L2-normalised, so Euclidean k-means groups by cosine similarity.
    """
    vectoriser = TfidfVectorizer(
        token_pattern=r"[a-z][a-z0-9+#.]*",
        ngram_range=(1, 2),
        min_df=10,
        stop_words="english",
        sublinear_tf=True,
    )
    return vectoriser.fit_transform(documents), vectoriser


def select_k(matrix: spmatrix, k_values: range, roles: pd.Series) -> pd.DataFrame:
    """Fit k-means for each k; report silhouette (cosine) and agreement with role labels."""
    scores = []
    for k in k_values:
        labels = KMeans(k, n_init=10, random_state=RANDOM_STATE).fit_predict(matrix)
        scores.append(
            {
                "k": k,
                "silhouette": silhouette_score(
                    matrix,
                    labels,
                    metric="cosine",
                    sample_size=min(SILHOUETTE_SAMPLE, matrix.shape[0]),
                    random_state=RANDOM_STATE,
                ),
                "ari_vs_role": adjusted_rand_score(roles, labels),
            }
        )
    return pd.DataFrame(scores)


def silhouette_peaks(scores: pd.DataFrame) -> list[int]:
    """Values of k whose silhouette is higher than at both neighbouring k (local maxima)."""
    s = scores.sort_values("k").reset_index(drop=True)
    return [
        int(s.k[i])
        for i in range(1, len(s) - 1)
        if s.silhouette[i] > s.silhouette[i - 1] and s.silhouette[i] > s.silhouette[i + 1]
    ]


def choose_k(scores: pd.DataFrame) -> int:
    """Among the local silhouette peaks, the k that agrees best with our role labels (ARI).

    On text data silhouette keeps creeping up with k, so its global maximum is just the end
    of the searched range. A local peak is a k that separates better than its neighbours;
    among those, external validation (ARI against the rule-based roles) breaks the tie.
    Falls back to the best silhouette if there is no peak.
    """
    peaks = silhouette_peaks(scores)
    if not peaks:
        return int(scores.loc[scores["silhouette"].idxmax(), "k"])
    candidates = scores[scores["k"].isin(peaks)]
    return int(candidates.loc[candidates["ari_vs_role"].idxmax(), "k"])


def fit_clusters(matrix: spmatrix, k: int) -> KMeans:
    """Final k-means model for the chosen k."""
    return KMeans(k, n_init=10, random_state=RANDOM_STATE).fit(matrix)


def describe_clusters(
    model: KMeans, vectoriser: TfidfVectorizer, postings: pd.DataFrame, top_n: int = 8
) -> pd.DataFrame:
    """Per cluster: size, top centroid terms, dominant role and its share (purity)."""
    terms = np.array(vectoriser.get_feature_names_out())
    frame = postings.assign(cluster=model.labels_)
    rows = []
    for cluster_id, centroid in enumerate(model.cluster_centers_):
        top_terms = list(terms[np.argsort(centroid)[::-1][:top_n]])
        roles = frame.loc[frame["cluster"] == cluster_id, "role"].value_counts()
        rows.append(
            {
                "cluster_id": cluster_id,
                "label": " / ".join(top_terms[:3]),
                "size": int(roles.sum()),
                "top_terms": top_terms,
                "dominant_role": roles.index[0],
                "role_purity": float(roles.iloc[0] / roles.sum()),
            }
        )
    return pd.DataFrame(rows)
