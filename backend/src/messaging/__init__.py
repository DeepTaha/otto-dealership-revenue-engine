from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def messaging_health() -> dict[str, str]:
    return {"module": "messaging", "status": "running"}
