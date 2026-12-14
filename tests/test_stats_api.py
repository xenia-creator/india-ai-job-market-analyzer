"""DAV statistics endpoint: serves the saved JSON as-is."""

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services import stats

client = TestClient(app)


def test_stats_served_from_saved_json():
    body = client.get("/stats").json()
    assert body == stats.load_stats()
    assert body["salary_n"] == body["outliers"]["n"]
    assert set(body["tests"]) == {"spearman", "kruskal", "chi_square"}


def test_missing_json_gives_503(monkeypatch, tmp_path):
    monkeypatch.setattr(stats, "STATS_JSON", tmp_path / "none.json")
    response = client.get("/stats")
    assert response.status_code == 503
    assert "dav_analysis" in response.json()["detail"]
