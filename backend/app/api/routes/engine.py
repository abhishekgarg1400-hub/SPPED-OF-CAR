from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.anomaly_detector import engine_anomaly_detector
from app.ai.dtc_knowledge import list_common_dtcs, lookup_dtc
from app.api.routes.vehicles import get_owned_vehicle
from app.core.security import get_current_user
from app.db.models import DiagnosticTroubleCode, EngineReading, User
from app.db.session import get_db
from app.services.alert_service import create_alert, evaluate_and_record_health
from app.services.simulator import run_simulation_scenario

router = APIRouter(prefix="/api/engine", tags=["Engine Health & Diagnostics"])


class EngineEntry(BaseModel):
    vehicle_id: int
    rpm: float = Field(..., ge=0.0, le=9500.0)
    coolant_temp_c: float = Field(..., ge=-20.0, le=160.0)
    vehicle_speed_kmh: float = Field(0.0, ge=0.0, le=280.0)
    engine_load_pct: float = Field(35.0, ge=0.0, le=100.0)
    battery_voltage: float = Field(13.9, ge=8.0, le=18.0)
    source: str = "manual"


class DTCEntry(BaseModel):
    vehicle_id: int
    code: str = Field(..., min_length=3, max_length=12)
    source: str = "manual"


@router.get("")
def get_engine_overview(
    vehicle_id: int = Query(...),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    readings = (
        db.query(EngineReading)
        .filter(EngineReading.vehicle_id == vehicle.id)
        .order_by(EngineReading.recorded_at.desc())
        .limit(limit)
        .all()
    )
    dtcs = (
        db.query(DiagnosticTroubleCode)
        .filter(DiagnosticTroubleCode.vehicle_id == vehicle.id)
        .order_by(DiagnosticTroubleCode.is_active.desc(), DiagnosticTroubleCode.detected_at.desc())
        .all()
    )

    serialized_readings = [
        {
            "id": r.id,
            "rpm": r.rpm,
            "coolant_temp_c": r.coolant_temp_c,
            "vehicle_speed_kmh": r.vehicle_speed_kmh,
            "engine_load_pct": r.engine_load_pct,
            "battery_voltage": r.battery_voltage,
            "anomaly_flag": r.anomaly_flag,
            "anomaly_score": r.anomaly_score,
            "anomaly_reason": r.anomaly_reason,
            "source": r.source,
            "recorded_at": r.recorded_at.isoformat(),
        }
        for r in readings
    ]
    return {
        "vehicle_id": vehicle.id,
        "latest": serialized_readings[0] if serialized_readings else None,
        "history": list(reversed(serialized_readings)),
        "dtcs": [
            {
                "id": d.id,
                "code": d.code,
                "description": d.description,
                "severity": d.severity,
                "possible_causes": d.possible_causes,
                "recommended_action": d.recommended_action,
                "is_active": d.is_active,
                "source": d.source,
                "disclaimer": d.disclaimer,
                "detected_at": d.detected_at.isoformat(),
            }
            for d in dtcs
        ],
        "anomaly_model": "scikit-learn IsolationForest + physical safety envelope",
    }


@router.post("/reading", status_code=201)
def record_engine_reading(
    payload: EngineEntry,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, payload.vehicle_id, current_user.id)
    src = "simulated" if payload.source == "simulated" else "manual"
    anom = engine_anomaly_detector.evaluate(
        payload.rpm,
        payload.coolant_temp_c,
        payload.vehicle_speed_kmh,
        payload.engine_load_pct,
        payload.battery_voltage,
    )
    rec = EngineReading(
        vehicle_id=vehicle.id,
        rpm=payload.rpm,
        coolant_temp_c=payload.coolant_temp_c,
        vehicle_speed_kmh=payload.vehicle_speed_kmh,
        engine_load_pct=payload.engine_load_pct,
        battery_voltage=payload.battery_voltage,
        anomaly_flag=anom["anomaly_flag"],
        anomaly_score=anom["anomaly_score"],
        anomaly_reason=anom["anomaly_reason"],
        source=src,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    if anom["anomaly_flag"]:
        create_alert(
            db=db,
            user_id=current_user.id,
            vehicle_id=vehicle.id,
            severity="critical" if payload.coolant_temp_c >= 108 else "warning",
            component="engine",
            title="Abnormal engine reading detected",
            message=f"{vehicle.name}: {anom['anomaly_reason']}",
            recommended_action="Inspect sensor trend and consult a qualified technician if issue repeats.",
            source=src,
            dedup_minutes=1,
        )

    evaluate_and_record_health(db, vehicle)
    return {"id": rec.id, **anom, "source": src, "recorded_at": rec.recorded_at.isoformat()}


@router.get("/dtc/catalog")
def dtc_catalog():
    return list_common_dtcs()


@router.get("/dtc/lookup/{code}")
def dtc_lookup(code: str):
    return lookup_dtc(code)


@router.post("/dtc", status_code=201)
def add_dtc(
    payload: DTCEntry,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, payload.vehicle_id, current_user.id)
    info = lookup_dtc(payload.code)
    src = "simulated" if payload.source == "simulated" else "manual"
    dtc = DiagnosticTroubleCode(
        vehicle_id=vehicle.id,
        code=info["code"],
        description=info["description"],
        severity=info["severity"],
        possible_causes=info["possible_causes"],
        recommended_action=info["recommended_action"],
        source=src,
        disclaimer=info["disclaimer"],
        is_active=True,
    )
    db.add(dtc)
    db.commit()
    db.refresh(dtc)

    create_alert(
        db=db,
        user_id=current_user.id,
        vehicle_id=vehicle.id,
        severity="critical" if info["severity"] == "critical" else "warning",
        component="engine",
        title=f"Engine DTC {info['code']} logged ({src})",
        message=f"{vehicle.name}: {info['description']}",
        recommended_action=info["recommended_action"],
        source=src,
        dedup_minutes=1,
    )
    evaluate_and_record_health(db, vehicle)
    return {
        "id": dtc.id,
        "code": dtc.code,
        "description": dtc.description,
        "severity": dtc.severity,
        "possible_causes": dtc.possible_causes,
        "recommended_action": dtc.recommended_action,
        "is_active": dtc.is_active,
        "source": dtc.source,
        "disclaimer": dtc.disclaimer,
        "detected_at": dtc.detected_at.isoformat(),
    }


@router.patch("/dtc/{dtc_id}/resolve")
def resolve_dtc(
    dtc_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dtc = (
        db.query(DiagnosticTroubleCode)
        .join(DiagnosticTroubleCode.vehicle)
        .filter(DiagnosticTroubleCode.id == dtc_id)
        .filter_by(user_id=current_user.id)
        .first()
    )
    if not dtc:
        raise HTTPException(status_code=404, detail="DTC record not found.")
    dtc.is_active = False
    dtc.resolved_at = datetime.now(timezone.utc)
    db.commit()
    evaluate_and_record_health(db, dtc.vehicle)
    return {"id": dtc.id, "is_active": False}


@router.post("/simulate")
def simulate_scenario(
    vehicle_id: int = Query(...),
    scenario: str = Query("normal"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    return run_simulation_scenario(db, vehicle, scenario)
