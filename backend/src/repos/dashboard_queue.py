import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models import Call, Customer, DashboardQueue, OrgMember, User, Vehicle


class DashboardQueueRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_source(
        self, *, source_type: str, source_id: uuid.UUID
    ) -> DashboardQueue | None:
        return cast(
            DashboardQueue | None,
            await self.db.scalar(
                select(DashboardQueue).where(
                    DashboardQueue.source_type == source_type,
                    DashboardQueue.source_id == source_id,
                )
            ),
        )

    async def get_by_id_for_org(
        self,
        *,
        org_id: uuid.UUID,
        queue_item_id: uuid.UUID,
    ) -> DashboardQueue | None:
        return cast(
            DashboardQueue | None,
            await self.db.scalar(
                select(DashboardQueue)
                .where(DashboardQueue.org_id == org_id, DashboardQueue.id == queue_item_id)
                .options(
                    selectinload(DashboardQueue.customer).selectinload(Customer.vehicles),
                    selectinload(DashboardQueue.assigned_to_user),
                )
            ),
        )

    async def list_for_org(
        self,
        *,
        org_id: uuid.UUID,
        status: str | None,
        department: str | None,
        urgent_only: bool,
        assigned_to_user_id: uuid.UUID | None,
        search: str | None,
        sort: str,
    ) -> list[DashboardQueue]:
        stmt = (
            select(DashboardQueue)
            .where(DashboardQueue.org_id == org_id)
            .options(
                selectinload(DashboardQueue.customer),
                selectinload(DashboardQueue.customer).selectinload(Customer.vehicles),
                selectinload(DashboardQueue.assigned_to_user),
            )
        )
        if status and status != "any":
            stmt = stmt.where(DashboardQueue.status == status)
        if department and department != "all":
            stmt = stmt.where(DashboardQueue.department == department)
        if urgent_only:
            stmt = stmt.where(DashboardQueue.priority == "urgent")
        if assigned_to_user_id:
            stmt = stmt.where(DashboardQueue.assigned_to_user_id == assigned_to_user_id)
        if search:
            pattern = f"%{search}%"
            stmt = stmt.outerjoin(Customer, DashboardQueue.customer_id == Customer.id).outerjoin(
                Vehicle,
                Vehicle.customer_id == Customer.id,
            )
            stmt = stmt.where(
                DashboardQueue.reason.ilike(pattern)
                | DashboardQueue.summary.ilike(pattern)
                | DashboardQueue.department.ilike(pattern)
                | Customer.first_name.ilike(pattern)
                | Customer.last_name.ilike(pattern)
                | Customer.primary_phone_e164.ilike(pattern)
                | Customer.email.ilike(pattern)
                | Vehicle.registration_plate.ilike(pattern)
                | Vehicle.vin.ilike(pattern)
            ).distinct()
        if sort == "oldest":
            stmt = stmt.order_by(DashboardQueue.opened_at.asc())
        elif sort == "urgency":
            stmt = stmt.order_by(DashboardQueue.priority.desc(), DashboardQueue.opened_at.desc())
        elif sort == "sentiment":
            stmt = stmt.order_by(DashboardQueue.sentiment.asc(), DashboardQueue.opened_at.desc())
        else:
            stmt = stmt.order_by(DashboardQueue.opened_at.desc())
        return list((await self.db.scalars(stmt)).all())

    async def get_call_for_queue_item(self, queue_item: DashboardQueue) -> Call | None:
        if queue_item.source_type != "call":
            return None
        return cast(Call | None, await self.db.get(Call, queue_item.source_id))

    async def get_user_for_org(
        self,
        *,
        org_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> User | None:
        return cast(
            User | None,
            await self.db.scalar(
                select(User)
                .join(OrgMember, OrgMember.user_id == User.id)
                .where(User.id == user_id, OrgMember.org_id == org_id)
            ),
        )

    async def create_for_call(
        self,
        *,
        org_id: uuid.UUID,
        customer_id: uuid.UUID | None,
        call_id: uuid.UUID,
        assigned_to_user_id: uuid.UUID | None = None,
        priority: str = "normal",
        department: str | None = None,
        reason: str | None = None,
        summary: str | None = None,
        tags: list[str] | None = None,
        sentiment: str | None = None,
        queue_metadata: dict[str, Any] | None = None,
    ) -> DashboardQueue:
        assigned_at = datetime.now(UTC) if assigned_to_user_id else None
        queue_item = DashboardQueue(
            org_id=org_id,
            customer_id=customer_id,
            assigned_to_user_id=assigned_to_user_id,
            source_type="call",
            source_id=call_id,
            status="open",
            priority=priority,
            department=department,
            reason=reason,
            summary=summary,
            tags=tags,
            sentiment=sentiment,
            assigned_at=assigned_at,
            queue_metadata=queue_metadata,
        )
        self.db.add(queue_item)
        await self.db.flush()
        return queue_item

    async def assign(self, queue_item: DashboardQueue, user_id: uuid.UUID) -> DashboardQueue:
        queue_item.assigned_to_user_id = user_id
        queue_item.assigned_at = datetime.now(UTC)
        await self.db.flush()
        return queue_item

    async def unassign(self, queue_item: DashboardQueue) -> DashboardQueue:
        queue_item.assigned_to_user_id = None
        queue_item.assigned_at = None
        await self.db.flush()
        return queue_item

    async def mark_resolved(self, queue_item: DashboardQueue) -> DashboardQueue:
        queue_item.status = "resolved"
        queue_item.resolved_at = datetime.now(UTC)
        await self.db.flush()
        return queue_item

    async def mark_ignored(self, queue_item: DashboardQueue) -> DashboardQueue:
        queue_item.status = "ignored"
        queue_item.ignored_at = datetime.now(UTC)
        await self.db.flush()
        return queue_item

    async def reopen(self, queue_item: DashboardQueue) -> DashboardQueue:
        queue_item.status = "open"
        queue_item.resolved_at = None
        queue_item.ignored_at = None
        await self.db.flush()
        return queue_item

    async def commit(self) -> None:
        await self.db.commit()
