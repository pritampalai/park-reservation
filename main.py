from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import models
from database import Base, SessionLocal, engine
from routers import reservations, rides
from services.slot_manager import cron_rebalance_all


def _run_cron():
    db = SessionLocal()
    try:
        cron_rebalance_all(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    scheduler = BackgroundScheduler()
    scheduler.add_job(_run_cron, "interval", minutes=5, id="slot_rebalance")
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(
    title="Lightning Lane Reservation System",
    description="Dynamic slot allocation for park rides with automated Lightning Lane management",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(rides.router)
app.include_router(reservations.router)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/admin/rebalance", tags=["admin"])
def manual_rebalance():
    """Trigger an immediate rebalance of all active slots (useful for testing)."""
    _run_cron()
    return {"status": "rebalanced"}


@app.get("/", include_in_schema=False)
def staff_dashboard():
    return FileResponse("static/index.html")


@app.get("/booking", include_in_schema=False)
def booking_page():
    return FileResponse("static/booking.html")
