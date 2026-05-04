import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from src.core.settings import get_settings
from src.models import Call, Customer, DashboardQueue, Vehicle
from src.routers.queue import _queue_item_response, _transcript_turns
from src.services.queue_postprocessor import QueueExtraction, TranscriptQueuePostprocessor
from src.services.retell import RetellService


def test_extracts_urgent_human_queue_context_from_complaint_call() -> None:
    extractor = TranscriptQueuePostprocessor()

    result = extractor.extract(
        transcript_text=None,
        transcript_json=[
            {
                "time": "14:20:03",
                "role": "customer",
                "text": "This is the third time I'm calling. Nobody called me back.",
            },
            {
                "time": "14:20:18",
                "role": "assistant",
                "text": "I will have your advisor call back within 10 minutes.",
            },
            {
                "time": "14:20:32",
                "role": "customer",
                "text": "If I do not hear back today I am leaving a review.",
            },
        ],
        analysis_summary=None,
        call_analysis=None,
    )

    assert result.needs_human is True
    assert result.priority == "urgent"
    assert result.department == "Service"
    assert result.reason == "Complaint"
    assert result.sentiment == "neg"
    assert "review-risk" in result.signals
    assert result.recommended_action is not None
    assert result.transcript[0].hi is True


def test_extracts_autonomous_booking_without_queue_need() -> None:
    extractor = TranscriptQueuePostprocessor()

    result = extractor.extract(
        transcript_text=(
            "Customer: Can I book an oil service?\n" "AI: Booked for Friday.\n" "Customer: Thanks."
        ),
        transcript_json=None,
        analysis_summary=None,
        call_analysis=None,
    )

    assert result.needs_human is False
    assert result.reason == "Booking request"
    assert result.priority == "normal"
    assert result.recommended_action is None


def test_extract_uses_retell_word_start_for_transcript_turn_timestamps() -> None:
    extractor = TranscriptQueuePostprocessor()

    result = extractor.extract(
        transcript_text=None,
        transcript_json=[
            {
                "role": "agent",
                "content": "Thanks for calling.",
                "words": [
                    {"word": "Thanks", "start": 1.319, "end": 1.684},
                    {"word": "for", "start": 1.684, "end": 1.826},
                ],
            },
            {
                "role": "user",
                "content": "I need to reschedule.",
                "words": [{"word": "I", "start": "15.245", "end": 15.31}],
            },
        ],
        analysis_summary=None,
        call_analysis=None,
    )

    assert result.transcript[0].t == "1.319"
    assert result.transcript[0].spk == "agent"
    assert result.transcript[1].t == "15.245"


def test_queue_detail_transcript_prefers_retell_word_offsets_over_metadata() -> None:
    turns = _transcript_turns(
        [
            {"t": "", "spk": "agent", "text": "Thanks for calling.", "hi": True},
            {"t": "", "spk": "customer", "text": "I need to reschedule.", "hi": False},
        ],
        [
            {
                "role": "agent",
                "content": "Thanks for calling.",
                "words": [{"word": "Thanks", "start": 1.319, "end": 1.684}],
            },
            {
                "role": "user",
                "content": "I need to reschedule.",
                "words": [{"word": "I", "start": 145.972, "end": 146.1}],
            },
        ],
    )

    assert [turn.t for turn in turns] == ["1.319", "145.972"]
    assert turns[0].hi is True


def test_queue_response_exposes_prototype_core_fields_as_camel_case() -> None:
    customer = Customer(
        id=uuid.uuid4(),
        org_id=uuid.uuid4(),
        first_name="Anna",
        last_name="Kowalska",
        primary_phone_e164="+48502334110",
    )
    customer.vehicles = [
        Vehicle(
            id=uuid.uuid4(),
            org_id=customer.org_id,
            customer_id=customer.id,
            registration_plate="WA 5829K",
            make="Audi",
            model="A4 Avant",
            year=2021,
        )
    ]
    queue_item = DashboardQueue(
        id=uuid.uuid4(),
        org_id=customer.org_id,
        customer_id=customer.id,
        customer=customer,
        source_type="call",
        source_id=uuid.uuid4(),
        status="open",
        priority="urgent",
        department="Service",
        reason="Complaint",
        summary="Customer is angry about no callback.",
        tags=["review-risk"],
        sentiment="neg",
        opened_at=datetime.now(UTC),
        queue_metadata={
            "postprocessing": {
                "ai_bullets": ["Customer needs callback."],
                "recommended_action": "Call the customer immediately.",
            }
        },
    )

    payload = _queue_item_response(queue_item).model_dump(by_alias=True)

    assert payload["urgent"] is True
    assert payload["aiBullets"] == ["Customer needs callback."]
    assert payload["recommendedAction"] == "Call the customer immediately."
    assert payload["customer"]["displayName"] == "Anna Kowalska"
    assert payload["vehicle"]["plate"] == "WA 5829K"


class FakeDashboardQueueRepo:
    def __init__(self) -> None:
        self.created: DashboardQueue | None = None

    async def get_by_source(
        self, *, source_type: str, source_id: uuid.UUID
    ) -> DashboardQueue | None:
        return None

    async def create_for_call(self, **kwargs: object) -> DashboardQueue:
        self.created = DashboardQueue(
            id=uuid.uuid4(),
            org_id=kwargs["org_id"],
            customer_id=kwargs["customer_id"],
            source_type="call",
            source_id=kwargs["call_id"],
            status="open",
            priority=kwargs["priority"],
            department=kwargs["department"],
            reason=kwargs["reason"],
            summary=kwargs["summary"],
            tags=kwargs["tags"],
            sentiment=kwargs["sentiment"],
            queue_metadata=kwargs["queue_metadata"],
        )
        return self.created


@pytest.mark.asyncio
async def test_retell_ensure_dashboard_queue_skips_autonomous_calls() -> None:
    service = RetellService(db=SimpleNamespace(), settings=get_settings())
    fake_repo = FakeDashboardQueueRepo()
    service.dashboard_queue = fake_repo  # type: ignore[assignment]
    call = _call()
    extraction = QueueExtraction(
        needs_human=False,
        reason="Booking request",
        department="Service",
        priority="normal",
        sentiment="pos",
        summary="Booked an oil service.",
    )

    queue_item = await service._ensure_dashboard_queue(
        call=call,
        customer=None,
        event_type="call_ended",
        extraction=extraction,
    )

    assert queue_item is None
    assert fake_repo.created is None
    assert call.dashboard_queue_id is None


@pytest.mark.asyncio
async def test_retell_ensure_dashboard_queue_creates_human_needed_item() -> None:
    service = RetellService(db=SimpleNamespace(), settings=get_settings())
    fake_repo = FakeDashboardQueueRepo()
    service.dashboard_queue = fake_repo  # type: ignore[assignment]
    call = _call()
    extraction = QueueExtraction(
        needs_human=True,
        reason="Complaint",
        department="Service",
        priority="urgent",
        sentiment="neg",
        summary="Customer is angry about no callback.",
        signals=["review-risk"],
        ai_bullets=["Customer needs callback."],
        recommended_action="Call the customer immediately.",
    )

    queue_item = await service._ensure_dashboard_queue(
        call=call,
        customer=None,
        event_type="call_ended",
        extraction=extraction,
    )

    assert queue_item is fake_repo.created
    assert queue_item is not None
    assert call.dashboard_queue_id == queue_item.id
    assert queue_item.priority == "urgent"
    assert queue_item.tags == ["review-risk"]
    assert queue_item.queue_metadata["postprocessing"]["needs_human"] is True


def _call() -> Call:
    return Call(
        id=uuid.uuid4(),
        org_id=uuid.uuid4(),
        customer_id=None,
        retell_call_id="retell-call-1",
        from_number_e164="+48500111222",
        to_number_e164="+48221234567",
    )
