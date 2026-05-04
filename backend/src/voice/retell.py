from typing import TypeVar

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.logging import get_logger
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
logger = get_logger(__name__)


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
    logger.info(
        "Retell request received method=%s path=%s payload_size=%d",
        request.method,
        request.url.path,
        len(body),
    )
    try:
        service.verify_signature(
            body=body,
            signature_header=request.headers.get("X-Retell-Signature"),
        )
    except RetellSignatureError as exc:
        logger.warning(
            "Retell signature verification failed path=%s reason=%s",
            request.url.path,
            exc,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    try:
        return schema.model_validate_json(body)
    except ValidationError as exc:
        logger.warning(
            "Retell payload validation failed path=%s errors=%s",
            request.url.path,
            exc.errors(include_context=False),
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(include_context=False),
        ) from exc


def _log_retell_org_not_found(
    *,
    request: Request,
    exc: RetellOrganisationNotFoundError,
    from_number: str | None,
    to_number: str | None,
    call_id: str | None,
) -> None:
    logger.warning(
        "Retell organisation lookup failed path=%s call_id=%s from_number=%s to_number=%s "
        "reason=%s",
        request.url.path,
        call_id,
        from_number,
        to_number,
        exc,
    )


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
        _log_retell_org_not_found(
            request=request,
            exc=exc,
            from_number=payload.call_inbound.from_number,
            to_number=payload.call_inbound.to_number,
            call_id=payload.call_inbound.call_id,
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception:
        logger.exception(
            "Unexpected Retell inbound processing error path=%s call_id=%s from_number=%s "
            "to_number=%s",
            request.url.path,
            payload.call_inbound.call_id,
            payload.call_inbound.from_number,
            payload.call_inbound.to_number,
        )
        raise


@router.post("/events", status_code=status.HTTP_204_NO_CONTENT)
async def retell_events(
    request: Request,
    service: RetellService = Depends(get_retell_service),
) -> Response:
    payload = await _validated_body(request, service, RetellCallEventWebhook)
    assert isinstance(payload, RetellCallEventWebhook)
    logger.info(
        "Retell call event received event=%s call_id=%s call_status=%s direction=%s "
        "from_number=%s to_number=%s",
        payload.event,
        payload.call.call_id,
        payload.call.call_status,
        payload.call.direction,
        payload.call.from_number,
        payload.call.to_number,
    )
    try:
        await service.process_call_event(payload)
    except RetellOrganisationNotFoundError as exc:
        _log_retell_org_not_found(
            request=request,
            exc=exc,
            from_number=payload.call.from_number,
            to_number=payload.call.to_number,
            call_id=payload.call.call_id,
        )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception:
        logger.exception(
            "Unexpected Retell event processing error path=%s event=%s call_id=%s "
            "call_status=%s from_number=%s to_number=%s",
            request.url.path,
            payload.event,
            payload.call.call_id,
            payload.call.call_status,
            payload.call.from_number,
            payload.call.to_number,
        )
        raise
    logger.info(
        "Retell event processed call_id=%s event=%s call_status=%s from_number=%s to_number=%s",
        payload.call.call_id,
        payload.event,
        payload.call.call_status,
        payload.call.from_number,
        payload.call.to_number,
    )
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
