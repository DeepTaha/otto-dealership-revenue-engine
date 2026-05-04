import hashlib
import hmac

import pytest
from src.services.retell import RetellSignatureError, verify_retell_signature


def _signature(body: bytes, *, timestamp: int, api_key: str) -> str:
    payload = body + str(timestamp).encode()
    digest = hmac.new(api_key.encode(), payload, hashlib.sha256).hexdigest()
    return f"v={timestamp},d={digest}"


def test_verify_retell_signature_accepts_valid_signed_payload() -> None:
    body = b'{"event":"call_inbound"}'
    verify_retell_signature(
        body=body,
        signature_header=_signature(body, timestamp=1_700_000_000_000, api_key="secret"),
        api_key="secret",
        tolerance_seconds=300,
        now=1_700_000_120,
    )


def test_verify_retell_signature_rejects_invalid_signature() -> None:
    with pytest.raises(RetellSignatureError, match="Invalid Retell signature"):
        verify_retell_signature(
            body=b'{"event":"call_inbound"}',
            signature_header="v=1700000000000,d=bad",
            api_key="secret",
            tolerance_seconds=300,
            now=1_700_000_000,
        )


def test_verify_retell_signature_rejects_expired_signature() -> None:
    body = b'{"event":"call_inbound"}'
    with pytest.raises(RetellSignatureError, match="outside tolerance"):
        verify_retell_signature(
            body=body,
            signature_header=_signature(body, timestamp=1_700_000_000_000, api_key="secret"),
            api_key="secret",
            tolerance_seconds=300,
            now=1_700_001_000,
        )
