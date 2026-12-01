import json
from pathlib import Path

from fastapi import APIRouter

from app.satellite.gee import configuration_status

router = APIRouter(prefix="/diagnostics", tags=["data diagnostics"])
REPORT_PATH = Path(__file__).resolve().parents[4] / "reports" / "coverage_summary.json"
PROCESSING_CONFIG_PATH = Path(__file__).resolve().parents[4] / "config" / "phase6-processing.json"
PHASE6B_REPORT_PATH = Path(__file__).resolve().parents[4] / "data" / "processed" / "phase6b" / "phase6b_diagnostics.json"
MODEL_CONFIG_PATH = Path(__file__).resolve().parents[4] / "config" / "phase7-modeling.json"
REFERENCE_PATH = Path(__file__).resolve().parents[4] / "data" / "validation"
AOI7B1_READINESS_PATH = Path(__file__).resolve().parents[4] / "reports" / "phase7b1" / "research_readiness.json"
PHASE6B_OUTPUT_PATH = Path(__file__).resolve().parents[4] / "data" / "processed" / "phase6b"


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


@router.get("/phase6b")
def phase6b_status():
    if not PHASE6B_REPORT_PATH.is_file():
        return {
            "status": "not_executed",
            "real_raster_outputs": False,
            "sentinel2": "not_available",
            "sentinel1_rtc": "not_available",
        }
    with PHASE6B_REPORT_PATH.open(encoding="utf-8") as file:
        report = json.load(file)
    return {
        "status": report.get("status"),
        "real_raster_outputs": True,
        "sentinel2": "executed",
        "sentinel1_rtc": report.get("sentinel1_rtc", {}).get("available", False),
        "common_grid": report.get("common_grid"),
        "aoi_warning": report.get("aoi", {}).get("warning"),
        "generated_at_utc": report.get("generated_at_utc"),
    }


@router.get("/phase7b1")
def phase7b1_status():
    if not AOI7B1_READINESS_PATH.is_file():
        return {"status": "not_available", "final_study_aoi_selected": False}
    with AOI7B1_READINESS_PATH.open(encoding="utf-8") as file:
        report = json.load(file)
    return {
        "status": "unresolved_final_aoi",
        "final_study_aoi_selected": report["final_study_aoi_selected"],
        "primary_research_site_recommended": report["primary_research_site_recommended"],
        "boundary_record_count": report["boundary_record_count"],
        "independent_reference_count": report["independent_reference_count"],
        "phase7c_safe_to_resume": report["phase7c_safe_to_resume"],
        "existing_phase6b_preserved": report["existing_phase6b_preserved"],
    }


@router.get("/visual-explorer")
def visual_explorer_readiness():
    raster_dir = PHASE6B_OUTPUT_PATH
    report_path = raster_dir / "phase6b_diagnostics.json"
    if not report_path.is_file():
        return {
            "status": "unavailable",
            "mine_boundary": "no_registered_mining_boundary",
            "satellite": {"available": False},
            "terrain": {"available": False, "reason": "No DEM raster is available"},
            "excavation_depth": {
                "available": False,
                "status": "Actual excavation depth cannot currently be estimated because suitable elevation evidence is unavailable.",
            },
            "observation_dates": [],
            "permission": {"available": False},
        }
    report = json.loads(report_path.read_text(encoding="utf-8"))
    preview_dir = raster_dir / "previews"
    previews = (
        sorted(path.name for path in preview_dir.glob("*.png"))
        if preview_dir.is_dir()
        else []
    )
    before = report["sentinel2"]["before"]
    after = report["sentinel2"]["after"]
    return {
        "status": "partial_real_data",
        "mine_boundary": "no_registered_mining_boundary",
        "satellite": {
            "available": True,
            "source": "Sentinel-2 L2A",
            "crs": "EPSG:32645",
            "resolution_m": 20,
            "observation_dates": [before["acquired_at"], after["acquired_at"]],
            "items": [before["item_id"], after["item_id"]],
            "layers": {
                "ndvi": ["before/ndvi.tif", "after/ndvi.tif", "ndvi_change.tif"],
                "bsi": ["before/bsi.tif", "after/bsi.tif", "bsi_change.tif"],
                "surface_reflectance": ["B02", "B03", "B04", "B08", "B11", "B12"],
            },
            "previews": previews,
        },
        "terrain": {
            "available": False,
            "reason": "No actual DEM or repeat elevation raster is available",
        },
        "excavation_depth": {
            "available": False,
            "status": "Actual excavation depth cannot currently be estimated because suitable elevation evidence is unavailable.",
        },
        "observation_dates": [before["acquired_at"], after["acquired_at"]],
        "permission": {
            "available": False,
            "status": "No verified mine boundary or permission overlay is available",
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
