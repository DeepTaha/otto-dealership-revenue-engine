import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from src.services import retell as retell_service
from src.voice.retell import router


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _signed_headers(body: bytes, *, api_key: str = "test-retell-key") -> dict[str, str]:
    timestamp = int(time.time())
    digest = hmac.new(api_key.encode(), body + str(timestamp).encode(), hashlib.sha256).hexdigest()
    return {
        "Content-Type": "application/json",
        "X-Retell-Signature": f"v={timestamp},d={digest}",
    }


def _post_book(payload: dict[str, Any]) -> Any:
    body = json.dumps(payload, separators=(",", ":")).encode()
    return _client().post(
        "/retell/functions/book-service-appointment",
        content=body,
        headers=_signed_headers(body),
    )


def setup_function() -> None:
    retell_service.DEMO_BOOKED_APPOINTMENTS.clear()
    retell_service.DEMO_BOOKED_SLOT_IDS.clear()


def test_book_service_appointment_creates_in_memory_booking() -> None:
    response = _post_book(
        {
            "slot_id": "demo-slot-001",
            "vehicle_vin": "WVWZZZ1KZ6W000001",
            "customer_id": "demo-customer-001",
            "sms_consent": True,
            "notes": "Oil service requested.",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["booked"] is True
    assert body["appointment"]["appointment_id"] == "demo-appointment-001"
    assert body["appointment"]["slot_id"] == "demo-slot-001"
    assert body["appointment"]["department"] == "service"
    assert body["appointment"]["vehicle_vin"] == "WVWZZZ1KZ6W000001"
    assert body["appointment"]["customer_id"] == "demo-customer-001"
    assert "demo-appointment-001" in retell_service.DEMO_BOOKED_APPOINTMENTS


def test_book_service_appointment_rejects_duplicate_slot() -> None:
    payload = {
        "slot_id": "demo-slot-002",
        "vehicle_vin": "TMBJJ7NE4M0123456",
        "customer_id": "demo-customer-002",
    }
    first_response = _post_book(payload)
    second_response = _post_book(payload)

    assert first_response.status_code == 200
    assert first_response.json()["booked"] is True
    assert second_response.status_code == 200
    assert second_response.json() == {
        "booked": False,
        "message": "Selected slot has already been booked. Search for another slot.",
        "appointment": None,
    }


def test_book_service_appointment_rejects_unavailable_seed_slot() -> None:
    response = _post_book(
        {
            "slot_id": "demo-slot-007",
            "vehicle_vin": "TMBJJ7NE4M0123456",
            "customer_id": "demo-customer-002",
        }
    )

    assert response.status_code == 200
    assert response.json() == {
        "booked": False,
        "message": "Selected slot is no longer available. Search for another slot.",
        "appointment": None,
    }


def test_book_service_appointment_rejects_unknown_slot() -> None:
    response = _post_book(
        {
            "slot_id": "missing-slot",
            "vehicle_vin": "TMBJJ7NE4M0123456",
            "customer_id": "demo-customer-002",
        }
    )

    assert response.status_code == 200
    assert response.json() == {
        "booked": False,
        "message": "Selected slot was not found. Ask the caller to choose another slot.",
        "appointment": None,
    }


def test_book_service_appointment_rejects_missing_required_fields() -> None:
    response = _post_book(
        {
            "slot_id": "demo-slot-001",
            "customer_id": "demo-customer-001",
        }
    )

    assert response.status_code == 422


def test_book_service_appointment_rejects_invalid_signature() -> None:
    body = (
        b'{"slot_id":"demo-slot-001","vehicle_vin":"WVWZZZ1KZ6W000001",'
        b'"customer_id":"demo-customer-001"}'
    )
    response = _client().post(
        "/retell/functions/book-service-appointment",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Retell-Signature": "v=1700000000000,d=bad",
        },
    )

    assert response.status_code == 401
