from fastapi import APIRouter

router = APIRouter()

@router.get("/health")
def messaging_health():
    return {"module": "messaging", "status": "running"}