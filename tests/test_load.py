from etl.load import load_role_families, load_skill_category_rules, posting_hash, skill_category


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
