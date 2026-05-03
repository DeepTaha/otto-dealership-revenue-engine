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


def _post_search_slots(payload: dict[str, Any]) -> Any:
    body = json.dumps(payload, separators=(",", ":")).encode()
    return _client().post(
        "/retell/functions/search-service-slots",
        content=body,
        headers=_signed_headers(body),
    )


def test_search_service_slots_returns_available_matches() -> None:
    response = _post_search_slots(
        {
            "start_date": "2026-05-05",
            "end_date": "2026-05-06",
            "department": "repair",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["message"] == "Found 1 available demo slot(s). Offer at most two to the caller."
    assert [slot["slot_id"] for slot in body["slots"]] == ["demo-slot-002"]
    assert body["slots"][0]["department"] == "repair"


def test_search_service_slots_defaults_to_service_department() -> None:
    response = _post_search_slots(
        {
            "start_date": "2026-05-05",
            "end_date": "2026-05-06",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert [slot["slot_id"] for slot in body["slots"]] == ["demo-slot-001", "demo-slot-003"]
    assert all(slot["department"] == "service" for slot in body["slots"])


def test_search_service_slots_returns_later_date_matches() -> None:
    response = _post_search_slots(
        {
            "start_date": "2026-05-11",
            "end_date": "2026-05-13",
            "department": "sales",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert [slot["slot_id"] for slot in body["slots"]] == ["demo-slot-012"]


def test_search_service_slots_returns_bodywork_department_matches() -> None:
    response = _post_search_slots(
        {
            "start_date": "2026-05-06",
            "end_date": "2026-05-06",
            "department": "bodywork",
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert [slot["slot_id"] for slot in body["slots"]] == ["demo-slot-004"]


def test_search_service_slots_rejects_missing_date_range() -> None:
    response = _post_search_slots(
        {
            "department": "service",
        }
    )

    assert response.status_code == 422


def test_search_service_slots_rejects_invalid_signature() -> None:
    body = b'{"start_date":"2026-05-05","end_date":"2026-05-06","department":"service"}'
    response = _client().post(
        "/retell/functions/search-service-slots",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Retell-Signature": "v=1700000000000,d=bad",
        },
    )

    assert response.status_code == 401
