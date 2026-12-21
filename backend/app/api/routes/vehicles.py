from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.models import HealthAssessment, User, Vehicle
from app.db.session import get_db

router = APIRouter(prefix="/api/vehicles", tags=["Vehicles"])


class VehicleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    make: str = Field(..., min_length=1, max_length=80)
    model: str = Field(..., min_length=1, max_length=80)
    year: int = Field(..., ge=1980, le=2030)
    license_plate: str = Field(..., min_length=2, max_length=32)
    vin: Optional[str] = None
    fuel_type: str = "Petrol"
    vehicle_type: str = "Sedan"
    odometer_km: float = Field(0.0, ge=0.0)
    color: str = "Graphite"
    recommended_psi_min: float = Field(30.0, ge=15.0, le=60.0)
    recommended_psi_max: float = Field(35.0, ge=15.0, le=65.0)
    speed_limit_kmh: float = Field(80.0, ge=20.0, le=200.0)
    oil_change_interval_km: float = Field(10000.0, ge=1000.0, le=40000.0)


class VehicleUpdate(BaseModel):
    name: Optional[str] = None
    odometer_km: Optional[float] = Field(None, ge=0.0)
    color: Optional[str] = None
    fuel_type: Optional[str] = None
    vehicle_type: Optional[str] = None
    recommended_psi_min: Optional[float] = Field(None, ge=15.0, le=60.0)
    recommended_psi_max: Optional[float] = Field(None, ge=15.0, le=65.0)
    speed_limit_kmh: Optional[float] = Field(None, ge=20.0, le=200.0)
    oil_change_interval_km: Optional[float] = Field(None, ge=1000.0, le=40000.0)


def get_owned_vehicle(db: Session, vehicle_id: int, user_id: int) -> Vehicle:
    vehicle = (
        db.query(Vehicle)
        .filter(Vehicle.id == vehicle_id, Vehicle.user_id == user_id)
        .first()
    )
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found.")
    return vehicle


def serialize_vehicle(db: Session, v: Vehicle) -> dict:
    latest_h = (
        db.query(HealthAssessment)
        .filter(HealthAssessment.vehicle_id == v.id)
        .order_by(HealthAssessment.created_at.desc())
        .first()
    )
    return {
        "id": v.id,
        "name": v.name,
        "make": v.make,
        "model": v.model,
        "year": v.year,
        "license_plate": v.license_plate,
        "vin": v.vin,
        "fuel_type": v.fuel_type,
        "vehicle_type": v.vehicle_type,
        "odometer_km": v.odometer_km,
        "color": v.color,
        "recommended_psi_min": v.recommended_psi_min,
        "recommended_psi_max": v.recommended_psi_max,
        "speed_limit_kmh": v.speed_limit_kmh,
        "oil_change_interval_km": v.oil_change_interval_km,
        "latest_health_score": latest_h.overall_score if latest_h else None,
        "latest_health_category": latest_h.category if latest_h else "Insufficient Data",
        "data_completeness_pct": latest_h.data_completeness_pct if latest_h else 0.0,
        "created_at": v.created_at.isoformat() if v.created_at else None,
    }


@router.get("")
def list_vehicles(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    items = (
        db.query(Vehicle)
        .filter(Vehicle.user_id == current_user.id)
        .order_by(Vehicle.created_at.asc())
        .all()
    )
    return [serialize_vehicle(db, v) for v in items]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_vehicle(
    payload: VehicleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    plate = payload.license_plate.strip().upper()
    if db.query(Vehicle).filter(Vehicle.license_plate == plate).first():
        raise HTTPException(status_code=400, detail="A vehicle with this license plate already exists.")
    if payload.recommended_psi_min >= payload.recommended_psi_max:
        raise HTTPException(status_code=400, detail="Minimum PSI must be less than maximum PSI.")
    v = Vehicle(
        user_id=current_user.id,
        name=payload.name.strip(),
        make=payload.make.strip(),
        model=payload.model.strip(),
        year=payload.year,
        license_plate=plate,
        vin=payload.vin,
        fuel_type=payload.fuel_type,
        vehicle_type=payload.vehicle_type,
        odometer_km=payload.odometer_km,
        color=payload.color,
        recommended_psi_min=payload.recommended_psi_min,
        recommended_psi_max=payload.recommended_psi_max,
        speed_limit_kmh=payload.speed_limit_kmh,
        oil_change_interval_km=payload.oil_change_interval_km,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return serialize_vehicle(db, v)


@router.get("/{vehicle_id}")
def get_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    v = get_owned_vehicle(db, vehicle_id, current_user.id)
    return serialize_vehicle(db, v)


@router.put("/{vehicle_id}")
def update_vehicle(
    vehicle_id: int,
    payload: VehicleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    v = get_owned_vehicle(db, vehicle_id, current_user.id)
    data = payload.model_dump(exclude_unset=True)
    for key, val in data.items():
        setattr(v, key, val)
    if v.recommended_psi_min >= v.recommended_psi_max:
        raise HTTPException(status_code=400, detail="Minimum PSI must be less than maximum PSI.")
    db.commit()
    db.refresh(v)
    return serialize_vehicle(db, v)


@router.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    v = get_owned_vehicle(db, vehicle_id, current_user.id)
    db.delete(v)
    db.commit()
    return None
