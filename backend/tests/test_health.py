from fastapi.testclient import TestClient

from app.main import app


def test_liveness_endpoint():
    response = TestClient(app).get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "live"


def test_readiness_endpoint_checks_postgis():
    response = TestClient(app).get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "connected",
        "postgis": "enabled",
    }
