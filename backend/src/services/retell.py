from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from threading import Lock
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.logging import get_logger
from src.core.settings import Settings
from src.models import Call, Customer, DashboardQueue, OrganisationPhoneNumber, Vehicle
from src.repos.calls import CallRepo
from src.repos.customers import CustomerRepo
from src.repos.dashboard_queue import DashboardQueueRepo
from src.repos.organisations import OrganisationPhoneNumberRepo
from src.schemas.retell import (
    AppointmentUpdateDetails,
    AppointmentUpdateRequest,
    AppointmentUpdateResponse,
    BookedServiceAppointment,
    BookServiceAppointmentRequest,
    BookServiceAppointmentResponse,
    RetellCallEventCall,
    RetellCallEventWebhook,
    RetellInboundCallResponse,
    RetellInboundResponse,
    SearchServiceSlot,
    SearchServiceSlotsRequest,
    SearchServiceSlotsResponse,
    VerifyVehicleCustomer,
    VerifyVehicleDetails,
    VerifyVehicleIdentityRequest,
    VerifyVehicleIdentityResponse,
)
from src.services.queue_postprocessor import QueueExtraction, TranscriptQueuePostprocessor

logger = get_logger(__name__)


class RetellSignatureError(Exception):
    pass


class RetellOrganisationNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class CustomerMatch:
    org_phone_number: OrganisationPhoneNumber
    customer: Customer | None
    vehicle: Vehicle | None


@dataclass(frozen=True)
class DemoVehicleRecord:
    customer_id: str
    full_name: str
    first_name: str
    phone: str
    sms_consent: bool
    registration_plate: str
    vin: str
    make: str
    model: str
    year: int
    last_service_date: str | None
    next_service_due_date: str | None


@dataclass(frozen=True)
class DemoServiceSlotRecord:
    slot_id: str
    starts_at: str
    ends_at: str
    department: str
    advisor_name: str
    location: str
    available: bool


@dataclass
class DemoBookedAppointmentRecord:
    appointment_id: str
    status: str
    slot_id: str
    starts_at: str
    ends_at: str
    department: str
    advisor_name: str
    location: str
    vehicle_vin: str
    customer_id: str
    sms_consent: bool | None
    notes: str | None


@dataclass(frozen=True)
class DemoUpcomingAppointmentRecord:
    appointment_id: str
    status: str
    starts_at: str
    ends_at: str
    department: str
    advisor_name: str
    location: str
    customer_id: str
    customer_full_name: str
    vehicle_vin: str
    registration_plate: str
    vehicle_make: str
    vehicle_model: str
    reason: str | None


DEMO_VEHICLE_DATA_PATH = Path(__file__).with_name("retell_demo_vehicles.json")
DEMO_SLOT_DATA_PATH = Path(__file__).with_name("retell_demo_slots.json")
DEMO_APPOINTMENT_DATA_PATH = Path(__file__).with_name("retell_demo_appointments.json")


def _load_demo_vehicle_records(
    path: Path = DEMO_VEHICLE_DATA_PATH,
) -> tuple[DemoVehicleRecord, ...]:
    raw_records: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw_records, list):
        raise ValueError("Retell demo vehicle data must be a JSON array")

    records: list[DemoVehicleRecord] = []
    for raw_record in raw_records:
        if not isinstance(raw_record, Mapping):
            raise ValueError("Each Retell demo vehicle record must be a JSON object")
        records.append(
            DemoVehicleRecord(
                customer_id=_required_str(raw_record, "customer_id"),
                full_name=_required_str(raw_record, "full_name"),
                first_name=_required_str(raw_record, "first_name"),
                phone=_required_str(raw_record, "phone"),
                sms_consent=_required_bool(raw_record, "sms_consent"),
                registration_plate=_required_str(raw_record, "registration_plate"),
                vin=_required_str(raw_record, "vin"),
                make=_required_str(raw_record, "make"),
                model=_required_str(raw_record, "model"),
                year=_required_int(raw_record, "year"),
                last_service_date=_optional_str(raw_record, "last_service_date"),
                next_service_due_date=_optional_str(raw_record, "next_service_due_date"),
            )
        )
    return tuple(records)


def _load_demo_service_slot_records(
    path: Path = DEMO_SLOT_DATA_PATH,
) -> tuple[DemoServiceSlotRecord, ...]:
    raw_records: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw_records, list):
        raise ValueError("Retell demo slot data must be a JSON array")

    records: list[DemoServiceSlotRecord] = []
    for raw_record in raw_records:
        if not isinstance(raw_record, Mapping):
            raise ValueError("Each Retell demo slot record must be a JSON object")
        records.append(
            DemoServiceSlotRecord(
                slot_id=_required_str(raw_record, "slot_id"),
                starts_at=_required_str(raw_record, "starts_at"),
                ends_at=_required_str(raw_record, "ends_at"),
                department=_required_str(raw_record, "department"),
                advisor_name=_required_str(raw_record, "advisor_name"),
                location=_required_str(raw_record, "location"),
                available=_required_bool(raw_record, "available"),
            )
        )
    return tuple(records)


def _load_demo_upcoming_appointment_records(
    path: Path = DEMO_APPOINTMENT_DATA_PATH,
) -> tuple[DemoUpcomingAppointmentRecord, ...]:
    raw_records: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw_records, list):
        raise ValueError("Retell demo appointment data must be a JSON array")

    records: list[DemoUpcomingAppointmentRecord] = []
    for raw_record in raw_records:
        if not isinstance(raw_record, Mapping):
            raise ValueError("Each Retell demo appointment record must be a JSON object")
        records.append(
            DemoUpcomingAppointmentRecord(
                appointment_id=_required_str(raw_record, "appointment_id"),
                status=_required_str(raw_record, "status"),
                starts_at=_required_str(raw_record, "starts_at"),
                ends_at=_required_str(raw_record, "ends_at"),
                department=_required_str(raw_record, "department"),
                advisor_name=_required_str(raw_record, "advisor_name"),
                location=_required_str(raw_record, "location"),
                customer_id=_required_str(raw_record, "customer_id"),
                customer_full_name=_required_str(raw_record, "customer_full_name"),
                vehicle_vin=_required_str(raw_record, "vehicle_vin"),
                registration_plate=_required_str(raw_record, "registration_plate"),
                vehicle_make=_required_str(raw_record, "vehicle_make"),
                vehicle_model=_required_str(raw_record, "vehicle_model"),
                reason=_optional_str(raw_record, "reason"),
            )
        )
    return tuple(records)


def _required_str(record: Mapping[object, object], key: str) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Retell demo vehicle field {key!r} must be a non-empty string")
    return value


def _optional_str(record: Mapping[object, object], key: str) -> str | None:
    value = record.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"Retell demo vehicle field {key!r} must be a string or null")
    return value


def _required_bool(record: Mapping[object, object], key: str) -> bool:
    value = record.get(key)
    if not isinstance(value, bool):
        raise ValueError(f"Retell demo vehicle field {key!r} must be a boolean")
    return value


def _required_int(record: Mapping[object, object], key: str) -> int:
    value = record.get(key)
    if not isinstance(value, int):
        raise ValueError(f"Retell demo vehicle field {key!r} must be an integer")
    return value


DEMO_VEHICLE_RECORDS = _load_demo_vehicle_records()
DEMO_SERVICE_SLOT_RECORDS = _load_demo_service_slot_records()
DEMO_UPCOMING_APPOINTMENT_RECORDS = _load_demo_upcoming_appointment_records()
DEMO_BOOKED_APPOINTMENTS: dict[str, DemoBookedAppointmentRecord] = {}
DEMO_BOOKED_SLOT_IDS: set[str] = set()
DEMO_APPOINTMENT_LOCK = Lock()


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
        self.queue_postprocessor = TranscriptQueuePostprocessor()

    def verify_signature(self, *, body: bytes, signature_header: str | None) -> None:
        verify_retell_signature(
            body=body,
            signature_header=signature_header,
            api_key=self.settings.RETELL_API_KEY,
            tolerance_seconds=self.settings.RETELL_SIGNATURE_TOLERANCE_SECONDS,
        )

    def verify_vehicle_identity(
        self,
        payload: VerifyVehicleIdentityRequest,
    ) -> VerifyVehicleIdentityResponse:
        record = self._demo_vehicle_match(payload)
        if record is None:
            logger.info(
                "Retell demo vehicle verification failed registration_present=%s vin_suffix=%s",
                bool(payload.registration_plate),
                _identifier_suffix(payload.vin),
            )
            return VerifyVehicleIdentityResponse(
                verified=False,
                confidence=0.0,
                message=(
                    "Vehicle could not be verified. Ask the caller to repeat or spell the "
                    "registration or VIN once more, then take callback details if it still fails."
                ),
            )

        logger.info(
            "Retell demo vehicle verified customer_id=%s vin_suffix=%s",
            record.customer_id,
            _identifier_suffix(record.vin),
        )
        return VerifyVehicleIdentityResponse(
            verified=True,
            confidence=1.0,
            message=(
                f"Verified {record.make} {record.model}, registration "
                f"{record.registration_plate}, for {record.full_name}."
            ),
            customer=VerifyVehicleCustomer(
                id=record.customer_id,
                full_name=record.full_name,
                first_name=record.first_name,
                phone=record.phone,
                sms_consent=record.sms_consent,
            ),
            vehicle=VerifyVehicleDetails(
                registration_plate=record.registration_plate,
                vin=record.vin,
                make=record.make,
                model=record.model,
                year=record.year,
                last_service_date=record.last_service_date,
                next_service_due_date=record.next_service_due_date,
            ),
        )

    def search_service_slots(
        self,
        payload: SearchServiceSlotsRequest,
    ) -> SearchServiceSlotsResponse:
        matches = self._demo_service_slot_matches(payload)
        if not matches:
            logger.info(
                "Retell demo slot search returned no matches start_date=%s end_date=%s "
                "department=%s",
                payload.start_date,
                payload.end_date,
                payload.department,
            )
            return SearchServiceSlotsResponse(
                available=False,
                message=(
                    "No matching demo slots are available. Offer to take preferred times "
                    "and hand off to a service advisor."
                ),
                slots=[],
            )

        logger.info(
            "Retell demo slot search matched count=%d start_date=%s end_date=%s department=%s "
            "slot_ids=%s",
            len(matches),
            payload.start_date,
            payload.end_date,
            payload.department,
            ",".join(record.slot_id for record in matches),
        )
        return SearchServiceSlotsResponse(
            available=True,
            message=(
                f"Found {len(matches)} available demo slot(s). " "Offer at most two to the caller."
            ),
            slots=[
                SearchServiceSlot(
                    slot_id=record.slot_id,
                    starts_at=record.starts_at,
                    ends_at=record.ends_at,
                    department=record.department,
                    advisor_name=record.advisor_name,
                    location=record.location,
                )
                for record in matches
            ],
        )

    def book_service_appointment(
        self,
        payload: BookServiceAppointmentRequest,
    ) -> BookServiceAppointmentResponse:
        slot = self._demo_service_slot_by_id(payload.slot_id)
        if slot is None:
            logger.info(
                "Retell demo booking failed reason=unknown_slot slot_id=%s customer_id=%s "
                "vin_suffix=%s",
                payload.slot_id,
                payload.customer_id,
                _identifier_suffix(payload.vehicle_vin),
            )
            return BookServiceAppointmentResponse(
                booked=False,
                message="Selected slot was not found. Ask the caller to choose another slot.",
            )
        if not slot.available:
            logger.info(
                "Retell demo booking failed reason=unavailable_slot slot_id=%s customer_id=%s "
                "vin_suffix=%s",
                payload.slot_id,
                payload.customer_id,
                _identifier_suffix(payload.vehicle_vin),
            )
            return BookServiceAppointmentResponse(
                booked=False,
                message="Selected slot is no longer available. Search for another slot.",
            )

        with DEMO_APPOINTMENT_LOCK:
            if slot.slot_id in DEMO_BOOKED_SLOT_IDS:
                logger.info(
                    "Retell demo booking failed reason=slot_already_booked slot_id=%s "
                    "customer_id=%s vin_suffix=%s",
                    payload.slot_id,
                    payload.customer_id,
                    _identifier_suffix(payload.vehicle_vin),
                )
                return BookServiceAppointmentResponse(
                    booked=False,
                    message="Selected slot has already been booked. Search for another slot.",
                )

            appointment_id = f"demo-appointment-{len(DEMO_BOOKED_APPOINTMENTS) + 1:03d}"
            appointment = DemoBookedAppointmentRecord(
                appointment_id=appointment_id,
                status="booked",
                slot_id=slot.slot_id,
                starts_at=slot.starts_at,
                ends_at=slot.ends_at,
                department=slot.department,
                advisor_name=slot.advisor_name,
                location=slot.location,
                vehicle_vin=payload.vehicle_vin,
                customer_id=payload.customer_id,
                sms_consent=payload.sms_consent,
                notes=payload.notes,
            )
            DEMO_BOOKED_APPOINTMENTS[appointment_id] = appointment
            DEMO_BOOKED_SLOT_IDS.add(slot.slot_id)

        logger.info(
            "Retell demo appointment booked appointment_id=%s slot_id=%s customer_id=%s "
            "vin_suffix=%s",
            appointment.appointment_id,
            appointment.slot_id,
            appointment.customer_id,
            _identifier_suffix(appointment.vehicle_vin),
        )
        return BookServiceAppointmentResponse(
            booked=True,
            message=(
                f"Appointment {appointment.appointment_id} booked for " f"{appointment.starts_at}."
            ),
            appointment=_booked_appointment_response(appointment),
        )

    def appointment_update(
        self,
        payload: AppointmentUpdateRequest,
    ) -> AppointmentUpdateResponse:
        vehicle = self._demo_vehicle_by_vin(payload.vehicle_vin)
        if vehicle is None or vehicle.customer_id != payload.customer_id:
            logger.info(
                "Retell demo appointment lookup failed reason=vehicle_customer_mismatch "
                "customer_id=%s vin_suffix=%s",
                payload.customer_id,
                _identifier_suffix(payload.vehicle_vin),
            )
            return AppointmentUpdateResponse(
                found=False,
                needs_callback=True,
                message=(
                    "Vehicle or customer details did not match. Collect SMS consent and "
                    "tell the caller a service advisor will call back."
                ),
            )

        appointment = self._next_demo_appointment(
            vehicle_vin=payload.vehicle_vin,
            customer_id=payload.customer_id,
        )
        if appointment is None:
            logger.info(
                "Retell demo appointment lookup found no upcoming appointment customer_id=%s "
                "vin_suffix=%s",
                payload.customer_id,
                _identifier_suffix(payload.vehicle_vin),
            )
            return AppointmentUpdateResponse(
                found=False,
                needs_callback=True,
                message=(
                    "No upcoming appointment was found for this verified vehicle. Collect "
                    "SMS consent and tell the caller a service advisor will call back."
                ),
            )

        logger.info(
            "Retell demo appointment lookup matched appointment_id=%s customer_id=%s "
            "vin_suffix=%s",
            appointment.appointment_id,
            appointment.customer_id,
            _identifier_suffix(appointment.vehicle_vin),
        )
        return AppointmentUpdateResponse(
            found=True,
            needs_callback=False,
            message=f"Upcoming appointment found for {appointment.starts_at}.",
            appointment=appointment,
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

        await self.calls.create(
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
        await self.calls.commit()

        logger.info(
            "Retell inbound call registered call_id=%s from_number=%s to_number=%s "
            "profile_match_status=%s",
            retell_call_id,
            normalize_phone_e164(from_number),
            normalize_phone_e164(to_number),
            metadata["profile_match_status"],
        )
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
            logger.warning(
                "Retell event organisation lookup failed call_id=%s event=%s to_number=%s "
                "from_number=%s",
                call.call_id,
                payload.event,
                to_number,
                from_number,
            )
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
            logger.info(
                "Retell event created call record call_id=%s event=%s call_status=%s "
                "from_number=%s to_number=%s",
                call.call_id,
                payload.event,
                call.call_status,
                from_number,
                to_number,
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
            logger.info(
                "Retell event updated call record call_id=%s event=%s call_status=%s "
                "from_number=%s to_number=%s",
                call.call_id,
                payload.event,
                call.call_status,
                from_number,
                to_number,
            )
        extraction = self.queue_postprocessor.extract(
            transcript_text=stored_call.transcript_text,
            transcript_json=stored_call.transcript_json,
            analysis_summary=stored_call.analysis_summary,
            call_analysis=call.call_analysis,
            disconnection_reason=stored_call.disconnection_reason,
        )
        stored_call.call_metadata = self._merge_metadata(
            stored_call.call_metadata,
            extraction.metadata(),
        )
        await self._ensure_dashboard_queue(
            call=stored_call,
            customer=customer,
            event_type=payload.event,
            extraction=extraction,
        )
        await self.calls.commit()
        logger.info(
            "Retell event committed call_id=%s event=%s queue_needed=%s",
            call.call_id,
            payload.event,
            extraction.needs_human,
        )

    async def _match_customer(self, *, from_number: str, to_number: str) -> CustomerMatch:
        to_number_e164 = normalize_phone_e164(to_number)
        from_number_e164 = normalize_phone_e164(from_number)
        org_phone = await self.org_numbers.get_active_by_phone(to_number_e164)
        if org_phone is None:
            logger.warning(
                "Retell inbound organisation lookup failed from_number=%s to_number=%s",
                from_number_e164,
                to_number_e164,
            )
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
        extraction: QueueExtraction,
    ) -> DashboardQueue | None:
        queue_item = await self.dashboard_queue.get_by_source(source_type="call", source_id=call.id)
        if not extraction.needs_human:
            logger.info(
                "Retell dashboard queue skipped call_id=%s reason=no_human_needed",
                call.retell_call_id,
            )
            return queue_item
        queue_metadata = self._merge_metadata(
            {"event_type": event_type},
            extraction.metadata(),
        )
        if queue_item is None:
            queue_item = await self.dashboard_queue.create_for_call(
                org_id=call.org_id,
                customer_id=customer.id if customer else call.customer_id,
                call_id=call.id,
                priority=extraction.priority,
                department=extraction.department,
                reason=extraction.reason,
                summary=extraction.summary,
                tags=extraction.signals,
                sentiment=extraction.sentiment,
                queue_metadata=queue_metadata,
            )
            logger.info(
                "Retell dashboard queue created call_id=%s queue_item_id=%s priority=%s "
                "department=%s",
                call.retell_call_id,
                queue_item.id,
                queue_item.priority,
                queue_item.department,
            )
        else:
            queue_item.customer_id = customer.id if customer else queue_item.customer_id
            queue_item.priority = (
                extraction.priority if extraction.priority == "urgent" else queue_item.priority
            )
            queue_item.department = extraction.department or queue_item.department
            queue_item.reason = extraction.reason or queue_item.reason
            queue_item.summary = extraction.summary or queue_item.summary
            queue_item.tags = extraction.signals or queue_item.tags
            queue_item.sentiment = extraction.sentiment or queue_item.sentiment
            queue_item.queue_metadata = self._merge_metadata(
                queue_item.queue_metadata,
                queue_metadata,
            )
            logger.info(
                "Retell dashboard queue updated call_id=%s queue_item_id=%s priority=%s "
                "department=%s",
                call.retell_call_id,
                queue_item.id,
                queue_item.priority,
                queue_item.department,
            )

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

    @staticmethod
    def _demo_vehicle_match(payload: VerifyVehicleIdentityRequest) -> DemoVehicleRecord | None:
        registration_plate = _normalize_vehicle_identifier(payload.registration_plate)
        vin = _normalize_vehicle_identifier(payload.vin)
        for record in DEMO_VEHICLE_RECORDS:
            if registration_plate and registration_plate == _normalize_vehicle_identifier(
                record.registration_plate
            ):
                return record
            if vin and vin == _normalize_vehicle_identifier(record.vin):
                return record
        return None

    @staticmethod
    def _demo_service_slot_matches(
        payload: SearchServiceSlotsRequest,
    ) -> tuple[DemoServiceSlotRecord, ...]:
        department = _normalize_department(payload.department)
        matches: list[DemoServiceSlotRecord] = []
        for record in DEMO_SERVICE_SLOT_RECORDS:
            if not record.available:
                continue
            if department != _normalize_department(record.department):
                continue
            slot_date = _date_from_iso_datetime(record.starts_at)
            if not payload.start_date <= slot_date <= payload.end_date:
                continue
            matches.append(record)
        return tuple(matches[:3])

    @staticmethod
    def _demo_service_slot_by_id(slot_id: str) -> DemoServiceSlotRecord | None:
        for record in DEMO_SERVICE_SLOT_RECORDS:
            if record.slot_id == slot_id:
                return record
        return None

    @staticmethod
    def _demo_vehicle_by_vin(vehicle_vin: str) -> DemoVehicleRecord | None:
        vin = _normalize_vehicle_identifier(vehicle_vin)
        for record in DEMO_VEHICLE_RECORDS:
            if vin == _normalize_vehicle_identifier(record.vin):
                return record
        return None

    @staticmethod
    def _next_demo_appointment(
        *,
        vehicle_vin: str,
        customer_id: str,
    ) -> AppointmentUpdateDetails | None:
        vin = _normalize_vehicle_identifier(vehicle_vin)
        matches: list[AppointmentUpdateDetails] = []
        for record in DEMO_UPCOMING_APPOINTMENT_RECORDS:
            if vin != _normalize_vehicle_identifier(record.vehicle_vin):
                continue
            if customer_id != record.customer_id:
                continue
            matches.append(
                AppointmentUpdateDetails(
                    appointment_id=record.appointment_id,
                    status=record.status,
                    starts_at=record.starts_at,
                    ends_at=record.ends_at,
                    department=record.department,
                    advisor_name=record.advisor_name,
                    location=record.location,
                    customer_id=record.customer_id,
                    customer_full_name=record.customer_full_name,
                    vehicle_vin=record.vehicle_vin,
                    registration_plate=record.registration_plate,
                    vehicle_make=record.vehicle_make,
                    vehicle_model=record.vehicle_model,
                    reason=record.reason,
                )
            )

        with DEMO_APPOINTMENT_LOCK:
            for booking in DEMO_BOOKED_APPOINTMENTS.values():
                if vin != _normalize_vehicle_identifier(booking.vehicle_vin):
                    continue
                if customer_id != booking.customer_id:
                    continue
                matches.append(
                    AppointmentUpdateDetails(
                        appointment_id=booking.appointment_id,
                        status=booking.status,
                        starts_at=booking.starts_at,
                        ends_at=booking.ends_at,
                        department=booking.department,
                        advisor_name=booking.advisor_name,
                        location=booking.location,
                        customer_id=booking.customer_id,
                        customer_full_name=None,
                        vehicle_vin=booking.vehicle_vin,
                        registration_plate=None,
                        vehicle_make=None,
                        vehicle_model=None,
                        reason=booking.notes,
                    )
                )

        if not matches:
            return None
        return sorted(matches, key=lambda item: item.starts_at)[0]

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
    def _merge_metadata(
        existing: dict[str, Any] | None,
        updates: dict[str, Any] | None,
    ) -> dict[str, Any]:
        merged: dict[str, Any] = dict(existing or {})
        for key, value in (updates or {}).items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = {**merged[key], **value}
            else:
                merged[key] = value
        return merged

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


def _normalize_vehicle_identifier(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def _identifier_suffix(value: str | None, *, length: int = 6) -> str:
    identifier = _normalize_vehicle_identifier(value)
    return identifier[-length:] if identifier else ""


def _normalize_department(value: str) -> str:
    return value.strip().lower()


def _date_from_iso_datetime(value: str) -> date:
    return datetime.fromisoformat(value).date()


def _booked_appointment_response(
    appointment: DemoBookedAppointmentRecord,
) -> BookedServiceAppointment:
    return BookedServiceAppointment(
        appointment_id=appointment.appointment_id,
        status=appointment.status,
        slot_id=appointment.slot_id,
        starts_at=appointment.starts_at,
        ends_at=appointment.ends_at,
        department=appointment.department,
        advisor_name=appointment.advisor_name,
        location=appointment.location,
        vehicle_vin=appointment.vehicle_vin,
        customer_id=appointment.customer_id,
        sms_consent=appointment.sms_consent,
        notes=appointment.notes,
    )
