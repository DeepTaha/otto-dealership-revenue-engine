import uuid
from typing import cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import OrganisationPhoneNumber


class OrganisationPhoneNumberRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_active_by_phone(self, phone_number_e164: str) -> OrganisationPhoneNumber | None:
        return cast(
            OrganisationPhoneNumber | None,
            await self.db.scalar(
                select(OrganisationPhoneNumber).where(
                    OrganisationPhoneNumber.phone_number_e164 == phone_number_e164,
                    OrganisationPhoneNumber.is_active.is_(True),
                )
            ),
        )

    async def get_active_by_org_id(self, org_id: uuid.UUID) -> OrganisationPhoneNumber | None:
        return cast(
            OrganisationPhoneNumber | None,
            await self.db.scalar(
                select(OrganisationPhoneNumber)
                .where(
                    OrganisationPhoneNumber.org_id == org_id,
                    OrganisationPhoneNumber.is_active.is_(True),
                )
                .order_by(OrganisationPhoneNumber.created_at)
            ),
        )
