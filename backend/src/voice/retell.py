from typing import TypeVar

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.settings import Settings, get_settings
from src.db import get_db
from src.schemas.retell import (
    AppointmentUpdateRequest,
    AppointmentUpdateResponse,
    BookServiceAppointmentRequest,
    BookServiceAppointmentResponse,
    RetellCallEventWebhook,
    RetellInboundResponse,
    RetellInboundWebhook,
    SearchServiceSlotsRequest,
    SearchServiceSlotsResponse,
    VerifyVehicleIdentityRequest,
    VerifyVehicleIdentityResponse,
)
from src.services.retell import (
    RetellOrganisationNotFoundError,
    RetellService,
    RetellSignatureError,
)

router = APIRouter(prefix="/retell")
RetellPayload = TypeVar("RetellPayload", bound=BaseModel)


async def get_retell_service(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RetellService:
    return RetellService(db=db, settings=settings)


async def _validated_body(
    request: Request,
    service: RetellService,
    schema: type[RetellPayload],
) -> RetellPayload:
    body = await request.body()
    try:
        service.verify_signature(
            body=body,
            signature_header=request.headers.get("X-Retell-Signature"),
        )
    except RetellSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    try:
        return schema.model_validate_json(body)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(include_context=False),
        ) from exc


@router.post("/inbound")
async def retell_inbound(
    request: Request,
    service: RetellService = Depends(get_retell_service),
) -> RetellInboundResponse:
    payload = await _validated_body(request, service, RetellInboundWebhook)
    assert isinstance(payload, RetellInboundWebhook)
    try:
        return await service.build_inbound_response(
            from_number=payload.call_inbound.from_number,
            to_number=payload.call_inbound.to_number,
            retell_call_id=payload.call_inbound.call_id,
            direction=payload.call_inbound.direction,
            agent_id=payload.call_inbound.agent_id,
            agent_version=payload.call_inbound.agent_version,
        )
    except RetellOrganisationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/events", status_code=status.HTTP_204_NO_CONTENT)
async def retell_events(
    request: Request,
    service: RetellService = Depends(get_retell_service),
) -> Response:
    payload = await _validated_body(request, service, RetellCallEventWebhook)
    assert isinstance(payload, RetellCallEventWebhook)
    try:
        await service.process_call_event(payload)
    except RetellOrganisationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/functions/verify-vehicle-identity")
async def retell_verify_vehicle_identity(
    request: Request,
    service: RetellService = Depends(get_retell_service),
) -> VerifyVehicleIdentityResponse:
    payload = await _validated_body(request, service, VerifyVehicleIdentityRequest)
    return service.verify_vehicle_identity(payload)


@router.post("/functions/search-service-slots")
async def retell_search_service_slots(
    request: Request,
    service: RetellService = Depends(get_retell_service),
) -> SearchServiceSlotsResponse:
    payload = await _validated_body(request, service, SearchServiceSlotsRequest)
    return service.search_service_slots(payload)


@router.post("/functions/book-service-appointment")
async def retell_book_service_appointment(
    request: Request,
    service: RetellService = Depends(get_retell_service),
) -> BookServiceAppointmentResponse:
    payload = await _validated_body(request, service, BookServiceAppointmentRequest)
    return service.book_service_appointment(payload)


@router.post("/functions/appointment-update")
async def retell_appointment_update(
    request: Request,
    service: RetellService = Depends(get_retell_service),
) -> AppointmentUpdateResponse:
    payload = await _validated_body(request, service, AppointmentUpdateRequest)
    return service.appointment_update(payload)
