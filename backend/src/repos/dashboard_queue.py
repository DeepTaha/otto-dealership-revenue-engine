import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import DashboardQueue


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
