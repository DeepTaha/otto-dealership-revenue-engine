from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


def to_camel(value: str) -> str:
    parts = value.split("_")
    return parts[0] + "".join(part.title() for part in parts[1:])


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


QueueStatus = Literal["open", "resolved", "ignored"]
QueuePatchStatus = Literal["open", "resolved", "ignored"]


class QueueCustomer(CamelModel):
    id: uuid.UUID | None
    display_name: str
    phone: str | None
    email: str | None = None


class QueueVehicle(CamelModel):
    plate: str | None = None
    make: str | None = None
    model: str | None = None
    year: int | None = None
    vin: str | None = None


class QueueAssignee(CamelModel):
    id: uuid.UUID
    display_name: str | None
    email: str


class QueueTranscriptTurn(CamelModel):
    t: str
    spk: Literal["customer", "ai", "agent"]
    text: str
    hi: bool = False


class QueueItemResponse(CamelModel):
    id: uuid.UUID
    channel: Literal["call"] = "call"
    source_type: str
    source_id: uuid.UUID
    status: QueueStatus
    urgent: bool
    priority: str
    department: str | None
    reason: str | None
    summary: str | None
    sentiment: str | None
    signals: list[str] = Field(default_factory=list)
    ai_bullets: list[str] = Field(default_factory=list)
    recommended_action: str | None = None
    opened_at: datetime
    assigned_at: datetime | None
    customer: QueueCustomer
    vehicle: QueueVehicle | None = None
    assignee: QueueAssignee | None = None


class QueueCallDetail(CamelModel):
    call_id: uuid.UUID
    retell_call_id: str | None
    started_at: datetime | None
    ended_at: datetime | None
    call_status: str | None
    disconnection_reason: str | None
    recording_url_external: str | None
    transcript: list[QueueTranscriptTurn] = Field(default_factory=list)
    transcript_text: str | None = None


class QueueHistoryItem(CamelModel):
    id: uuid.UUID
    channel: Literal["call"] = "call"
    title: str
    summary: str | None
    status: str | None
    occurred_at: datetime | None
    current: bool


class QueueDetailResponse(QueueItemResponse):
    call: QueueCallDetail | None = None
    history: list[QueueHistoryItem] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueuePatchRequest(CamelModel):
    status: QueuePatchStatus | None = None
    assigned_to_user_id: uuid.UUID | None = None
    clear_assignee: bool = False
