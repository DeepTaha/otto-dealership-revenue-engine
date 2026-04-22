from fastapi import APIRouter

router = APIRouter()

@router.get("/health")
def booking_health():
    return {"module": "booking", "status": "running"}