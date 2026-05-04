import hashlib
import hmac
import json
import time
from pathlib import Path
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


def _post_appointment_update(payload: dict[str, Any]) -> Any:
    body = json.dumps(payload, separators=(",", ":")).encode()
    return _client().post(
        "/retell/functions/appointment-update",
        content=body,
        headers=_signed_headers(body),
    )


def setup_function() -> None:
    retell_service.DEMO_BOOKED_APPOINTMENTS.clear()
    retell_service.DEMO_BOOKED_SLOT_IDS.clear()


def test_appointment_update_returns_seeded_upcoming_appointment() -> None:
    response = _post_appointment_update(
        {
            "vehicle_vin": "WVWZZZ1KZ6W000001",
            "customer_id": "demo-customer-001",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["found"] is True
    assert body["needs_callback"] is False
    assert body["appointment"]["appointment_id"] == "demo-upcoming-001"
    assert body["appointment"]["starts_at"] == "2026-05-06T08:30:00+02:00"
    assert body["appointment"]["vehicle_vin"] == "WVWZZZ1KZ6W000001"
    assert body["appointment"]["customer_id"] == "demo-customer-001"
    assert body["appointment"]["customer_full_name"] == "Anna Kowalska"
    assert body["appointment"]["registration_plate"] == "WA12345"
    assert body["appointment"]["vehicle_make"] == "Volkswagen"
    assert body["appointment"]["vehicle_model"] == "Golf"


def test_appointment_update_returns_in_memory_booking() -> None:
    book_body = {
        "slot_id": "demo-slot-002",
        "vehicle_vin": "TMBJJ7NE4M0123456",
        "customer_id": "demo-customer-002",
        "notes": "Check engine light diagnostic.",
    }
    book_response = _client().post(
        "/retell/functions/book-service-appointment",
        content=json.dumps(book_body, separators=(",", ":")).encode(),
        headers=_signed_headers(json.dumps(book_body, separators=(",", ":")).encode()),
    )

    response = _post_appointment_update(
        {
            "vehicle_vin": "TMBJJ7NE4M0123456",
            "customer_id": "demo-customer-002",
        }
    )

    assert book_response.status_code == 200
    assert response.status_code == 200
    body = response.json()
    assert body["found"] is True
    assert body["appointment"]["appointment_id"] == "demo-appointment-001"
    assert body["appointment"]["starts_at"] == "2026-05-05T13:30:00+02:00"


def test_appointment_update_returns_callback_when_customer_does_not_match() -> None:
    response = _post_appointment_update(
        {
            "vehicle_vin": "WVWZZZ1KZ6W000001",
            "customer_id": "demo-customer-999",
        }
    )

    assert response.status_code == 200
    assert response.json() == {
        "found": False,
        "message": (
            "Vehicle or customer details did not match. Collect SMS consent and "
            "tell the caller a service advisor will call back."
        ),
        "needs_callback": True,
        "appointment": None,
    }


def test_appointment_update_returns_callback_when_no_appointment_exists() -> None:
    response = _post_appointment_update(
        {
            "vehicle_vin": "TMBJJ7NE4M0123456",
            "customer_id": "demo-customer-002",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["found"] is False
    assert body["needs_callback"] is True
    assert body["appointment"] is None
    assert "No upcoming appointment" in body["message"]


def test_appointment_update_rejects_missing_required_fields() -> None:
    response = _post_appointment_update({"vehicle_vin": "WVWZZZ1KZ6W000001"})

    assert response.status_code == 422


def test_appointment_update_rejects_invalid_signature() -> None:
    body = b'{"vehicle_vin":"WVWZZZ1KZ6W000001","customer_id":"demo-customer-001"}'
    response = _client().post(
        "/retell/functions/appointment-update",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Retell-Signature": "v=1700000000000,d=bad",
        },
    )

    assert response.status_code == 401


def test_demo_appointments_reference_known_vehicle_records() -> None:
    services_dir = Path(__file__).parents[2] / "src" / "services"
    vehicles = json.loads((services_dir / "retell_demo_vehicles.json").read_text())
    appointments = json.loads((services_dir / "retell_demo_appointments.json").read_text())
    vehicles_by_customer_and_vin = {
        (vehicle["customer_id"], vehicle["vin"]): vehicle for vehicle in vehicles
    }

    for appointment in appointments:
        vehicle = vehicles_by_customer_and_vin[
            (appointment["customer_id"], appointment["vehicle_vin"])
        ]
        assert appointment["customer_full_name"] == vehicle["full_name"]
        assert appointment["registration_plate"] == vehicle["registration_plate"]
        assert appointment["vehicle_make"] == vehicle["make"]
        assert appointment["vehicle_model"] == vehicle["model"]
