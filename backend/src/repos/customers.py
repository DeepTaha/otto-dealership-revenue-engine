import uuid
from typing import cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models import Customer, Vehicle


class CustomerRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_org_and_phone(self, *, org_id: uuid.UUID, phone_e164: str) -> Customer | None:
        return cast(
            Customer | None,
            await self.db.scalar(
                select(Customer)
                .options(selectinload(Customer.vehicles))
                .where(Customer.org_id == org_id, Customer.primary_phone_e164 == phone_e164)
            ),
        )

    async def get_primary_vehicle(self, customer_id: uuid.UUID) -> Vehicle | None:
        return cast(
            Vehicle | None,
            await self.db.scalar(
                select(Vehicle)
                .where(Vehicle.customer_id == customer_id)
                .order_by(
                    Vehicle.next_service_due_at.is_(None),
                    Vehicle.next_service_due_at,
                    Vehicle.created_at,
                )
            ),
        )
