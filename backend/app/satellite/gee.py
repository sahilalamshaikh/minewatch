from app.core.config import get_settings


def configuration_status() -> dict:
    settings = get_settings()
    project_configured = bool(settings.gee_project and settings.gee_project.strip())
    return {
        "provider": "google_earth_engine",
        "project_configured": project_configured,
        "authentication_checked": False,
        "catalog_queries_enabled": False,
        "status": "project_missing" if not project_configured else "adapter_not_enabled",
        "note": "No Earth Engine credentials are read by the frontend or exposed by this endpoint.",
    }
