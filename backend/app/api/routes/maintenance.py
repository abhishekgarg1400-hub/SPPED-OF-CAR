from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.routes.vehicles import get_owned_vehicle
from app.core.security import get_current_user
from app.db.models import MaintenanceRecord, User
from app.db.session import get_db
from app.services.alert_service import create_alert, evaluate_and_record_health

router = APIRouter(prefix="/api/maintenance", tags=["Maintenance History"])


class MaintenanceCreate(BaseModel):
    vehicle_id: int
    service_type: str = Field(..., min_length=2, max_length=80)
    description: str = ""
    service_provider: Optional[str] = None
    cost: float = Field(0.0, ge=0.0)
    odometer_km: float = Field(0.0, ge=0.0)
    service_date: Optional[str] = None
    next_due_date: Optional[str] = None
    next_due_km: Optional[float] = None
    status: str = "completed"


def _parse_dt(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    try:
        return datetime.fromisoformat(val.replace("Z", "+00:00"))
    except ValueError:
        return None


def _serialize(m: MaintenanceRecord) -> dict:
    return {
        "id": m.id,
        "vehicle_id": m.vehicle_id,
        "service_type": m.service_type,
        "description": m.description,
        "service_provider": m.service_provider,
        "cost": m.cost,
        "odometer_km": m.odometer_km,
        "service_date": m.service_date.isoformat() if m.service_date else None,
        "next_due_date": m.next_due_date.isoformat() if m.next_due_date else None,
        "next_due_km": m.next_due_km,
        "status": m.status,
    }


@router.get("")
def list_maintenance(
    vehicle_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    records = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.vehicle_id == vehicle.id)
        .order_by(MaintenanceRecord.service_date.desc())
        .all()
    )
    total_cost = round(sum(r.cost for r in records), 2)
    overdue_count = sum(1 for r in records if r.status == "overdue")
    return {
        "vehicle_id": vehicle.id,
        "total_cost": total_cost,
        "overdue_count": overdue_count,
        "items": [_serialize(r) for r in records],
    }


@router.post("", status_code=201)
def create_maintenance(
    payload: MaintenanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, payload.vehicle_id, current_user.id)
    rec = MaintenanceRecord(
        vehicle_id=vehicle.id,
        service_type=payload.service_type.strip(),
        description=payload.description.strip(),
        service_provider=payload.service_provider,
        cost=payload.cost,
        odometer_km=payload.odometer_km,
        service_date=_parse_dt(payload.service_date) or datetime.now(timezone.utc),
        next_due_date=_parse_dt(payload.next_due_date),
        next_due_km=payload.next_due_km,
        status=payload.status,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    if rec.status == "overdue":
        create_alert(
            db=db,
            user_id=current_user.id,
            vehicle_id=vehicle.id,
            severity="warning",
            component="maintenance",
            title=f"Maintenance overdue: {rec.service_type}",
            message=f"{vehicle.name}: '{rec.service_type}' is marked overdue at {rec.odometer_km:,.0f} km.",
            recommended_action="Schedule service soon to preserve vehicle reliability.",
            source="manual",
            dedup_minutes=2,
        )
    evaluate_and_record_health(db, vehicle)
    return _serialize(rec)


@router.patch("/{record_id}/status")
def update_status(
    record_id: int,
    status: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = (
        db.query(MaintenanceRecord)
        .join(MaintenanceRecord.vehicle)
        .filter(MaintenanceRecord.id == record_id)
        .filter_by(user_id=current_user.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Maintenance record not found.")
    rec.status = status
    db.commit()
    evaluate_and_record_health(db, rec.vehicle)
    return _serialize(rec)


@router.delete("/{record_id}", status_code=204)
def delete_maintenance(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = (
        db.query(MaintenanceRecord)
        .join(MaintenanceRecord.vehicle)
        .filter(MaintenanceRecord.id == record_id)
        .filter_by(user_id=current_user.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Maintenance record not found.")
    vehicle = rec.vehicle
    db.delete(rec)
    db.commit()
    evaluate_and_record_health(db, vehicle)
    return None
