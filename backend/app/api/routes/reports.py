import re
from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.routes.vehicles import get_owned_vehicle
from app.core.security import get_current_user
from app.db.models import (
    Alert,
    DamageInspection,
    DiagnosticTroubleCode,
    EngineReading,
    MaintenanceRecord,
    OilReading,
    SpeedSession,
    TyrePressureReading,
    User,
)
from app.db.session import get_db
from app.services.alert_service import evaluate_and_record_health
from app.services.pdf_report import generate_vehicle_health_pdf

router = APIRouter(prefix="/api/reports", tags=["PDF Reports"])


@router.get("/preview")
def preview_report_data(
    vehicle_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    health = evaluate_and_record_health(db, vehicle)
    latest_tyre = (
        db.query(TyrePressureReading)
        .filter(TyrePressureReading.vehicle_id == vehicle.id)
        .order_by(TyrePressureReading.recorded_at.desc())
        .first()
    )
    latest_oil = (
        db.query(OilReading)
        .filter(OilReading.vehicle_id == vehicle.id)
        .order_by(OilReading.recorded_at.desc())
        .first()
    )
    latest_engine = (
        db.query(EngineReading)
        .filter(EngineReading.vehicle_id == vehicle.id)
        .order_by(EngineReading.recorded_at.desc())
        .first()
    )
    dtc_count = db.query(DiagnosticTroubleCode).filter(DiagnosticTroubleCode.vehicle_id == vehicle.id, DiagnosticTroubleCode.is_active.is_(True)).count()
    damage_count = db.query(DamageInspection).filter(DamageInspection.vehicle_id == vehicle.id).count()
    speed_count = db.query(SpeedSession).filter(SpeedSession.vehicle_id == vehicle.id).count()
    alert_count = db.query(Alert).filter(Alert.vehicle_id == vehicle.id).count()
    maint_count = db.query(MaintenanceRecord).filter(MaintenanceRecord.vehicle_id == vehicle.id).count()

    return {
        "vehicle": {
            "id": vehicle.id,
            "name": vehicle.name,
            "make": vehicle.make,
            "model": vehicle.model,
            "year": vehicle.year,
            "license_plate": vehicle.license_plate,
            "odometer_km": vehicle.odometer_km,
        },
        "health": {
            "overall_score": health.overall_score,
            "category": health.category,
            "engine_score": health.engine_score,
            "tyre_score": health.tyre_score,
            "oil_score": health.oil_score,
            "exterior_score": health.exterior_score,
            "maintenance_score": health.maintenance_score,
            "data_completeness_pct": health.data_completeness_pct,
            "recommendations": health.scoring_breakdown_json.get("recommendations", []),
        },
        "counts": {
            "active_dtcs": dtc_count,
            "damage_inspections": damage_count,
            "speed_sessions": speed_count,
            "alerts": alert_count,
            "maintenance_records": maint_count,
        },
        "has_snapshots": {
            "tyre": latest_tyre is not None,
            "oil": latest_oil is not None,
            "engine": latest_engine is not None,
        },
    }


@router.get("/pdf")
def download_pdf_report(
    vehicle_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    health = evaluate_and_record_health(db, vehicle)
    latest_tyre = (
        db.query(TyrePressureReading)
        .filter(TyrePressureReading.vehicle_id == vehicle.id)
        .order_by(TyrePressureReading.recorded_at.desc())
        .first()
    )
    latest_oil = (
        db.query(OilReading)
        .filter(OilReading.vehicle_id == vehicle.id)
        .order_by(OilReading.recorded_at.desc())
        .first()
    )
    latest_engine = (
        db.query(EngineReading)
        .filter(EngineReading.vehicle_id == vehicle.id)
        .order_by(EngineReading.recorded_at.desc())
        .first()
    )
    dtcs = (
        db.query(DiagnosticTroubleCode)
        .filter(DiagnosticTroubleCode.vehicle_id == vehicle.id)
        .order_by(DiagnosticTroubleCode.detected_at.desc())
        .all()
    )
    damages = (
        db.query(DamageInspection)
        .filter(DamageInspection.vehicle_id == vehicle.id)
        .order_by(DamageInspection.created_at.desc())
        .all()
    )
    speed_sessions = (
        db.query(SpeedSession)
        .filter(SpeedSession.vehicle_id == vehicle.id)
        .order_by(SpeedSession.created_at.desc())
        .all()
    )
    alerts = (
        db.query(Alert)
        .filter(Alert.vehicle_id == vehicle.id)
        .order_by(Alert.created_at.desc())
        .all()
    )
    maintenance = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.vehicle_id == vehicle.id)
        .order_by(MaintenanceRecord.service_date.desc())
        .all()
    )

    filename, filepath = generate_vehicle_health_pdf(
        vehicle=vehicle,
        health=health,
        latest_tyre=latest_tyre,
        latest_oil=latest_oil,
        latest_engine=latest_engine,
        dtcs=dtcs,
        damages=damages,
        speed_sessions=speed_sessions,
        alerts=alerts,
        maintenance=maintenance,
    )
    safe_plate = re.sub(r"[^A-Za-z0-9_-]", "_", vehicle.license_plate or "vehicle")
    return FileResponse(
        path=str(filepath),
        media_type="application/pdf",
        filename=f"AutoGuard_{safe_plate}_Health_Report.pdf",
        headers={"Content-Disposition": f'attachment; filename="AutoGuard_{safe_plate}_Health_Report.pdf"'},
    )
