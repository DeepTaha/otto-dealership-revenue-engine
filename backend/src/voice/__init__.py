from fastapi import APIRouter

from src.voice.retell import router as retell_router

router = APIRouter()
router.include_router(retell_router)


@router.get("/health")
def voice_health() -> dict[str, str]:
    return {"module": "voice", "status": "running"}
