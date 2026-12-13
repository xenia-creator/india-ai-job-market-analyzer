"""KMeans clustering of postings on TF-IDF of title + skills; silhouette for each k.

Syllabus: clustering (partitioning method, k-means), cluster evaluation (silhouette).
Compares the discovered clusters with our rule-based role labels (adjusted Rand index).
"""

import numpy as np
import pandas as pd
from scipy.sparse import spmatrix
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import adjusted_rand_score, silhouette_score

RANDOM_STATE = 42  # silhouette sample (same for every fit)
SEEDS = (42, 43, 44, 45, 46)  # k-means starts compared for every k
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


def select_k(
    matrix: spmatrix, k_values: range, roles: pd.Series, seeds: tuple[int, ...] = SEEDS
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cluster evaluation: for each k, fit k-means once per seed and report the mean and
    standard deviation of silhouette (cosine) and of agreement with role labels (ARI).

    k-means depends on its random start, so one run per k can rank the k values by luck;
    the spread over seeds shows which differences are real. The silhouette sample is the
    same for every fit, so only the k-means start varies.
    Returns (stats per k, one row per k and seed).
    """
    runs = []
    for k in k_values:
        for seed in seeds:
            labels = KMeans(k, n_init=10, random_state=seed).fit_predict(matrix)
            runs.append(
                {
                    "k": k,
                    "seed": seed,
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
    runs = pd.DataFrame(runs)
    stats = runs.groupby("k").agg(
        silhouette=("silhouette", "mean"),
        silhouette_std=("silhouette", "std"),
        ari_vs_role=("ari_vs_role", "mean"),
        ari_std=("ari_vs_role", "std"),
        n_seeds=("seed", "count"),
    )
    return stats.reset_index(), runs


def representative_seed(runs: pd.DataFrame, k: int) -> int:
    """Seed of the run whose ARI is the median for this k (lower one on ties), so the
    final model is a typical run, not a lucky or unlucky start."""
    at_k = runs[runs["k"] == k].sort_values(["ari_vs_role", "seed"]).reset_index(drop=True)
    return int(at_k.loc[(len(at_k) - 1) // 2, "seed"])


def choose_k(scores: pd.DataFrame, preferred: int, tolerance: float) -> int:
    """Keep the preferred (more readable) k while its mean ARI is within `tolerance` of the
    best mean ARI; otherwise take the k with the best mean ARI."""
    best = scores.loc[scores["ari_vs_role"].idxmax()]
    preferred_ari = scores.loc[scores["k"] == preferred, "ari_vs_role"].iloc[0]
    return preferred if preferred_ari >= best["ari_vs_role"] - tolerance else int(best["k"])


def fit_clusters(matrix: spmatrix, k: int, random_state: int = RANDOM_STATE) -> KMeans:
    """Final k-means model for the chosen k."""
    return KMeans(k, n_init=10, random_state=random_state).fit(matrix)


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
