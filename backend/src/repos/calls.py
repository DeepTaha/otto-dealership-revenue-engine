import uuid
from datetime import datetime
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Call


class CallRepo:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_retell_call_id(self, retell_call_id: str) -> Call | None:
        return cast(
            Call | None,
            await self.db.scalar(select(Call).where(Call.retell_call_id == retell_call_id)),
        )

    async def create(
        self,
        *,
        org_id: uuid.UUID,
        customer_id: uuid.UUID | None,
        retell_call_id: str | None,
        from_number_e164: str,
        to_number_e164: str,
        direction: str | None,
        call_status: str | None,
        event_type: str | None,
        agent_id: str | None,
        agent_version: int | None,
        started_at: datetime | None,
        ended_at: datetime | None,
        disconnection_reason: str | None,
        analysis_summary: str | None,
        transcript_text: str | None,
        transcript_json: dict[str, Any] | list[Any] | None,
        recording_url_external: str | None,
        dynamic_variables_snapshot: dict[str, str] | None,
        call_metadata: dict[str, Any] | None,
    ) -> Call:
        call = Call(
            org_id=org_id,
            customer_id=customer_id,
            retell_call_id=retell_call_id,
            from_number_e164=from_number_e164,
            to_number_e164=to_number_e164,
            direction=direction,
            call_status=call_status,
            event_type=event_type,
            agent_id=agent_id,
            agent_version=agent_version,
            started_at=started_at,
            ended_at=ended_at,
            disconnection_reason=disconnection_reason,
            analysis_summary=analysis_summary,
            transcript_text=transcript_text,
            transcript_json=transcript_json,
            recording_url_external=recording_url_external,
            audio_storage_status="external_only" if recording_url_external else None,
            dynamic_variables_snapshot=dynamic_variables_snapshot,
            call_metadata=call_metadata,
        )
        self.db.add(call)
        await self.db.flush()
        return call

    async def commit(self) -> None:
        await self.db.commit()
