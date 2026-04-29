from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def booking_health() -> dict[str, str]:
    return {"module": "booking", "status": "running"}
