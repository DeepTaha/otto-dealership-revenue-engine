from contextlib import asynccontextmanager

from fastapi import FastAPI
from src.booking import router as booking_router
from src.core.settings import get_settings
from src.messaging import router as messaging_router
from src.reporting import router as reporting_router
from src.routers.internal import router as internal_router
from src.routers.users import router as users_router
from src.voice import router as voice_router
from src.routers.organisations import router as organisations_router
from src.routers.users import configure_role_map, router as users_router
from src.services.auth0_management import shutdown_auth0_client
from src.voice import router as voice_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_role_map(
        admin=settings.AUTH0_ROLE_ID_ADMIN,
        editor=settings.AUTH0_ROLE_ID_EDITOR,
        viewer=settings.AUTH0_ROLE_ID_VIEWER,
    )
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
app.include_router(organisations_router, tags=["Organisations"])
app.include_router(users_router, tags=["Users"])
app.include_router(internal_router, tags=["Internal"])


@app.get("/")
def root() -> dict[str, str]:
    return {
        "product": "Customer Revenue Engine",
        "version": "1.0.0",
        "status": "running",
    }
