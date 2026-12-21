from typing import Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.routes.vehicles import get_owned_vehicle
from app.core.security import get_current_user
from app.db.models import TyrePressureReading, User
from app.db.session import get_db
from app.services.alert_service import check_tyre_alerts, evaluate_and_record_health, evaluate_tyre_status
from app.services.simulator import run_simulation_scenario

router = APIRouter(prefix="/api/tyres", tags=["Tyre Monitoring Simulator"])


class TyreEntry(BaseModel):
    vehicle_id: int
    front_left_psi: float = Field(..., ge=5.0, le=80.0)
    front_right_psi: float = Field(..., ge=5.0, le=80.0)
    rear_left_psi: float = Field(..., ge=5.0, le=80.0)
    rear_right_psi: float = Field(..., ge=5.0, le=80.0)
    source: str = "manual"
    notes: Optional[str] = None


def _serialize(r: TyrePressureReading, pmin: float, pmax: float) -> dict:
    return {
        "id": r.id,
        "vehicle_id": r.vehicle_id,
        "front_left_psi": r.front_left_psi,
        "front_right_psi": r.front_right_psi,
        "rear_left_psi": r.rear_left_psi,
        "rear_right_psi": r.rear_right_psi,
        "statuses": {
            "front_left": evaluate_tyre_status(r.front_left_psi, pmin, pmax),
            "front_right": evaluate_tyre_status(r.front_right_psi, pmin, pmax),
            "rear_left": evaluate_tyre_status(r.rear_left_psi, pmin, pmax),
            "rear_right": evaluate_tyre_status(r.rear_right_psi, pmin, pmax),
        },
        "overall_status": r.overall_status,
        "source": r.source,
        "notes": r.notes,
        "recorded_at": r.recorded_at.isoformat(),
    }


@router.get("")
def get_tyre_history(
    vehicle_id: int = Query(...),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    readings = (
        db.query(TyrePressureReading)
        .filter(TyrePressureReading.vehicle_id == vehicle.id)
        .order_by(TyrePressureReading.recorded_at.desc())
        .limit(limit)
        .all()
    )
    items = [_serialize(r, vehicle.recommended_psi_min, vehicle.recommended_psi_max) for r in readings]
    return {
        "vehicle_id": vehicle.id,
        "recommended_psi_min": vehicle.recommended_psi_min,
        "recommended_psi_max": vehicle.recommended_psi_max,
        "latest": items[0] if items else None,
        "history": list(reversed(items)),
        "provenance_note": "Zero-cost software demonstration: readings are clearly tagged as simulated or manual entry.",
    }


@router.post("", status_code=201)
def record_tyre_reading(
    payload: TyreEntry,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, payload.vehicle_id, current_user.id)
    src = "simulated" if payload.source == "simulated" else "manual"
    overall = check_tyre_alerts(
        db,
        vehicle,
        payload.front_left_psi,
        payload.front_right_psi,
        payload.rear_left_psi,
        payload.rear_right_psi,
        source=src,
    )
    rec = TyrePressureReading(
        vehicle_id=vehicle.id,
        front_left_psi=payload.front_left_psi,
        front_right_psi=payload.front_right_psi,
        rear_left_psi=payload.rear_left_psi,
        rear_right_psi=payload.rear_right_psi,
        overall_status=overall,
        source=src,
        notes=payload.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    evaluate_and_record_health(db, vehicle)
    return _serialize(rec, vehicle.recommended_psi_min, vehicle.recommended_psi_max)


@router.post("/simulate")
def simulate_tyre(
    vehicle_id: int = Query(...),
    scenario: str = Query("normal"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    allowed = {"normal": "normal", "low": "low_tyre", "high": "high_tyre"}
    return run_simulation_scenario(db, vehicle, allowed.get(scenario, "normal"))
