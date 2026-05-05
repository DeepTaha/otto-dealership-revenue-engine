from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from src.auth.jwt import jwks_client
from src.booking import router as booking_router
from src.core.logging import configure_logging, get_logger
from src.core.settings import get_settings
from src.messaging import router as messaging_router
from src.reporting import router as reporting_router
from src.routers.auth import router as auth_router
from src.routers.internal import router as internal_router
from src.routers.organisations import router as organisations_router
from src.routers.queue import router as queue_router
from src.routers.users import configure_role_map
from src.routers.users import router as users_router
from src.routers.users import slug_router as users_slug_router
from src.services.auth0_management import (
    Auth0AuthError,
    Auth0ConflictError,
    Auth0Error,
    Auth0NotFoundError,
    shutdown_auth0_client,
)
from src.voice import router as voice_router

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_role_map(
        admin=settings.AUTH0_ROLE_ADMIN,
        editor=settings.AUTH0_ROLE_EDITOR,
        viewer=settings.AUTH0_ROLE_VIEWER,
    )
    try:
        await jwks_client.prefetch()
        logger.warning("JWKS prefetch OK at startup")
    except Exception as exc:
        logger.error("JWKS prefetch failed at startup: %s — will retry on first request", exc)
    yield
    await shutdown_auth0_client()


app = FastAPI(
    title="Customer Revenue Engine",
    description="AI communication platform for automotive dealerships in Poland",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(voice_router, prefix="/voice", tags=["Voice"])
app.include_router(messaging_router, prefix="/messaging", tags=["Messaging"])
app.include_router(booking_router, prefix="/booking", tags=["Booking"])
app.include_router(reporting_router, prefix="/reporting", tags=["Reporting"])
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Requested-With",
        "x-internal-secret",
        "X-Org-Id",
    ],
    expose_headers=["X-Request-Id"],
)


@app.exception_handler(Auth0Error)
async def auth0_error_handler(request: Request, exc: Auth0Error) -> JSONResponse:
    if isinstance(exc, Auth0ConflictError):
        http_status = status.HTTP_409_CONFLICT
        error_code = "auth0_conflict"
    elif isinstance(exc, Auth0NotFoundError):
        http_status = status.HTTP_404_NOT_FOUND
        error_code = "auth0_not_found"
    elif isinstance(exc, Auth0AuthError):
        http_status = status.HTTP_502_BAD_GATEWAY
        error_code = "auth0_auth_failed"
    else:
        http_status = status.HTTP_502_BAD_GATEWAY
        error_code = "auth0_error"

    logger.error(
        "Unhandled Auth0 error on %s %s: %s (status=%s body=%s)",
        request.method,
        request.url.path,
        exc,
        exc.status_code,
        exc.body,
    )
    return JSONResponse(
        status_code=http_status,
        content={"detail": str(exc), "error": error_code},
    )


app.include_router(auth_router)
app.include_router(organisations_router, tags=["Organisations"])
app.include_router(users_router, tags=["Users"])
app.include_router(users_slug_router)
app.include_router(queue_router, tags=["Queue"])
app.include_router(internal_router, tags=["Internal"])


@app.get("/")
def root() -> dict[str, str]:
    return {
        "product": "Customer Revenue Engine",
        "version": "1.0.0",
        "status": "running",
    }
