from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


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


class RetellFunctionCallArgs(BaseModel):
    model_config = ConfigDict(extra="allow")

    from_number: str | None = None
    to_number: str | None = None
    customer_phone: str | None = None


class RetellFunctionRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    call: RetellCallEventCall | None = None
    args: RetellFunctionCallArgs | None = None
    arguments: RetellFunctionCallArgs | None = None


class RetellVehicleContext(BaseModel):
    registration_plate: str | None
    vin: str | None
    make: str | None
    model: str | None
    year: int | None
    last_service_date: str | None
    next_service_due_date: str | None


class RetellCustomerContextResponse(BaseModel):
    profile_match_status: Literal["matched", "new"]
    customer_status: Literal["known", "new"]
    org_id: str | None
    customer_id: str | None
    name: str | None
    first_name: str | None
    last_name: str | None
    dob: str | None
    phone: str | None
    email: str | None
    vehicle: RetellVehicleContext
