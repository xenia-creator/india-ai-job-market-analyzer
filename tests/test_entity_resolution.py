import pandas as pd

from etl.entity_resolution import core_name, normalise_company_name, resolve_companies


def test_normalise_strips_legal_suffixes_and_accents():
    assert normalise_company_name("Krazy Mantra HR Pvt. Ltd") == "krazy mantra hr"
    assert normalise_company_name("Mondelēz International") == "mondelez international"
    assert normalise_company_name(None) == "unknown"


def test_core_name_drops_generic_words():
    assert core_name("emids technologies") == "emids"
    assert core_name("cushman and wakefield") == "cushmanwakefield"


def test_resolve_merges_variants_but_not_different_firms():
    names = pd.Series(["Infosys", "Infosys Limited", "INFOSYS LTD", "Emids Technologies",
                       "Geakminds Technologies", "IBM", "ISM"])  # fmt: skip
    resolved = resolve_companies(names).set_index("raw_name")["entity"]
    assert resolved["Infosys Limited"] == resolved["INFOSYS LTD"] == resolved["Infosys"]
    assert resolved["Emids Technologies"] != resolved["Geakminds Technologies"]
    assert resolved["IBM"] != resolved["ISM"]


def test_override_keeps_firms_separate_and_flags_agencies():
    names = pd.Series(["Wissen Technology", "Wissen Technology", "Wissen Infotech", "Uplers"])
    resolved = resolve_companies(
        names, overrides={"wissen infotech": "wissen infotech"}, agencies={"uplers"}
    ).set_index("raw_name")
    assert resolved.loc["Wissen Infotech", "entity"] != resolved.loc["Wissen Technology", "entity"]
    assert resolved.loc["Uplers", "is_staffing_agency"]
    assert not resolved.loc["Wissen Technology", "is_staffing_agency"]
