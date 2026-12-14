"""Unit tests for the DAV statistics helpers (no database needed)."""

import pandas as pd

from analysis import dav_stats as ds


def test_experience_band_edges():
    assert [ds.experience_band(x) for x in [0, 1.5, 2, 4, 5, 7, 8, 20]] == [
        "0-1",
        "0-1",
        "2-4",
        "2-4",
        "5-7",
        "5-7",
        "8+",
        "8+",
    ]
    assert ds.experience_band(float("nan")) is None


def test_parse_step_details_keeps_dicts_whole():
    parsed = ds.parse_step_details("parsed=967, nulled={'salary_min': 1, 'salary_max': 0}, x=ab")
    assert parsed == {"parsed": 967, "nulled": {"salary_min": 1, "salary_max": 0}, "x": "ab"}
    assert ds.parse_step_details(None) == {}


def test_histogram_last_bin_collects_overflow():
    bins = ds.histogram(pd.Series([0.5, 3, 61, 200]), width=2.5, top=60)
    assert bins[0]["count"] == 1 and bins[1]["count"] == 1
    assert bins[-1]["label"] == "60+" and bins[-1]["count"] == 2
    assert sum(b["count"] for b in bins) == 4


def test_iqr_outliers_flags_values_beyond_fences():
    df = pd.DataFrame(
        {"salary_lpa": [10, 11, 12, 13, 14, 100], "role": ["ml"] * 6, "source": ["x"] * 6}
    )
    out = ds.iqr_outliers(df)
    assert out["n_high"] == 1 and out["n_low"] == 0
    assert out["outliers"][0]["salary_lpa"] == 100
    assert out["whisker_high"] == 14


def test_spearman_detects_monotonic_relationship():
    df = pd.DataFrame({"min_exp_years": range(20), "salary_lpa": [x**2 for x in range(20)]})
    result = ds.spearman_salary_experience(df)
    assert result["statistic"] == 1.0 and result["reject_h0"]


def test_trend_lines_per_role_flag_small_roles():
    df = pd.DataFrame(
        {
            "min_exp_years": list(range(40)) + [1, 2],
            "salary_lpa": [5 + 2 * x for x in range(40)] + [10, 12],
            "role": ["data science"] * 40 + ["nlp"] * 2,
        }
    )
    lines = ds.trend_lines(df)
    assert lines["data science"] == {"n": 40, "slope": 2.0, "intercept": 5.0, "too_few": False}
    assert lines["nlp"]["too_few"] and lines["ALL"]["n"] == 42
    assert lines["ml"]["slope"] is None
