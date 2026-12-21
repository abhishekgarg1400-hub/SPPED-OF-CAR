from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.vehicles import get_owned_vehicle, serialize_vehicle
from app.core.security import get_current_user
from app.db.models import (
    Alert,
    DamageInspection,
    DiagnosticTroubleCode,
    EngineReading,
    HealthAssessment,
    MaintenanceRecord,
    OilReading,
    SpeedSession,
    TyrePressureReading,
    User,
    Vehicle,
)
from app.db.session import get_db

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard(
    vehicle_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicles = (
        db.query(Vehicle)
        .filter(Vehicle.user_id == current_user.id)
        .order_by(Vehicle.created_at.asc())
        .all()
    )
    unread_alerts = (
        db.query(Alert)
        .filter(Alert.user_id == current_user.id, Alert.is_read.is_(False))
        .count()
    )

    if not vehicles:
        return {
            "total_vehicles": 0,
            "unread_alerts": unread_alerts,
            "selected_vehicle": None,
            "latest_health": None,
            "latest_tyre": None,
            "latest_oil": None,
            "latest_engine": None,
            "latest_damage": None,
            "latest_speed_session": None,
            "active_dtcs": [],
            "recent_alerts": [],
            "maintenance_reminders": [],
            "health_history": [],
            "telemetry_history": [],
        }

    selected = get_owned_vehicle(db, vehicle_id, current_user.id) if vehicle_id else vehicles[0]

    latest_health = (
        db.query(HealthAssessment)
        .filter(HealthAssessment.vehicle_id == selected.id)
        .order_by(HealthAssessment.created_at.desc())
        .first()
    )
    health_history = (
        db.query(HealthAssessment)
        .filter(HealthAssessment.vehicle_id == selected.id)
        .order_by(HealthAssessment.created_at.asc())
        .limit(12)
        .all()
    )
    latest_tyre = (
        db.query(TyrePressureReading)
        .filter(TyrePressureReading.vehicle_id == selected.id)
        .order_by(TyrePressureReading.recorded_at.desc())
        .first()
    )
    latest_oil = (
        db.query(OilReading)
        .filter(OilReading.vehicle_id == selected.id)
        .order_by(OilReading.recorded_at.desc())
        .first()
    )
    latest_engine = (
        db.query(EngineReading)
        .filter(EngineReading.vehicle_id == selected.id)
        .order_by(EngineReading.recorded_at.desc())
        .first()
    )
    eng_history = (
        db.query(EngineReading)
        .filter(EngineReading.vehicle_id == selected.id)
        .order_by(EngineReading.recorded_at.desc())
        .limit(10)
        .all()
    )
    eng_history.reverse()

    latest_damage = (
        db.query(DamageInspection)
        .filter(DamageInspection.vehicle_id == selected.id)
        .order_by(DamageInspection.created_at.desc())
        .first()
    )
    latest_speed = (
        db.query(SpeedSession)
        .filter(SpeedSession.vehicle_id == selected.id)
        .order_by(SpeedSession.created_at.desc())
        .first()
    )
    active_dtcs = (
        db.query(DiagnosticTroubleCode)
        .filter(DiagnosticTroubleCode.vehicle_id == selected.id, DiagnosticTroubleCode.is_active.is_(True))
        .order_by(DiagnosticTroubleCode.detected_at.desc())
        .limit(5)
        .all()
    )
    recent_alerts = (
        db.query(Alert)
        .filter(Alert.user_id == current_user.id)
        .order_by(Alert.created_at.desc())
        .limit(6)
        .all()
    )
    maint = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.vehicle_id == selected.id)
        .order_by(MaintenanceRecord.service_date.desc())
        .limit(5)
        .all()
    )

    return {
        "total_vehicles": len(vehicles),
        "unread_alerts": unread_alerts,
        "selected_vehicle": serialize_vehicle(db, selected),
        "latest_health": {
            "overall_score": latest_health.overall_score,
            "category": latest_health.category,
            "engine_score": latest_health.engine_score,
            "tyre_score": latest_health.tyre_score,
            "oil_score": latest_health.oil_score,
            "exterior_score": latest_health.exterior_score,
            "maintenance_score": latest_health.maintenance_score,
            "data_completeness_pct": latest_health.data_completeness_pct,
            "missing_modules": latest_health.missing_modules_json,
            "created_at": latest_health.created_at.isoformat(),
        }
        if latest_health
        else None,
        "latest_tyre": {
            "front_left_psi": latest_tyre.front_left_psi,
            "front_right_psi": latest_tyre.front_right_psi,
            "rear_left_psi": latest_tyre.rear_left_psi,
            "rear_right_psi": latest_tyre.rear_right_psi,
            "overall_status": latest_tyre.overall_status,
            "source": latest_tyre.source,
            "recorded_at": latest_tyre.recorded_at.isoformat(),
        }
        if latest_tyre
        else None,
        "latest_oil": {
            "oil_level_pct": latest_oil.oil_level_pct,
            "oil_temp_c": latest_oil.oil_temp_c,
            "oil_pressure_psi": latest_oil.oil_pressure_psi,
            "status": latest_oil.status,
            "source": latest_oil.source,
            "is_estimated": latest_oil.is_estimated,
            "recorded_at": latest_oil.recorded_at.isoformat(),
        }
        if latest_oil
        else None,
        "latest_engine": {
            "rpm": latest_engine.rpm,
            "coolant_temp_c": latest_engine.coolant_temp_c,
            "vehicle_speed_kmh": latest_engine.vehicle_speed_kmh,
            "engine_load_pct": latest_engine.engine_load_pct,
            "battery_voltage": latest_engine.battery_voltage,
            "anomaly_flag": latest_engine.anomaly_flag,
            "anomaly_score": latest_engine.anomaly_score,
            "source": latest_engine.source,
            "recorded_at": latest_engine.recorded_at.isoformat(),
        }
        if latest_engine
        else None,
        "latest_damage": {
            "id": latest_damage.id,
            "part_name": latest_damage.part_name,
            "damage_count": latest_damage.damage_count,
            "severity": latest_damage.severity,
            "annotated_image_url": latest_damage.annotated_image_url,
            "created_at": latest_damage.created_at.isoformat(),
        }
        if latest_damage
        else None,
        "latest_speed_session": {
            "id": latest_speed.id,
            "vehicles_detected": latest_speed.vehicles_detected,
            "overspeed_count": latest_speed.overspeed_count,
            "max_speed_kmh": latest_speed.max_speed_kmh,
            "is_calibrated": latest_speed.is_calibrated,
            "created_at": latest_speed.created_at.isoformat(),
        }
        if latest_speed
        else None,
        "active_dtcs": [
            {
                "id": d.id,
                "code": d.code,
                "description": d.description,
                "severity": d.severity,
                "source": d.source,
            }
            for d in active_dtcs
        ],
        "recent_alerts": [
            {
                "id": a.id,
                "severity": a.severity,
                "component": a.component,
                "title": a.title,
                "message": a.message,
                "is_read": a.is_read,
                "source": a.source,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_alerts
        ],
        "maintenance_reminders": [
            {
                "id": m.id,
                "service_type": m.service_type,
                "status": m.status,
                "odometer_km": m.odometer_km,
                "next_due_km": m.next_due_km,
                "next_due_date": m.next_due_date.isoformat() if m.next_due_date else None,
            }
            for m in maint
        ],
        "health_history": [
            {
                "date": h.created_at.strftime("%b %d %H:%M"),
                "overall": h.overall_score,
                "engine": h.engine_score,
                "tyre": h.tyre_score,
                "oil": h.oil_score,
            }
            for h in health_history
        ],
        "telemetry_history": [
            {
                "time": e.recorded_at.strftime("%b %d %H:%M"),
                "speed": e.vehicle_speed_kmh,
                "coolant": e.coolant_temp_c,
                "rpm": round(e.rpm / 100.0, 1),
                "load": e.engine_load_pct,
            }
            for e in eng_history
        ],
    }
