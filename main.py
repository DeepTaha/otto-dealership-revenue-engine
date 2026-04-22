from fastapi import FastAPI
from src.voice import router as voice_router
from src.messaging import router as messaging_router
from src.booking import router as booking_router
from src.reporting import router as reporting_router

app = FastAPI(
    title="Customer Revenue Engine",
    description="AI communication platform for automotive dealerships in Poland",
    version="1.0.0"
)

# Register all module routers
app.include_router(voice_router, prefix="/voice", tags=["Voice"])
app.include_router(messaging_router, prefix="/messaging", tags=["Messaging"])
app.include_router(booking_router, prefix="/booking", tags=["Booking"])
app.include_router(reporting_router, prefix="/reporting", tags=["Reporting"])

@app.get("/")
def root():
    return {
        "product": "Customer Revenue Engine",
        "version": "1.0.0",
        "status": "running"
    }