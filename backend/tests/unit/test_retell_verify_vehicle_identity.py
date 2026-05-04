import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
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


def _post_verify_vehicle(payload: dict[str, Any]) -> Any:
    body = json.dumps(payload, separators=(",", ":")).encode()
    response = _client().post(
        "/retell/functions/verify-vehicle-identity",
        content=body,
        headers=_signed_headers(body),
    )
    return response


def test_verify_vehicle_identity_matches_registration_plate() -> None:
    response = _post_verify_vehicle(
        {
            "customer_phone": "+48500100100",
            "registration_plate": "WA 12345",
        }
    )

    assert response.status_code == 200
    assert response.json() == {
        "verified": True,
        "message": "Verified Volkswagen Golf, registration WA12345, for Anna Kowalska.",
        "confidence": 1.0,
        "customer": {
            "id": "demo-customer-001",
            "full_name": "Anna Kowalska",
            "first_name": "Anna",
            "phone": "+48500100100",
            "sms_consent": True,
        },
        "vehicle": {
            "registration_plate": "WA12345",
            "vin": "WVWZZZ1KZ6W000001",
            "make": "Volkswagen",
            "model": "Golf",
            "year": 2021,
            "last_service_date": "2026-03-12",
            "next_service_due_date": "2026-09-12",
        },
    }


def test_verify_vehicle_identity_matches_vin() -> None:
    response = _post_verify_vehicle(
        {
            "customer_phone": "+48500200200",
            "vin": "tmb jj7ne4m0123456",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["verified"] is True
    assert body["customer"]["full_name"] == "Piotr Nowak"
    assert body["vehicle"]["registration_plate"] == "KR98765"


def test_verify_vehicle_identity_returns_failed_verification() -> None:
    response = _post_verify_vehicle(
        {
            "customer_phone": "+48500999999",
            "registration_plate": "XX00000",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["verified"] is False
    assert body["confidence"] == 0.0
    assert body["customer"] is None
    assert body["vehicle"] is None
    assert "could not be verified" in body["message"]


def test_verify_vehicle_identity_rejects_invalid_signature() -> None:
    body = b'{"customer_phone":"+48500100100","registration_plate":"WA12345"}'
    response = _client().post(
        "/retell/functions/verify-vehicle-identity",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Retell-Signature": "v=1700000000000,d=bad",
        },
    )

    assert response.status_code == 401


def test_verify_vehicle_identity_rejects_missing_vehicle_identifier() -> None:
    response = _post_verify_vehicle({"customer_phone": "+48500100100"})

    assert response.status_code == 422
