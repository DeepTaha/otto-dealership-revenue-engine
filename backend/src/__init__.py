from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def voice_health() -> dict[str, str]:
    return {"module": "voice", "status": "running"}
