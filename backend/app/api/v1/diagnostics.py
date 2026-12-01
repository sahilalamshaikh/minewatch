import json
from pathlib import Path

from fastapi import APIRouter

from app.satellite.gee import configuration_status

router = APIRouter(prefix="/diagnostics", tags=["data diagnostics"])
REPORT_PATH = Path(__file__).resolve().parents[4] / "reports" / "coverage_summary.json"
PROCESSING_CONFIG_PATH = Path(__file__).resolve().parents[4] / "config" / "phase6-processing.json"
MODEL_CONFIG_PATH = Path(__file__).resolve().parents[4] / "config" / "phase7-modeling.json"
REFERENCE_PATH = Path(__file__).resolve().parents[4] / "data" / "validation"


@router.get("")
def diagnostics():
    return {
        "satellite_catalog": {"status": "not_configured", "observations_ingested": False},
        "earth_engine": configuration_status(),
        "processing_workers": {"status": "not_configured"},
        "administrative_boundaries": {"status": "not_imported"},
    }


@router.get("/coverage")
def coverage_report():
    if not REPORT_PATH.is_file():
        from fastapi import HTTPException

        raise HTTPException(
            status_code=404,
            detail="Coverage report is not available; run scripts/verify_stac_coverage.py.",
        )
    with REPORT_PATH.open(encoding="utf-8") as file:
        return json.load(file)


@router.get("/processing")
def processing_status():
    if not PROCESSING_CONFIG_PATH.is_file():
        return {
            "status": "not_configured",
            "real_data_processed": False,
            "blocking_prerequisites": ["Approved mine AOI", "Downloaded/accessible actual acquisitions"],
        }
    with PROCESSING_CONFIG_PATH.open(encoding="utf-8") as file:
        config = json.load(file)
    return {
        "status": "foundation_ready",
        "real_data_processed": False,
        "algorithm": config["algorithm"],
        "algorithm_version": config["algorithm_version"],
        "blocking_prerequisites": [
            "Approved mine AOI",
            "Independent reference data",
            "Actual raster acquisition",
        ],
        "experiments": {
            "sentinel2_only": "not_ready",
            "sentinel1_only": "not_ready",
            "combined": "not_ready",
        },
    }


@router.get("/models")
def model_status():
    if not MODEL_CONFIG_PATH.is_file():
        return {"status": "not_configured", "supervised_training": False}
    with MODEL_CONFIG_PATH.open(encoding="utf-8") as file:
        config = json.load(file)
    reference_files = (
        [
            str(path)
            for path in REFERENCE_PATH.iterdir()
            if path.is_file()
            and path.suffix.lower() in {".geojson", ".gpkg", ".shp", ".csv"}
            and "template" not in path.name.lower()
        ]
        if REFERENCE_PATH.is_dir()
        else []
    )
    return {
        "status": "foundation_ready",
        "supervised_training": False,
        "require_reference_validation": config["require_reference_validation"],
        "reference_files": reference_files,
        "experiments": config["experiments"],
        "blocking_prerequisites": [
            "Approved mine AOI",
            "Actual Phase 6 raster outputs",
            "Independently verified reference observations",
            "Spatial train/validation/test partitions",
        ],
        "reported_metrics": None,
    }
