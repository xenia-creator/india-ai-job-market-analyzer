"""Resume check: unit tests for matching, API tests with two fictional sample resumes."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.app.db.engine import get_engine
from backend.app.main import app
from backend.app.services.resume import (
    ResumeError,
    build_vocabulary,
    coverage,
    extract_pdf_text,
    extract_skills,
    vocabulary,
    weighted_jaccard,
)
from etl.transform import load_recommend_exclude, load_umbrella_skills
from tests.sample_resumes import DATA_ANALYST, ML_ENGINEER, make_pdf

client = TestClient(app)
UMBRELLA = load_umbrella_skills()


def upload(pdf: bytes, name: str = "resume.pdf"):
    return client.post("/resume/analyze", files={"file": (name, pdf, "application/pdf")})


# --------------------------------------------------------------------------- unit


def test_weighted_jaccard_by_hand():
    profile = {"python": 0.5, "sql": 0.3, "spark": 0.2}
    # min: python 0.5 + sql 0.3 = 0.8; max: python 1 + sql 1 + excel 1 + spark 0.2 = 3.2
    assert weighted_jaccard({"python", "sql", "excel"}, profile) == pytest.approx(0.8 / 3.2)
    assert coverage({"python", "sql", "excel"}, profile) == pytest.approx(0.8)
    assert weighted_jaccard(set(), {}) == 0.0


def test_extract_skills_resolves_aliases_and_skips_noise():
    vocab = build_vocabulary({"machine learning", "python", "sql"}, {"python", "sql"})
    found = extract_skills("Worked on ML with Python and SQL; strong analytical skills", vocab)
    assert found == {"machine learning", "python", "sql"}


def test_pdf_text_is_read_in_memory():
    assert "PyTorch" in extract_pdf_text(make_pdf(ML_ENGINEER))
    with pytest.raises(ResumeError):
        extract_pdf_text(b"hello, not a pdf")
    with pytest.raises(ResumeError):
        extract_pdf_text(make_pdf([]))  # no text layer


# --------------------------------------------------------------------------- API


def test_ml_resume_matches_ai_roles():
    body = upload(make_pdf(ML_ENGINEER)).json()
    assert {"python", "pytorch", "deep learning", "natural language processing"} <= set(
        body["skills"]
    )
    assert len(body["matches"]) == 3
    assert body["matches"][0]["role"] == "ml"
    assert {"role": "nlp", "postings": 80} in body["excluded_roles"]
    scores = [m["score"] for m in body["matches"]]
    assert scores == sorted(scores, reverse=True)


def test_analyst_resume_matches_data_analytics_first():
    body = upload(make_pdf(DATA_ANALYST)).json()
    top = body["matches"][0]
    assert top["role"] == "data analytics"
    assert {"power bi", "tableau", "sql"} <= {s["skill"] for s in top["matched_skills"]}


def test_missing_skills_ranked_and_rules_explain_them():
    body = upload(make_pdf(ML_ENGINEER)).json()
    have = set(body["skills"])
    for match in body["matches"]:
        shares = [s["share"] for s in match["missing_skills"]]
        assert shares == sorted(shares, reverse=True)
        missing = {s["skill"] for s in match["missing_skills"]}
        assert not missing & have
        confidences = [r["confidence"] for r in match["rules"]]
        assert confidences == sorted(confidences, reverse=True)
        antecedents = [tuple(r["antecedent"]) for r in match["rules"]]
        assert len(antecedents) == len(set(antecedents))
        for rule in match["rules"]:
            assert set(rule["antecedent"]) <= have
            assert set(rule["consequent"]) <= missing  # every rule explains a "to add" skill
            assert not (set(rule["antecedent"]) | set(rule["consequent"])) <= UMBRELLA
    assert any(m["rules"] for m in body["matches"])


def test_to_add_skips_generic_and_soft_skills():
    body = upload(make_pdf(DATA_ANALYST)).json()
    generic = load_recommend_exclude()
    for match in body["matches"]:
        assert not {s["skill"] for s in match["missing_skills"]} & generic


def test_new_vocabulary_terms_are_detected():
    with get_engine().connect() as conn:
        vocab = vocabulary(conn)
    text_ = "REST APIs in FastAPI and Flask, OpenCV, fine-tuning large language models"
    found = extract_skills(text_, vocab)
    assert {"api", "fastapi", "flask", "opencv", "fine tuning", "large language models"} <= found
    assert "apis" not in found  # plural merged into "api" by the alias map


def test_bad_uploads_are_rejected():
    assert upload(b"plain text", "notes.txt").status_code == 422
    assert upload(make_pdf(["Hobbies: chess, hiking"])).status_code == 422  # no skills


def test_nothing_is_stored():
    """No table in the app schema changes when a resume is analysed."""
    sql = text("""SELECT COALESCE(SUM(n_tup_ins + n_tup_upd), 0) FROM pg_stat_user_tables
                  WHERE schemaname = 'app'""")
    with get_engine().connect() as conn:
        before = conn.execute(sql).scalar()
    upload(make_pdf(DATA_ANALYST))
    with get_engine().connect() as conn:
        assert conn.execute(sql).scalar() == before
