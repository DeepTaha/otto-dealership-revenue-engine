from __future__ import annotations

import hashlib
import hmac
import re
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.settings import Settings
from src.models import Call, Customer, DashboardQueue, OrganisationPhoneNumber, Vehicle
from src.repos.calls import CallRepo
from src.repos.customers import CustomerRepo
from src.repos.dashboard_queue import DashboardQueueRepo
from src.repos.organisations import OrganisationPhoneNumberRepo
from src.schemas.retell import (
    RetellCallEventCall,
    RetellCallEventWebhook,
    RetellCustomerContextResponse,
    RetellFunctionRequest,
    RetellInboundCallResponse,
    RetellInboundResponse,
    RetellVehicleContext,
)


class RetellSignatureError(Exception):
    pass


class RetellOrganisationNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class CustomerMatch:
    org_phone_number: OrganisationPhoneNumber
    customer: Customer | None
    vehicle: Vehicle | None


def normalize_phone_e164(value: str | None) -> str:
    if not value:
        return ""
    compact = re.sub(r"[\s().-]", "", value.strip())
    if compact.startswith("00"):
        compact = f"+{compact[2:]}"
    return compact


def _parse_signature_header(signature_header: str) -> tuple[str | None, list[str]]:
    timestamp: str | None = None
    signatures: list[str] = []
    for part in signature_header.split(","):
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key in {"v", "t", "timestamp"}:
            timestamp = value
        elif key in {"d", "digest"} or key.startswith("v"):
            signatures.append(value)
    if not signatures and signature_header:
        signatures.append(signature_header.strip())
    return timestamp, signatures


def verify_retell_signature(
    *,
    body: bytes,
    signature_header: str | None,
    api_key: str,
    tolerance_seconds: int,
    now: int | None = None,
) -> None:
    if not api_key:
        raise RetellSignatureError("Retell webhook API key is not configured")
    if not signature_header:
        raise RetellSignatureError("Missing X-Retell-Signature header")

    timestamp, signatures = _parse_signature_header(signature_header)
    if not signatures:
        raise RetellSignatureError("Malformed X-Retell-Signature header")

    if timestamp is not None:
        try:
            signed_at = int(timestamp)
        except ValueError as exc:
            raise RetellSignatureError("Malformed Retell signature timestamp") from exc
        current_time_ms = (now if now is not None else int(time.time())) * 1000
        signed_at_ms = signed_at if signed_at > 10_000_000_000 else signed_at * 1000
        if abs(current_time_ms - signed_at_ms) > tolerance_seconds * 1000:
            raise RetellSignatureError("Retell signature timestamp is outside tolerance")

    candidate_payloads = [body]
    if timestamp is not None:
        # Retell signs the raw request body concatenated with the timestamp string.
        candidate_payloads.insert(0, body + timestamp.encode())
        # Keep compatibility with the older local test helper shape while accepting
        # Retell's documented `v={timestamp},d={digest}` format above.
        candidate_payloads.append(f"{timestamp}.".encode() + body)

    for payload in candidate_payloads:
        expected = hmac.new(api_key.encode(), payload, hashlib.sha256).hexdigest()
        if any(hmac.compare_digest(expected, signature) for signature in signatures):
            return

    raise RetellSignatureError("Invalid Retell signature")


class RetellService:
    def __init__(self, *, db: AsyncSession, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.org_numbers = OrganisationPhoneNumberRepo(db)
        self.customers = CustomerRepo(db)
        self.calls = CallRepo(db)
        self.dashboard_queue = DashboardQueueRepo(db)

    def verify_signature(self, *, body: bytes, signature_header: str | None) -> None:
        verify_retell_signature(
            body=body,
            signature_header=signature_header,
            api_key=self.settings.RETELL_API_KEY,
            tolerance_seconds=self.settings.RETELL_SIGNATURE_TOLERANCE_SECONDS,
        )

    async def build_inbound_response(
        self,
        *,
        from_number: str,
        to_number: str,
        retell_call_id: str | None,
        direction: str | None,
        agent_id: str | None,
        agent_version: int | None,
    ) -> RetellInboundResponse:
        match = await self._match_customer(from_number=from_number, to_number=to_number)
        dynamic_variables = self._dynamic_variables(match.customer, match.vehicle)
        metadata = self._metadata(match)

        call = await self.calls.create(
            org_id=match.org_phone_number.org_id,
            customer_id=match.customer.id if match.customer else None,
            retell_call_id=retell_call_id,
            from_number_e164=normalize_phone_e164(from_number),
            to_number_e164=normalize_phone_e164(to_number),
            direction=direction or "inbound",
            call_status="registered",
            event_type="call_inbound",
            agent_id=agent_id or match.org_phone_number.retell_agent_id,
            agent_version=agent_version,
            started_at=None,
            ended_at=None,
            disconnection_reason=None,
            analysis_summary=None,
            transcript_text=None,
            transcript_json=None,
            recording_url_external=None,
            dynamic_variables_snapshot=dynamic_variables,
            call_metadata={
                "event_type": "call_inbound",
                "profile_match_status": "matched" if match.customer else "new",
            },
        )
        await self._ensure_dashboard_queue(
            call=call,
            customer=match.customer,
            event_type="call_inbound",
            summary=None,
            call_analysis=None,
        )
        await self.calls.commit()

        return RetellInboundResponse(
            call_inbound=RetellInboundCallResponse(
                dynamic_variables=dynamic_variables,
                metadata=metadata,
            )
        )

    async def process_call_event(self, payload: RetellCallEventWebhook) -> None:
        call = payload.call
        to_number = normalize_phone_e164(call.to_number)
        from_number = normalize_phone_e164(call.from_number)
        org_phone = await self.org_numbers.get_active_by_phone(to_number)
        if org_phone is None:
            raise RetellOrganisationNotFoundError("No organisation mapped to Retell to_number")

        customer = await self.customers.get_by_org_and_phone(
            org_id=org_phone.org_id,
            phone_e164=from_number,
        )
        stored_call = await self.calls.get_by_retell_call_id(call.call_id) if call.call_id else None

        analysis_summary = self._analysis_summary(call.call_analysis)
        dynamic_variables = self._string_dict(call.dynamic_variables)
        transcript_text, transcript_json = self._transcript_fields(call)
        recording_url_external = call.recording_url or call.audio_url
        call_metadata = self._call_metadata(payload)
        if stored_call is None:
            stored_call = await self.calls.create(
                org_id=org_phone.org_id,
                customer_id=customer.id if customer else None,
                retell_call_id=call.call_id,
                from_number_e164=from_number,
                to_number_e164=to_number,
                direction=call.direction,
                call_status=call.call_status,
                event_type=payload.event,
                agent_id=call.agent_id or org_phone.retell_agent_id,
                agent_version=call.agent_version,
                started_at=self._timestamp_to_datetime(call.start_timestamp),
                ended_at=self._timestamp_to_datetime(call.end_timestamp),
                disconnection_reason=call.disconnection_reason,
                analysis_summary=analysis_summary,
                transcript_text=transcript_text,
                transcript_json=transcript_json,
                recording_url_external=recording_url_external,
                dynamic_variables_snapshot=dynamic_variables,
                call_metadata=call_metadata,
            )
        else:
            stored_call.customer_id = customer.id if customer else stored_call.customer_id
            stored_call.call_status = call.call_status or stored_call.call_status
            stored_call.event_type = payload.event
            stored_call.agent_id = (
                call.agent_id or stored_call.agent_id or org_phone.retell_agent_id
            )
            stored_call.agent_version = call.agent_version or stored_call.agent_version
            started_at = self._timestamp_to_datetime(call.start_timestamp)
            ended_at = self._timestamp_to_datetime(call.end_timestamp)
            stored_call.started_at = started_at or stored_call.started_at
            stored_call.ended_at = ended_at or stored_call.ended_at
            stored_call.disconnection_reason = (
                call.disconnection_reason or stored_call.disconnection_reason
            )
            stored_call.analysis_summary = analysis_summary or stored_call.analysis_summary
            stored_call.transcript_text = transcript_text or stored_call.transcript_text
            stored_call.transcript_json = transcript_json or stored_call.transcript_json
            stored_call.recording_url_external = (
                recording_url_external or stored_call.recording_url_external
            )
            stored_call.audio_storage_status = (
                "external_only" if recording_url_external else stored_call.audio_storage_status
            )
            stored_call.dynamic_variables_snapshot = (
                dynamic_variables or stored_call.dynamic_variables_snapshot
            )
            stored_call.call_metadata = call_metadata or stored_call.call_metadata
        await self._ensure_dashboard_queue(
            call=stored_call,
            customer=customer,
            event_type=payload.event,
            summary=analysis_summary,
            call_analysis=call.call_analysis,
        )
        await self.calls.commit()

    async def customer_context(
        self,
        payload: RetellFunctionRequest,
    ) -> RetellCustomerContextResponse:
        args = payload.args or payload.arguments
        from_number = (
            args.customer_phone
            if args and args.customer_phone
            else args.from_number
            if args and args.from_number
            else payload.call.from_number
            if payload.call
            else None
        )
        to_number = (
            args.to_number
            if args and args.to_number
            else payload.call.to_number
            if payload.call
            else None
        )
        match = await self._match_customer(
            from_number=from_number or "",
            to_number=to_number or "",
        )
        return self._customer_context_response(match)

    async def _match_customer(self, *, from_number: str, to_number: str) -> CustomerMatch:
        to_number_e164 = normalize_phone_e164(to_number)
        from_number_e164 = normalize_phone_e164(from_number)
        org_phone = await self.org_numbers.get_active_by_phone(to_number_e164)
        if org_phone is None:
            raise RetellOrganisationNotFoundError("No organisation mapped to Retell to_number")
        customer = await self.customers.get_by_org_and_phone(
            org_id=org_phone.org_id,
            phone_e164=from_number_e164,
        )
        vehicle = await self.customers.get_primary_vehicle(customer.id) if customer else None
        return CustomerMatch(org_phone_number=org_phone, customer=customer, vehicle=vehicle)

    async def _ensure_dashboard_queue(
        self,
        *,
        call: Call,
        customer: Customer | None,
        event_type: str,
        summary: str | None,
        call_analysis: dict[str, Any] | None,
    ) -> DashboardQueue:
        queue_item = await self.dashboard_queue.get_by_source(source_type="call", source_id=call.id)
        priority = self._queue_priority(call_analysis=call_analysis, summary=summary)
        reason = self._queue_reason(event_type=event_type, summary=summary)
        if queue_item is None:
            queue_item = await self.dashboard_queue.create_for_call(
                org_id=call.org_id,
                customer_id=customer.id if customer else call.customer_id,
                call_id=call.id,
                priority=priority,
                department=None,
                reason=reason,
                summary=summary,
                tags=self._queue_tags(call_analysis),
                sentiment=self._queue_sentiment(call_analysis),
                queue_metadata={"event_type": event_type},
            )
        else:
            queue_item.customer_id = customer.id if customer else queue_item.customer_id
            queue_item.priority = priority if priority == "urgent" else queue_item.priority
            queue_item.reason = reason or queue_item.reason
            queue_item.summary = summary or queue_item.summary
            queue_item.tags = self._queue_tags(call_analysis) or queue_item.tags
            queue_item.sentiment = self._queue_sentiment(call_analysis) or queue_item.sentiment

        call.dashboard_queue_id = queue_item.id
        return queue_item

    def _dynamic_variables(
        self,
        customer: Customer | None,
        vehicle: Vehicle | None,
    ) -> dict[str, str]:
        if customer is None:
            return {
                "customer_status": "new",
                "customer_first_name": "",
                "customer_full_name": "",
                "primary_vehicle_registration": "",
                "primary_vehicle_make": "",
                "primary_vehicle_model": "",
                "last_service_date": "",
                "next_service_due_date": "",
            }

        return {
            "customer_status": "known",
            "customer_first_name": customer.first_name or "",
            "customer_full_name": self._customer_name(customer) or "",
            "primary_vehicle_registration": (vehicle.registration_plate or "") if vehicle else "",
            "primary_vehicle_make": (vehicle.make or "") if vehicle else "",
            "primary_vehicle_model": (vehicle.model or "") if vehicle else "",
            "last_service_date": vehicle.last_service_at.isoformat()
            if vehicle and vehicle.last_service_at
            else "",
            "next_service_due_date": vehicle.next_service_due_at.isoformat()
            if vehicle and vehicle.next_service_due_at
            else "",
        }

    def _metadata(self, match: CustomerMatch) -> dict[str, str]:
        return {
            "org_id": str(match.org_phone_number.org_id),
            "customer_id": str(match.customer.id) if match.customer else "",
            "profile_match_status": "matched" if match.customer else "new",
        }

    def _customer_context_response(self, match: CustomerMatch) -> RetellCustomerContextResponse:
        customer = match.customer
        vehicle = match.vehicle
        return RetellCustomerContextResponse(
            profile_match_status="matched" if customer else "new",
            customer_status="known" if customer else "new",
            org_id=str(match.org_phone_number.org_id),
            customer_id=str(customer.id) if customer else None,
            name=self._customer_name(customer) if customer else None,
            first_name=customer.first_name if customer else None,
            last_name=customer.last_name if customer else None,
            dob=customer.date_of_birth.isoformat() if customer and customer.date_of_birth else None,
            phone=customer.primary_phone_e164 if customer else None,
            email=customer.email if customer else None,
            vehicle=RetellVehicleContext(
                registration_plate=vehicle.registration_plate if vehicle else None,
                vin=vehicle.vin if vehicle else None,
                make=vehicle.make if vehicle else None,
                model=vehicle.model if vehicle else None,
                year=vehicle.year if vehicle else None,
                last_service_date=vehicle.last_service_at.isoformat()
                if vehicle and vehicle.last_service_at
                else None,
                next_service_due_date=vehicle.next_service_due_at.isoformat()
                if vehicle and vehicle.next_service_due_at
                else None,
            ),
        )

    @staticmethod
    def _customer_name(customer: Customer | None) -> str | None:
        if customer is None:
            return None
        name = " ".join(part for part in (customer.first_name, customer.last_name) if part)
        return name or None

    @staticmethod
    def _timestamp_to_datetime(timestamp: int | None) -> datetime | None:
        if timestamp is None:
            return None
        if timestamp > 10_000_000_000:
            timestamp = timestamp // 1000
        return datetime.fromtimestamp(timestamp, UTC)

    @staticmethod
    def _analysis_summary(call_analysis: dict[str, Any] | None) -> str | None:
        if not call_analysis:
            return None
        for key in ("call_summary", "summary", "transcript_summary"):
            value = call_analysis.get(key)
            if isinstance(value, str) and value:
                return value
        return None

    @staticmethod
    def _transcript_fields(
        call: RetellCallEventCall,
    ) -> tuple[str | None, dict[str, Any] | list[Any] | None]:
        transcript = call.transcript_object or call.transcript
        if isinstance(transcript, str):
            return transcript, None
        if isinstance(transcript, dict):
            return None, transcript
        if isinstance(transcript, list):
            return None, transcript
        return None, None

    @staticmethod
    def _call_metadata(payload: RetellCallEventWebhook) -> dict[str, Any]:
        metadata: dict[str, Any] = {"event_type": payload.event}
        if payload.call.metadata:
            metadata["retell_metadata"] = payload.call.metadata
        if payload.call.call_analysis:
            custom_analysis = payload.call.call_analysis.get("custom_analysis_data")
            if custom_analysis:
                metadata["custom_analysis_data"] = custom_analysis
        return metadata

    @staticmethod
    def _queue_priority(
        *,
        call_analysis: dict[str, Any] | None,
        summary: str | None,
    ) -> str:
        text_parts = [summary or ""]
        if call_analysis:
            text_parts.extend(str(value) for value in call_analysis.values())
        text = " ".join(text_parts).lower()
        urgent_terms = ("urgent", "complaint", "angry", "frustrated", "roadside", "callback")
        return "urgent" if any(term in text for term in urgent_terms) else "normal"

    @staticmethod
    def _queue_reason(*, event_type: str, summary: str | None) -> str:
        if summary:
            return summary[:255]
        return "Inbound call" if event_type == "call_inbound" else event_type.replace("_", " ")

    @staticmethod
    def _queue_tags(call_analysis: dict[str, Any] | None) -> list[str] | None:
        if not call_analysis:
            return None
        custom_analysis = call_analysis.get("custom_analysis_data")
        if isinstance(custom_analysis, dict):
            tags = custom_analysis.get("tags")
            if isinstance(tags, list):
                return [str(tag) for tag in tags]
        return None

    @staticmethod
    def _queue_sentiment(call_analysis: dict[str, Any] | None) -> str | None:
        if not call_analysis:
            return None
        for key in ("user_sentiment", "sentiment"):
            value = call_analysis.get(key)
            if isinstance(value, str) and value:
                return value
        return None

    @staticmethod
    def _string_dict(value: dict[str, Any] | None) -> dict[str, str] | None:
        if not value:
            return None
        return {str(key): "" if item is None else str(item) for key, item in value.items()}


def uuid_from_metadata(metadata: dict[str, Any] | None, key: str) -> uuid.UUID | None:
    if not metadata or key not in metadata:
        return None
    try:
        return uuid.UUID(str(metadata[key]))
    except ValueError:
        return None
