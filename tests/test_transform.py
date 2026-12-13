"""One test per KDD preprocessing step, on tiny hand-made frames and the real maps."""

from datetime import date

import pandas as pd

from etl.transform import (
    clean_locations,
    extract_experience_from_text,
    extract_skills_from_text,
    filter_recent_postings,
    normalise_skills,
    parse_experience,
    reclassify_roles,
    remove_duplicates,
    select_posting_window,
    skills_from_tags,
)


def test_parse_experience_recovers_years_and_rebuilds_bucket():
    df = pd.DataFrame(
        {
            "experience": ["3-7 Yrs", "5 Yrs", "0-1 Yrs", "8-13 Yrs", None],
            "minimum_experience": [None, None, "0.0", None, None],
            "maximum_experience": [None, None, "1.0", None, None],
            "exp_bucket": ["senior", "mid", "fresher", "senior", "senior"],
        }
    )
    out = parse_experience(df)
    assert out["min_experience"].tolist()[:4] == [3, 5, 0, 8]
    assert out["max_experience"].tolist()[:4] == [7, 5, 1, 13]
    assert pd.isna(out["min_experience"].iloc[4])
    assert out["experience_bucket"].tolist()[:4] == ["mid", "mid", "fresher", "senior"]
    assert out["experience_bucket"].iloc[4] == "unknown"


def test_clean_locations_resolves_aliases_and_work_mode():
    df = pd.DataFrame(
        {
            "location": [
                "hybrid - pune(kharadi), bangalore",
                "gurgaon/gurugram, gurugram, delhi / ncr",
                "remote",
                "hybrid - chennai(sidco industrial estate, guindy)",
                None,
            ]
        }
    )
    out = clean_locations(df)
    assert out["locations"].tolist() == [
        [("Pune", "Maharashtra"), ("Bengaluru", "Karnataka")],
        [("Gurugram", "Haryana"), ("Delhi", "Delhi")],
        [],
        [("Chennai", "Tamil Nadu")],
        [],
    ]
    assert out["work_mode"].tolist() == [
        "hybrid",
        "unspecified",
        "remote",
        "hybrid",
        "unspecified",
    ]


def test_normalise_skills_drops_noise_and_maps_aliases():
    df = pd.DataFrame({"skills_list": ["['ml', 'data', 'Python', 'machine', 'lang chain']"]})
    out = normalise_skills(df)
    assert out["skills"].iloc[0] == ["machine learning", "python", "langchain"]


def test_reclassify_roles_uses_word_boundaries_and_falls_back():
    df = pd.DataFrame(
        {
            "title": [
                "senior data analyst",
                "computer vision ml engineer",
                "sass engineer",  # 'sas' must not match inside 'sass'
                "supervision lead",  # 'vision' must not match inside 'supervision'
                "data scientist",
            ],
            "role_category": ["other", "ml", "data engineering", "other", "other"],
        }
    )
    out = reclassify_roles(df)
    assert out["role"].tolist() == [
        "data analytics",
        "computer vision",
        "data engineering",
        "other",
        "data science",
    ]


def test_remove_duplicates_merges_same_job_across_cities():
    base = {"title": "Azure Data Engineer", "company_name": "Acme", "job_description": "jd"}
    df = pd.DataFrame(
        [
            {**base, "locations": [("Pune", "Maharashtra")], "skills": ["azure"],
             "work_mode": "unspecified"},
            {**base, "title": " azure data engineer ", "locations": [("Chennai", "Tamil Nadu")],
             "skills": ["azure", "sql"], "work_mode": "hybrid"},
            {**base, "company_name": "Other Co", "locations": [], "skills": [],
             "work_mode": "remote"},
        ]
    )  # fmt: skip
    out = remove_duplicates(df)
    assert len(out) == 2
    merged = out.iloc[0]
    assert merged["locations"] == [("Pune", "Maharashtra"), ("Chennai", "Tamil Nadu")]
    assert merged["skills"] == ["azure", "sql"]
    assert merged["work_mode"] == "hybrid"


def test_extract_skills_from_text_matches_whole_words_only():
    df = pd.DataFrame(
        {
            "title": ["ML Engineer", "Data Analyst", "Seed job"],
            "job_description": ["Python, PyTorch and C++; html is not ml.", "SQL only", None],
            "skills_list": [None, None, "['tableau']"],
        }
    )
    skill_map = {
        "ml": "machine learning",
        "python": "python",
        "c++": "c++",
        "pytorch": "pytorch",
        "sql": "sql",
        "c": "c",
        "data": "data",
    }
    out = extract_skills_from_text(df, skill_map=skill_map, noise={"data"})
    first = eval(out["skills_list"].iloc[0])
    assert set(first) == {"ml", "python", "pytorch", "c++"}  # "html" does not yield "ml"
    assert eval(out["skills_list"].iloc[1]) == ["sql"]  # noise word "data" skipped
    assert out["skills_list"].iloc[2] == "['tableau']"  # rows with skills untouched


def test_filter_recent_postings_drops_old_keeps_undated():
    df = pd.DataFrame(
        {
            "posted_date": ["2026-12-01", "2025-01-01", None],
            "scrape_date": ["2026-12-13", "2026-12-13", "2026-12-13"],
        }
    )
    out = filter_recent_postings(df, max_days=365)
    assert len(out) == 2
    assert out["posted_date"].iloc[0] == "2026-12-01"
    assert pd.isna(out["posted_date"].iloc[1])


def test_clean_locations_adzuna_state_tokens_and_single_place():
    location_map = {
        "bangalore": ("Bengaluru", "Karnataka", "unspecified"),
        "delhi": ("Delhi", "Delhi", "unspecified"),
        "noida": ("Noida", "Uttar Pradesh", "unspecified"),
        "ghaziabad": ("Ghaziabad", "Uttar Pradesh", "unspecified"),
    }
    df = pd.DataFrame(
        {
            "location": ["Bangalore, Karnataka", "India", "Noida, Ghaziabad", "Delhi"],
            "source": ["adzuna"] * 4,
        }
    )
    out = clean_locations(df, location_map=location_map)
    assert out["locations"].tolist() == [
        [("Bengaluru", "Karnataka")],
        [],
        [("Noida", "Uttar Pradesh")],
        [("Delhi", "Delhi")],
    ]


def test_extract_experience_from_text_needs_experience_context():
    df = pd.DataFrame(
        {
            "experience": [None, None, None, "2-4 Yrs", None],
            "minimum_experience": [None] * 5,
            "maximum_experience": [None] * 5,
            "job_description": [
                "Need 3 to 5 years of experience in Python.",
                "Experience: 7+ yrs building ML systems.",
                "A company with 50 years of history. Hiring now.",
                "Seed row, 9 years experience in text.",
                "Freshers welcome.",
            ],
        }
    )
    out = parse_experience(extract_experience_from_text(df))
    assert out["experience"].tolist()[:2] == ["3-5 Yrs", "7+ Yrs"]
    assert pd.isna(out["experience"].iloc[2])
    assert out["experience"].iloc[3] == "2-4 Yrs"
    assert out["experience_bucket"].tolist() == ["mid", "senior", "unknown", "mid", "unknown"]
    assert pd.isna(out["max_experience"].iloc[1])  # "7+" has no upper bound


def test_clean_salary_nulls_implausible_and_predicted():
    import pandas as pd

    from etl.transform import clean_salary

    df = pd.DataFrame(
        {
            "salary_min": [0.0, 600000.0, 3000.0],
            "salary_max": [1200000.0, 900000.0, 4000.0],
            "salary_is_predicted": [False, True, False],
        }
    )
    out = clean_salary(df)
    assert out["salary_min"].isna().tolist() == [True, True, True]
    assert out["salary_max"].tolist()[0] == 1200000.0
    assert out["salary_max"].isna().tolist() == [False, True, True]


def test_noise_is_checked_after_alias_mapping():
    import pandas as pd

    from etl.transform import normalise_skills

    df = pd.DataFrame({"skills_list": ["['ML', 'Senior Tag']"]})
    out = normalise_skills(df, skill_map={"senior tag": "senior"}, noise={"senior"})
    assert out["skills"].iloc[0] == ["ml"]


def test_filter_recent_postings_only_applies_to_listed_sources():
    df = pd.DataFrame(
        {
            "source": ["adzuna", "naukri_hf"],
            "posted_date": ["2024-01-01", "2024-01-01"],
            "scrape_date": ["2026-12-13", "2026-12-13"],
        }
    )
    out = filter_recent_postings(df, max_days=365, sources={"adzuna"})
    assert out["source"].tolist() == ["naukri_hf"]


def test_select_posting_window_drops_old_and_placeholder_dates():
    df = pd.DataFrame(
        {
            "source": ["naukri_hf", "naukri_hf", "naukri_hf", "naukri_hf", "adzuna"],
            "posted_date": ["2024-07-01", "2024-06-30", "1970-01-01", None, "2020-01-01"],
        }
    )
    out = select_posting_window(df, window_start={"naukri_hf": date(2024, 7, 1)})
    assert out["posted_date"].tolist() == ["2024-07-01", "2020-01-01"]


def test_skills_from_tags_fills_only_empty_skill_lists():
    df = pd.DataFrame(
        {
            "skills_list": [None, "['sql']", None],
            "tags_and_skills": ["Deep Learning, Python ,", "Excel", None],
        }
    )
    out = skills_from_tags(df)
    assert out["skills_list"].tolist()[:2] == ["['Deep Learning', 'Python']", "['sql']"]
    assert pd.isna(out["skills_list"].iloc[2])
