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


def test_phase6b_diagnostics_report_real_execution_without_false_s1_claim(tmp_path, monkeypatch):
    report_path = tmp_path / "phase6b_diagnostics.json"
    report_path.write_text(
        json.dumps(
            {
                "status": "executed_real_raster_processing",
                "generated_at_utc": "2026-12-01T18:00:00Z",
                "common_grid": {"crs": "EPSG:32645", "resolution_m": 20},
                "aoi": {"warning": "screening only"},
                "sentinel1_rtc": {"available": False},
            }
        )
    )
    monkeypatch.setattr(diagnostics, "PHASE6B_REPORT_PATH", report_path)

    response = TestClient(app).get("/api/v1/diagnostics/phase6b")
    assert response.status_code == 200
    body = response.json()
    assert body["real_raster_outputs"] is True
    assert body["sentinel2"] == "executed"
    assert body["sentinel1_rtc"] is False


def test_phase7b1_status_keeps_final_aoi_unresolved(tmp_path, monkeypatch):
    report_path = tmp_path / "research_readiness.json"
    report_path.write_text(
        json.dumps(
            {
                "final_study_aoi_selected": False,
                "primary_research_site_recommended": False,
                "boundary_record_count": 0,
                "independent_reference_count": 0,
                "phase7c_safe_to_resume": False,
                "existing_phase6b_preserved": True,
            }
        )
    )
    monkeypatch.setattr(diagnostics, "AOI7B1_READINESS_PATH", report_path)

    response = TestClient(app).get("/api/v1/diagnostics/phase7b1")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "unresolved_final_aoi"
    assert body["final_study_aoi_selected"] is False
    assert body["phase7c_safe_to_resume"] is False


def test_visual_explorer_reports_real_s2_and_unavailable_elevation(tmp_path, monkeypatch):
    raster_dir = tmp_path / "phase6b"
    raster_dir.mkdir()
    (raster_dir / "phase6b_diagnostics.json").write_text(
        json.dumps(
            {
                "sentinel2": {
                    "before": {
                        "acquired_at": "2024-01-02T04:52:11Z",
                        "item_id": "before-real-item",
                    },
                    "after": {
                        "acquired_at": "2024-12-27T04:52:21Z",
                        "item_id": "after-real-item",
                    },
                }
            }
        )
    )
    preview_dir = raster_dir / "previews"
    preview_dir.mkdir()
    (preview_dir / "ndvi.png").write_bytes(b"real-preview-placeholder")
    monkeypatch.setattr(diagnostics, "PHASE6B_OUTPUT_PATH", raster_dir)

    response = TestClient(app).get("/api/v1/diagnostics/visual-explorer")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "partial_real_data"
    assert body["satellite"]["available"] is True
    assert body["terrain"]["available"] is False
    assert body["excavation_depth"]["available"] is False
    assert "suitable elevation evidence" in body["excavation_depth"]["status"]
