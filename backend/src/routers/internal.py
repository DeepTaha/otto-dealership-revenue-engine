import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.settings import get_settings
from src.db import get_db
from src.models import User

router = APIRouter()
logger = logging.getLogger(__name__)
settings = get_settings()


class SyncPayload(BaseModel):
    sub: str
    display_name: str | None = None
    avatar_url: str | None = None
    email: str | None = None


@router.post("/internal/sync")
async def sync_profile(
    payload: SyncPayload,
    db: AsyncSession = Depends(get_db),
    x_internal_secret: str = Header(default="", alias="x-internal-secret"),
) -> dict[str, str]:
    if x_internal_secret != settings.INTERNAL_SYNC_SECRET:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal secret",
        )

    user = await db.scalar(select(User).where(User.auth0_sub == payload.sub))
    if not user:
        logger.error("Sync called for unknown sub: %s", payload.sub)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user.display_name = payload.display_name
    user.avatar_url = payload.avatar_url
    if payload.email:
        user.email = payload.email
    user.last_synced_at = datetime.now(UTC)
    await db.commit()
    return {"status": "ok"}
