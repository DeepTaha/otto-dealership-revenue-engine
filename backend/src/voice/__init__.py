from fastapi import APIRouter

router = APIRouter()

@router.get('/health')
def voice_health():
    return {'module': 'voice', 'status': 'running'}
