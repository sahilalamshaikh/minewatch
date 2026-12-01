from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("")
def list_reports():
    return []


@router.post("", status_code=503)
def request_report():
    raise HTTPException(
        status_code=503,
        detail="Report workers are not configured; no report was generated.",
    )
