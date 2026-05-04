from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RetellInboundCall(BaseModel):
    model_config = ConfigDict(extra="allow")

    call_id: str | None = None
    from_number: str
    to_number: str
    direction: str | None = None
    agent_id: str | None = None
    agent_version: int | None = None


class RetellInboundWebhook(BaseModel):
    model_config = ConfigDict(extra="allow")

    event: Literal["call_inbound"]
    call_inbound: RetellInboundCall


class RetellInboundCallResponse(BaseModel):
    dynamic_variables: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, str] = Field(default_factory=dict)


class RetellInboundResponse(BaseModel):
    call_inbound: RetellInboundCallResponse


class RetellCallEventCall(BaseModel):
    model_config = ConfigDict(extra="allow")

    call_id: str | None = None
    from_number: str | None = None
    to_number: str | None = None
    direction: str | None = None
    call_status: str | None = None
    agent_id: str | None = None
    agent_version: int | None = None
    start_timestamp: int | None = None
    end_timestamp: int | None = None
    disconnection_reason: str | None = None
    dynamic_variables: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None
    call_analysis: dict[str, Any] | None = None
    transcript: str | list[dict[str, Any]] | dict[str, Any] | None = None
    transcript_object: list[dict[str, Any]] | dict[str, Any] | None = None
    recording_url: str | None = None
    audio_url: str | None = None


class RetellCallEventWebhook(BaseModel):
    model_config = ConfigDict(extra="allow")

    event: str
    call: RetellCallEventCall


class VerifyVehicleIdentityRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    customer_phone: str | None = None
    customer_name: str | None = None
    registration_plate: str | None = None
    vin: str | None = None
    make: str | None = None
    model: str | None = None

    @model_validator(mode="after")
    def require_vehicle_identifier(self) -> VerifyVehicleIdentityRequest:
        if not (self.registration_plate or self.vin):
            raise ValueError("registration_plate or vin is required")
        return self


class VerifyVehicleCustomer(BaseModel):
    id: str
    full_name: str
    first_name: str
    phone: str
    sms_consent: bool


class VerifyVehicleDetails(BaseModel):
    registration_plate: str
    vin: str
    make: str
    model: str
    year: int
    last_service_date: str | None = None
    next_service_due_date: str | None = None


class VerifyVehicleIdentityResponse(BaseModel):
    verified: bool
    message: str
    confidence: float
    customer: VerifyVehicleCustomer | None = None
    vehicle: VerifyVehicleDetails | None = None


class SearchServiceSlotsRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    start_date: date = Field(
        description=(
            "First date in the caller's requested appointment search range, formatted as "
            "YYYY-MM-DD. The agent must resolve relative phrases like 'tomorrow', "
            "'next Tuesday', or 'this week' before calling this tool."
        ),
    )
    end_date: date = Field(
        description=(
            "Last date in the caller's requested appointment search range, formatted as "
            "YYYY-MM-DD. Use the same date as start_date for a single-day search."
        ),
    )
    department: Literal["service", "repair", "sales", "parts", "bodywork"] = Field(
        default="service",
        description=(
            "Appointment department to search. Use 'service' for routine maintenance, "
            "inspection, oil change, tire service, or scheduled maintenance. Use 'repair' "
            "for diagnostics, faults, warning lights, noises, leaks, or mechanical issues. "
            "Use 'sales' for test drives or sales appointments. Use 'parts' for parts "
            "pickup or parts-counter appointments. Use 'bodywork' for accident, paint, "
            "body, or cosmetic repair appointments."
        ),
    )


class SearchServiceSlot(BaseModel):
    slot_id: str
    starts_at: str
    ends_at: str
    department: str
    advisor_name: str
    location: str


class SearchServiceSlotsResponse(BaseModel):
    available: bool
    message: str
    slots: list[SearchServiceSlot]


class BookServiceAppointmentRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    slot_id: str = Field(description="Slot ID selected from search-service-slots.")
    vehicle_vin: str = Field(description="Verified vehicle VIN.")
    customer_id: str = Field(description="Verified customer ID.")
    sms_consent: bool | None = Field(
        default=None,
        description="Whether the customer consented to SMS appointment updates.",
    )
    notes: str | None = Field(
        default=None,
        description="Short booking notes, reason for visit, or caller preferences.",
    )


class BookedServiceAppointment(BaseModel):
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
    sms_consent: bool | None = None
    notes: str | None = None


class BookServiceAppointmentResponse(BaseModel):
    booked: bool
    message: str
    appointment: BookedServiceAppointment | None = None


class AppointmentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    vehicle_vin: str = Field(
        description=(
            "Verified vehicle VIN returned by verify_vehicle_identity. Always verify the "
            "vehicle first, then pass the verified VIN here."
        ),
    )
    customer_id: str = Field(
        description=(
            "Verified customer ID returned by verify_vehicle_identity. Use it to ensure "
            "the appointment belongs to the caller."
        ),
    )


class AppointmentUpdateDetails(BaseModel):
    appointment_id: str
    status: str
    starts_at: str
    ends_at: str
    department: str
    advisor_name: str
    location: str
    customer_id: str
    customer_full_name: str | None = None
    vehicle_vin: str
    registration_plate: str | None = None
    vehicle_make: str | None = None
    vehicle_model: str | None = None
    reason: str | None = None


class AppointmentUpdateResponse(BaseModel):
    found: bool
    message: str
    needs_callback: bool
    appointment: AppointmentUpdateDetails | None = None
