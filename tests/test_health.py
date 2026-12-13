from fastapi.testclient import TestClient

from backend.app.main import app


def test_health_reports_database_ok():
    """Needs the local jobmarket database from .env to be running."""
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}
