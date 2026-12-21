from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import (
    alerts,
    auth,
    damage,
    dashboard,
    engine,
    health,
    maintenance,
    oil,
    reports,
    settings as settings_route,
    speed,
    tyres,
    vehicles,
)
from app.core.config import MEDIA_DIR, settings
from app.db.seed import seed_demo_data
from app.db.session import Base, SessionLocal, engine as db_engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=db_engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "AutoGuard AI — Zero-Cost AI-Powered Smart Vehicle Health, Safety & Monitoring System. "
        "Combines computer vision speed estimation, exterior damage detection, IsolationForest anomaly "
        "detection, transparent health scoring, simulated telemetry, and PDF reporting."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")

for router in (
    auth.router,
    vehicles.router,
    dashboard.router,
    speed.router,
    damage.router,
    tyres.router,
    oil.router,
    engine.router,
    health.router,
    alerts.router,
    maintenance.router,
    reports.router,
    settings_route.router,
):
    app.include_router(router)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "mode": "zero-cost local software demonstration",
        "docs": "/docs",
        "status": "ok",
    }


@app.get("/api/ping")
def ping():
    return {"status": "ok", "app": settings.APP_NAME}
