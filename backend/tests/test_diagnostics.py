import json

from fastapi.testclient import TestClient

from app.api.v1 import diagnostics
from app.main import app


def test_coverage_endpoint_returns_saved_summary(tmp_path, monkeypatch):
    report_path = tmp_path / "coverage_summary.json"
    report_path.write_text(json.dumps({"coverage_scope": "screening only"}))
    monkeypatch.setattr(diagnostics, "REPORT_PATH", report_path)

    response = TestClient(app).get("/api/v1/diagnostics/coverage")
    assert response.status_code == 200
    assert response.json() == {"coverage_scope": "screening only"}


def test_coverage_endpoint_reports_missing_file_explicitly(tmp_path, monkeypatch):
    monkeypatch.setattr(
        diagnostics, "REPORT_PATH", tmp_path / "missing-coverage-summary.json"
    )

    response = TestClient(app).get("/api/v1/diagnostics/coverage")
    assert response.status_code == 404
    assert "run scripts/verify_stac_coverage.py" in response.json()["detail"]


def test_model_diagnostics_are_honest_without_reference_data(tmp_path, monkeypatch):
    monkeypatch.setattr(
        diagnostics,
        "REFERENCE_PATH",
        tmp_path / "validation",
    )
    response = TestClient(app).get("/api/v1/diagnostics/models")
    assert response.status_code == 200
    body = response.json()
    assert body["supervised_training"] is False
    assert body["reported_metrics"] is None
    assert body["reference_files"] == []
