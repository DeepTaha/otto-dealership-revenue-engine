import uuid
from typing import Any, Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import get_db
from src.deps.auth import get_current_user, require_org_role
from src.models import Call, Customer, DashboardQueue, OrgMember, User
from src.repos.dashboard_queue import DashboardQueueRepo
from src.schemas.queue import (
    QueueAssignee,
    QueueCallDetail,
    QueueCustomer,
    QueueDetailResponse,
    QueueHistoryItem,
    QueueItemResponse,
    QueuePatchRequest,
    QueueTranscriptTurn,
    QueueVehicle,
)

router = APIRouter(prefix="/orgs/{org_slug}/queue")


@router.get("", response_model=list[QueueItemResponse], response_model_by_alias=True)
async def list_queue_items(
    status_filter: Literal["open", "resolved", "ignored", "any"] = Query("open", alias="status"),
    department: str | None = Query(None),
    urgent_only: bool = Query(False, alias="urgentOnly"),
    mine: bool = Query(False),
    search: str | None = Query(None),
    sort: Literal["newest", "oldest", "urgency", "sentiment"] = Query("newest"),
    member: OrgMember = Depends(require_org_role("admin", "editor", "viewer")),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[QueueItemResponse]:
    repo = DashboardQueueRepo(db)
    items = await repo.list_for_org(
        org_id=member.org_id,
        status=status_filter,
        department=department,
        urgent_only=urgent_only,
        assigned_to_user_id=current_user.id if mine else None,
        search=search,
        sort=sort,
    )
    return [_queue_item_response(item) for item in items]


@router.get("/{queue_item_id}", response_model=QueueDetailResponse, response_model_by_alias=True)
async def get_queue_item(
    queue_item_id: uuid.UUID,
    member: OrgMember = Depends(require_org_role("admin", "editor", "viewer")),
    db: AsyncSession = Depends(get_db),
) -> QueueDetailResponse:
    repo = DashboardQueueRepo(db)
    queue_item = await repo.get_by_id_for_org(org_id=member.org_id, queue_item_id=queue_item_id)
    if queue_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Queue item not found")
    call = await repo.get_call_for_queue_item(queue_item)
    history = await _history(db=db, queue_item=queue_item, call=call)
    return _queue_detail_response(queue_item=queue_item, call=call, history=history)


@router.patch("/{queue_item_id}", response_model=QueueDetailResponse, response_model_by_alias=True)
async def update_queue_item(
    queue_item_id: uuid.UUID,
    body: QueuePatchRequest,
    member: OrgMember = Depends(require_org_role("admin", "editor", "viewer")),
    db: AsyncSession = Depends(get_db),
) -> QueueDetailResponse:
    repo = DashboardQueueRepo(db)
    queue_item = await repo.get_by_id_for_org(org_id=member.org_id, queue_item_id=queue_item_id)
    if queue_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Queue item not found")

    if body.status == "resolved":
        await repo.mark_resolved(queue_item)
    elif body.status == "ignored":
        await repo.mark_ignored(queue_item)
    elif body.status == "open":
        await repo.reopen(queue_item)

    if body.clear_assignee:
        await repo.unassign(queue_item)
    elif body.assigned_to_user_id is not None:
        assignee = await repo.get_user_for_org(
            org_id=member.org_id,
            user_id=body.assigned_to_user_id,
        )
        if assignee is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assignee is not a member of this organisation",
            )
        await repo.assign(queue_item, assignee.id)

    await repo.commit()
    refreshed = await repo.get_by_id_for_org(org_id=member.org_id, queue_item_id=queue_item_id)
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Queue item not found")
    call = await repo.get_call_for_queue_item(refreshed)
    history = await _history(db=db, queue_item=refreshed, call=call)
    return _queue_detail_response(queue_item=refreshed, call=call, history=history)


def _queue_item_response(item: DashboardQueue) -> QueueItemResponse:
    metadata = _postprocessing(item.queue_metadata)
    customer = _customer_response(item.customer)
    vehicle = _vehicle_response(item.customer)
    return QueueItemResponse(
        id=item.id,
        source_type=item.source_type,
        source_id=item.source_id,
        status=cast(Literal["open", "resolved", "ignored"], item.status),
        urgent=item.priority == "urgent",
        priority=item.priority,
        department=item.department,
        reason=item.reason,
        summary=item.summary,
        sentiment=item.sentiment,
        signals=item.tags or _string_list(metadata.get("signals")),
        ai_bullets=_string_list(metadata.get("ai_bullets")),
        recommended_action=_optional_string(metadata.get("recommended_action")),
        opened_at=item.opened_at,
        assigned_at=item.assigned_at,
        customer=customer,
        vehicle=vehicle,
        assignee=_assignee_response(item.assigned_to_user),
    )


def _queue_detail_response(
    *,
    queue_item: DashboardQueue,
    call: Call | None,
    history: list[QueueHistoryItem],
) -> QueueDetailResponse:
    base = _queue_item_response(queue_item).model_dump()
    return QueueDetailResponse(
        **base,
        call=_call_detail(queue_item=queue_item, call=call),
        history=history,
        metadata=dict(queue_item.queue_metadata or {}),
    )


def _customer_response(customer: Customer | None) -> QueueCustomer:
    if customer is None:
        return QueueCustomer(id=None, display_name="Unknown customer", phone=None)
    name = " ".join(part for part in (customer.first_name, customer.last_name) if part)
    return QueueCustomer(
        id=customer.id,
        display_name=name or customer.primary_phone_e164,
        phone=customer.primary_phone_e164,
        email=customer.email,
    )


def _vehicle_response(customer: Customer | None) -> QueueVehicle | None:
    if customer is None or not customer.vehicles:
        return None
    vehicle = customer.vehicles[0]
    return QueueVehicle(
        plate=vehicle.registration_plate,
        make=vehicle.make,
        model=vehicle.model,
        year=vehicle.year,
        vin=vehicle.vin,
    )


def _assignee_response(user: User | None) -> QueueAssignee | None:
    if user is None:
        return None
    return QueueAssignee(id=user.id, display_name=user.display_name, email=user.email)


def _call_detail(*, queue_item: DashboardQueue, call: Call | None) -> QueueCallDetail | None:
    if call is None:
        return None
    metadata = _postprocessing(queue_item.queue_metadata)
    transcript = _transcript_turns(metadata.get("transcript"), call.transcript_json)
    return QueueCallDetail(
        call_id=call.id,
        retell_call_id=call.retell_call_id,
        started_at=call.started_at,
        ended_at=call.ended_at,
        call_status=call.call_status,
        disconnection_reason=call.disconnection_reason,
        recording_url_external=call.recording_url_external,
        transcript=transcript,
        transcript_text=call.transcript_text,
    )


def _postprocessing(metadata: dict[str, object] | None) -> dict[str, object]:
    value = (metadata or {}).get("postprocessing")
    return value if isinstance(value, dict) else {}


def _transcript_turns(
    metadata_turns: object,
    transcript_json: dict[str, Any] | list[Any] | None,
) -> list[QueueTranscriptTurn]:
    metadata = _transcript_turn_list(metadata_turns)
    raw = _transcript_turn_list(_raw_transcript_turns(transcript_json))
    if raw and _has_word_offsets(transcript_json):
        return _merge_transcript_highlights(raw, metadata)
    if metadata:
        return metadata
    return raw


def _raw_transcript_turns(transcript_json: dict[str, Any] | list[Any] | None) -> object:
    if isinstance(transcript_json, list):
        return transcript_json
    if isinstance(transcript_json, dict):
        return transcript_json.get("turns") or transcript_json.get("transcript")
    return None


def _transcript_turn_list(raw_turns: object) -> list[QueueTranscriptTurn]:
    if not isinstance(raw_turns, list):
        return []
    turns: list[QueueTranscriptTurn] = []
    for item in raw_turns:
        if not isinstance(item, dict):
            continue
        text = item.get("text") or item.get("content") or item.get("message")
        if not isinstance(text, str) or not text.strip():
            continue
        speaker = str(item.get("spk") or item.get("role") or item.get("speaker") or "customer")
        turns.append(
            QueueTranscriptTurn(
                t=_transcript_timestamp(item),
                spk=_speaker(speaker),
                text=text.strip(),
                hi=bool(item.get("hi", False)),
            )
        )
    return turns


def _transcript_timestamp(item: dict[str, Any]) -> str:
    for key in ("t", "time", "timestamp"):
        value = item.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()

    words = item.get("words")
    if isinstance(words, list):
        for word in words:
            if not isinstance(word, dict):
                continue
            seconds = _nonnegative_seconds(word.get("start"))
            if seconds is not None:
                return _format_seconds(seconds)
    return ""


def _nonnegative_seconds(value: object) -> float | None:
    if isinstance(value, int | float) and value >= 0:
        return float(value)
    if isinstance(value, str) and value.strip():
        try:
            seconds = float(value)
        except ValueError:
            return None
        if seconds >= 0:
            return seconds
    return None


def _format_seconds(seconds: float) -> str:
    return f"{seconds:.3f}".rstrip("0").rstrip(".")


def _has_word_offsets(transcript_json: dict[str, Any] | list[Any] | None) -> bool:
    raw_turns = _raw_transcript_turns(transcript_json)
    if not isinstance(raw_turns, list):
        return False
    for item in raw_turns:
        if not isinstance(item, dict):
            continue
        words = item.get("words")
        if not isinstance(words, list):
            continue
        if any(
            isinstance(word, dict) and _nonnegative_seconds(word.get("start")) is not None
            for word in words
        ):
            return True
    return False


def _merge_transcript_highlights(
    raw: list[QueueTranscriptTurn],
    metadata: list[QueueTranscriptTurn],
) -> list[QueueTranscriptTurn]:
    if not metadata:
        return raw
    highlighted: list[QueueTranscriptTurn] = []
    for index, turn in enumerate(raw):
        metadata_turn = metadata[index] if index < len(metadata) else None
        highlighted.append(
            QueueTranscriptTurn(
                t=turn.t,
                spk=turn.spk,
                text=turn.text,
                hi=metadata_turn.hi if metadata_turn is not None else turn.hi,
            )
        )
    return highlighted


def _speaker(value: str) -> Literal["customer", "ai", "agent"]:
    lowered = value.lower()
    if "agent" in lowered and "ai" not in lowered:
        return "agent"
    if "assistant" in lowered or "ai" in lowered or "bot" in lowered:
        return "ai"
    return "customer"


async def _history(
    *,
    db: AsyncSession,
    queue_item: DashboardQueue,
    call: Call | None,
) -> list[QueueHistoryItem]:
    if queue_item.customer_id is None:
        return []
    rows = (
        await db.scalars(
            select(Call)
            .where(Call.customer_id == queue_item.customer_id)
            .order_by(Call.started_at.desc().nullslast(), Call.created_at.desc())
            .limit(10)
        )
    ).all()
    return [
        QueueHistoryItem(
            id=row.id,
            title=row.analysis_summary or row.event_type or "Call",
            summary=row.analysis_summary,
            status=row.call_status,
            occurred_at=row.started_at or row.created_at,
            current=bool(call and row.id == call.id),
        )
        for row in rows
    ]


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]


def _optional_string(value: object) -> str | None:
    return value if isinstance(value, str) else None
