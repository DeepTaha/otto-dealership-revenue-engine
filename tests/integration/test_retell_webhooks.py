import hashlib
import hmac
import json
import time
from datetime import date

from sqlalchemy import select

from src.models import Call, Customer, DashboardQueue, OrganisationPhoneNumber, User, Vehicle
from src.repos.dashboard_queue import DashboardQueueRepo


RETELL_KEY = "test-retell-key"


def signed_json(payload: dict) -> tuple[str, str]:
    body = json.dumps(payload, separators=(",", ":")).encode()
    timestamp = int(time.time() * 1000)
    digest = hmac.new(RETELL_KEY.encode(), body + str(timestamp).encode(), hashlib.sha256)
    return body.decode(), f"v={timestamp},d={digest.hexdigest()}"


async def seed_retell_profile(db, seed, *, caller_phone: str = "+48600111222"):
    seeded = await seed(
        db,
        users=[{"auth0_sub": "auth0|admin", "email": "admin@x.io", "display_name": "Admin"}],
        orgs=[{"slug": "dealer-x", "name": "Dealer X", "created_by_sub": "auth0|admin"}],
    )
    org = seeded["orgs"]["dealer-x"]
    db.add(
        OrganisationPhoneNumber(
            org_id=org.id,
            phone_number_e164="+48123456789",
            label="Main Retell line",
            retell_agent_id="agent_123",
        )
    )
    customer = Customer(
        org_id=org.id,
        first_name="Anna",
        last_name="Kowalska",
        date_of_birth=date(1985, 6, 1),
        primary_phone_e164=caller_phone,
        email="anna@example.com",
    )
    db.add(customer)
    await db.flush()
    db.add(
        Vehicle(
            org_id=org.id,
            customer_id=customer.id,
            registration_plate="WA12345",
            vin="WVWZZZ1KZAW000001",
            make="Volkswagen",
            model="Golf",
            year=2020,
            last_service_at=date(2025, 1, 15),
            next_service_due_at=date(2026, 1, 15),
        )
    )
    await db.commit()
    return org, customer


async def test_retell_inbound_returns_known_customer_dynamic_variables(client, db, seed):
    org, customer = await seed_retell_profile(db, seed)
    body, signature = signed_json(
        {
            "event": "call_inbound",
            "call_inbound": {
                "from_number": "+48600111222",
                "to_number": "+48123456789",
                "agent_id": "agent_123",
                "agent_version": 4,
            },
        }
    )

    response = await client.post(
        "/voice/retell/inbound",
        content=body,
        headers={"X-Retell-Signature": signature, "Content-Type": "application/json"},
    )

    assert response.status_code == 200, response.text
    call_inbound = response.json()["call_inbound"]
    assert call_inbound["dynamic_variables"] == {
        "customer_status": "known",
        "customer_first_name": "Anna",
        "customer_full_name": "Anna Kowalska",
        "primary_vehicle_registration": "WA12345",
        "primary_vehicle_make": "Volkswagen",
        "primary_vehicle_model": "Golf",
        "last_service_date": "2025-01-15",
        "next_service_due_date": "2026-01-15",
    }
    assert call_inbound["metadata"] == {
        "org_id": str(org.id),
        "customer_id": str(customer.id),
        "profile_match_status": "matched",
    }

    call = await db.scalar(
        select(Call).where(
            Call.event_type == "call_inbound",
            Call.from_number_e164 == "+48600111222",
        )
    )
    assert call is not None
    assert call.customer_id == customer.id
    assert call.dynamic_variables_snapshot["customer_status"] == "known"
    assert call.dashboard_queue_id is not None

    queue_item = await db.get(DashboardQueue, call.dashboard_queue_id)
    assert queue_item is not None
    assert queue_item.source_type == "call"
    assert queue_item.source_id == call.id
    assert queue_item.status == "open"


async def test_retell_inbound_returns_new_customer_fallback(client, db, seed):
    await seed_retell_profile(db, seed)
    body, signature = signed_json(
        {
            "event": "call_inbound",
            "call_inbound": {
                "from_number": "+48999888777",
                "to_number": "+48123456789",
            },
        }
    )

    response = await client.post(
        "/voice/retell/inbound",
        content=body,
        headers={"X-Retell-Signature": signature, "Content-Type": "application/json"},
    )

    assert response.status_code == 200, response.text
    dynamic_variables = response.json()["call_inbound"]["dynamic_variables"]
    assert dynamic_variables["customer_status"] == "new"
    assert dynamic_variables["customer_first_name"] == ""
    assert dynamic_variables["primary_vehicle_registration"] == ""


async def test_retell_customer_context_returns_nullable_unknown_fields(client, db, seed):
    await seed_retell_profile(db, seed)
    body, signature = signed_json(
        {
            "call": {"from_number": "+48999888777", "to_number": "+48123456789"},
            "args": {},
        }
    )

    response = await client.post(
        "/voice/retell/functions/customer-context",
        content=body,
        headers={"X-Retell-Signature": signature, "Content-Type": "application/json"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["customer_status"] == "new"
    assert response.json()["name"] is None
    assert response.json()["dob"] is None
    assert response.json()["vehicle"]["registration_plate"] is None


async def test_retell_events_store_call_transcript_audio_and_queue_link(client, db, seed):
    _, customer = await seed_retell_profile(db, seed)
    body, signature = signed_json(
        {
            "event": "call_analyzed",
            "call": {
                "call_id": "call_event",
                "from_number": "+48600111222",
                "to_number": "+48123456789",
                "call_status": "ended",
                "agent_id": "agent_123",
                "start_timestamp": 1760000000000,
                "end_timestamp": 1760000060000,
                "disconnection_reason": "user_hangup",
                "dynamic_variables": {"customer_status": "known"},
                "call_analysis": {
                    "call_summary": "Urgent customer asked about service booking.",
                    "user_sentiment": "negative",
                    "custom_analysis_data": {"tags": ["urgent", "service"]},
                },
                "transcript": "Customer: I need urgent service.\nAI: I will flag this.",
                "recording_url": "https://retell.example/recording.wav",
            },
        }
    )

    response = await client.post(
        "/voice/retell/events",
        content=body,
        headers={"X-Retell-Signature": signature, "Content-Type": "application/json"},
    )

    assert response.status_code == 204, response.text
    call = await db.scalar(select(Call).where(Call.retell_call_id == "call_event"))
    assert call is not None
    assert call.customer_id == customer.id
    assert call.call_status == "ended"
    assert call.analysis_summary == "Urgent customer asked about service booking."
    assert call.transcript_text == "Customer: I need urgent service.\nAI: I will flag this."
    assert call.recording_url_external == "https://retell.example/recording.wav"
    assert call.audio_s3_key is None
    assert call.audio_s3_url is None
    assert call.audio_storage_status == "external_only"
    assert call.dashboard_queue_id is not None

    queue_item = await db.get(DashboardQueue, call.dashboard_queue_id)
    assert queue_item is not None
    assert queue_item.customer_id == customer.id
    assert queue_item.priority == "urgent"
    assert queue_item.summary == "Urgent customer asked about service booking."
    assert queue_item.tags == ["urgent", "service"]
    assert queue_item.sentiment == "negative"


async def test_retell_inbound_rejects_invalid_signature(client, db, seed):
    await seed_retell_profile(db, seed)
    body, _ = signed_json(
        {
            "event": "call_inbound",
            "call_inbound": {"from_number": "+48600111222", "to_number": "+48123456789"},
        }
    )

    response = await client.post(
        "/voice/retell/inbound",
        content=body,
        headers={"X-Retell-Signature": f"v={int(time.time() * 1000)},d=bad"},
    )

    assert response.status_code == 401


async def test_dashboard_queue_item_can_be_assigned_resolved_and_ignored(client, db, seed):
    await seed_retell_profile(db, seed)
    body, signature = signed_json(
        {
            "event": "call_inbound",
            "call_inbound": {
                "from_number": "+48600111222",
                "to_number": "+48123456789",
            },
        }
    )

    response = await client.post(
        "/voice/retell/inbound",
        content=body,
        headers={"X-Retell-Signature": signature, "Content-Type": "application/json"},
    )

    assert response.status_code == 200, response.text
    call = await db.scalar(
        select(Call).where(
            Call.event_type == "call_inbound",
            Call.from_number_e164 == "+48600111222",
        )
    )
    assert call is not None
    queue_item = await db.get(DashboardQueue, call.dashboard_queue_id)
    assert queue_item is not None

    assignee = User(
        auth0_sub="auth0|advisor",
        email="advisor@x.io",
        display_name="Advisor",
    )
    db.add(assignee)
    await db.flush()

    queue_repo = DashboardQueueRepo(db)
    await queue_repo.assign(queue_item, assignee.id)
    assert queue_item.assigned_to_user_id == assignee.id
    assert queue_item.assigned_at is not None

    await queue_repo.mark_resolved(queue_item)
    assert queue_item.status == "resolved"
    assert queue_item.resolved_at is not None

    await queue_repo.mark_ignored(queue_item)
    assert queue_item.status == "ignored"
    assert queue_item.ignored_at is not None
