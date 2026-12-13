import pandas as pd

from etl.load import (
    company_ratings,
    consultant_entities,
    load_role_families,
    load_skill_category_rules,
    posting_hash,
    skill_category,
)


def test_posting_hash_is_stable_and_source_specific():
    a = posting_hash("adzuna", "Data Scientist", "Acme", "desc")
    assert a == posting_hash("adzuna", "Data Scientist", "Acme", "desc")
    assert a != posting_hash("naukri_seed", "Data Scientist", "Acme", "desc")
    assert posting_hash("adzuna", "T", None, "d") == posting_hash("adzuna", "T", float("nan"), "d")


def test_skill_category_rules():
    rules = load_skill_category_rules()
    assert skill_category("large language models", rules) == "generative ai"
    assert skill_category("python", rules) == "programming language"
    assert skill_category("pyspark", rules) == "data engineering"
    assert skill_category("healthcare", rules) == "business and domain"
    assert skill_category("veeva", rules) == "other"


def test_every_role_has_a_family():
    families = load_role_families()
    assert families["generative ai"] == "AI & ML"
    assert families["data engineering"] == "Data"


def test_company_ratings_prefers_rating_with_most_reviews():
    postings = pd.DataFrame(
        {
            "company_entity": ["acme", "acme", "beta", "gamma"],
            "ambitionbox_rating": [3.1, 4.2, None, 3.9],
            "ambitionbox_reviews": [10, 500, None, 7],
        }
    )
    ratings = company_ratings(postings).set_index("entity")
    assert ratings.loc["acme", "rating"] == 4.2
    assert ratings.loc["acme", "review_count"] == 500
    assert "beta" not in ratings.index


def test_consultant_entities_from_flag():
    postings = pd.DataFrame(
        {"company_entity": ["careernet", "acme", "acme"], "is_consultant": [True, False, None]}
    )
    assert consultant_entities(postings) == {"careernet"}
    assert consultant_entities(postings.drop(columns="is_consultant")) == set()


def test_search_query_of_keeps_adzuna_query_and_fills_source_query():
    from etl.load import search_query_of

    assert search_query_of("adzuna", " generative ai ") == "generative ai"
    assert search_query_of("naukri_hf", None) == "data scientist"
    assert search_query_of("naukri_seed", float("nan")) is None
