from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.settings import Settings, get_settings
from src.db import get_db
from src.schemas.retell import (
    RetellCallEventWebhook,
    RetellCustomerContextResponse,
    RetellFunctionRequest,
    RetellInboundResponse,
    RetellInboundWebhook,
)
from src.services.retell import (
    RetellOrganisationNotFoundError,
    RetellService,
    RetellSignatureError,
)

router = APIRouter(prefix="/retell")
RetellWebhookSchema = (
    type[RetellInboundWebhook] | type[RetellCallEventWebhook] | type[RetellFunctionRequest]
)
RetellWebhookBody = RetellInboundWebhook | RetellCallEventWebhook | RetellFunctionRequest


async def get_retell_service(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RetellService:
    return RetellService(db=db, settings=settings)


async def _validated_body(
    request: Request,
    service: RetellService,
    schema: RetellWebhookSchema,
) -> RetellWebhookBody:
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
            detail=exc.errors(),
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


@router.post("/functions/customer-context")
async def retell_customer_context(
    request: Request,
    service: RetellService = Depends(get_retell_service),
) -> RetellCustomerContextResponse:
    payload = await _validated_body(request, service, RetellFunctionRequest)
    assert isinstance(payload, RetellFunctionRequest)
    try:
        return await service.customer_context(payload)
    except RetellOrganisationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
