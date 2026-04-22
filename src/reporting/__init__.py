from fastapi import APIRouter

router = APIRouter()

@router.get("/health")
def reporting_health():
    return {"module": "reporting", "status": "running"}