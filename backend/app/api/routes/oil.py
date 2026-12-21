from typing import Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.routes.vehicles import get_owned_vehicle
from app.core.security import get_current_user
from app.db.models import OilReading, User
from app.db.session import get_db
from app.services.alert_service import create_alert, evaluate_and_record_health
from app.services.simulator import run_simulation_scenario

router = APIRouter(prefix="/api/oil", tags=["Engine Oil Simulator"])


class OilEntry(BaseModel):
    vehicle_id: int
    oil_level_pct: float = Field(..., ge=0.0, le=100.0)
    oil_temp_c: Optional[float] = Field(None, ge=0.0, le=200.0)
    oil_pressure_psi: Optional[float] = Field(None, ge=0.0, le=120.0)
    source: str = "manual"
    notes: Optional[str] = None


def _serialize(r: OilReading) -> dict:
    return {
        "id": r.id,
        "vehicle_id": r.vehicle_id,
        "oil_level_pct": r.oil_level_pct,
        "oil_temp_c": r.oil_temp_c,
        "oil_pressure_psi": r.oil_pressure_psi,
        "status": r.status,
        "is_estimated": r.is_estimated,
        "source": r.source,
        "notes": r.notes,
        "recorded_at": r.recorded_at.isoformat(),
    }


@router.get("")
def get_oil_history(
    vehicle_id: int = Query(...),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    readings = (
        db.query(OilReading)
        .filter(OilReading.vehicle_id == vehicle.id)
        .order_by(OilReading.recorded_at.desc())
        .limit(limit)
        .all()
    )
    items = [_serialize(r) for r in readings]
    return {
        "vehicle_id": vehicle.id,
        "oil_change_interval_km": vehicle.oil_change_interval_km,
        "latest": items[0] if items else None,
        "history": list(reversed(items)),
        "disclaimer": (
            "Software simulation / manual entry only. Ordinary OBD-II interfaces do NOT expose "
            "engine oil level or chemical oil quality on most vehicles."
        ),
    }


@router.post("", status_code=201)
def record_oil(
    payload: OilEntry,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, payload.vehicle_id, current_user.id)
    src = "simulated" if payload.source == "simulated" else "manual"
    status = "critical" if payload.oil_level_pct < 25 else ("low" if payload.oil_level_pct < 45 else "optimal")

    rec = OilReading(
        vehicle_id=vehicle.id,
        oil_level_pct=payload.oil_level_pct,
        oil_temp_c=payload.oil_temp_c,
        oil_pressure_psi=payload.oil_pressure_psi,
        status=status,
        is_estimated=(src == "simulated"),
        source=src,
        notes=payload.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    if status != "optimal":
        create_alert(
            db=db,
            user_id=current_user.id,
            vehicle_id=vehicle.id,
            severity="critical" if status == "critical" else "warning",
            component="oil",
            title=f"Engine oil level is {status} ({payload.oil_level_pct:.0f}%)",
            message=f"{vehicle.name}: Oil level recorded at {payload.oil_level_pct:.0f}% ({src}).",
            recommended_action="Check physical dipstick, inspect for leaks, and top up/replace engine oil.",
            source=src,
            dedup_minutes=1,
        )
    if payload.oil_temp_c and payload.oil_temp_c >= 120:
        create_alert(
            db=db,
            user_id=current_user.id,
            vehicle_id=vehicle.id,
            severity="warning",
            component="oil",
            title=f"High oil temperature ({payload.oil_temp_c:.1f} °C)",
            message=f"{vehicle.name}: Oil temperature reached {payload.oil_temp_c:.1f} °C ({src}).",
            recommended_action="Reduce engine load and inspect cooling/oil condition.",
            source=src,
            dedup_minutes=1,
        )

    evaluate_and_record_health(db, vehicle)
    return _serialize(rec)


@router.post("/simulate")
def simulate_oil(
    vehicle_id: int = Query(...),
    scenario: str = Query("normal"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    return run_simulation_scenario(db, vehicle, "low_oil" if scenario == "low" else "normal")
