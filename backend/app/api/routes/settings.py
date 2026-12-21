from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.damage_detector import damage_detector
from app.ai.speed_detector import speed_detector
from app.core.security import get_current_user
from app.db.models import User, Vehicle
from app.db.session import get_db
from app.services.alert_service import evaluate_and_record_health

router = APIRouter(prefix="/api/settings", tags=["Settings"])


class SettingsUpdate(BaseModel):
    full_name: str | None = None
    alert_email_enabled: bool | None = None
    speed_alert_threshold_offset: float | None = Field(None, ge=0.0, le=30.0)
    weight_engine: float | None = Field(None, ge=0.0, le=100.0)
    weight_tyre: float | None = Field(None, ge=0.0, le=100.0)
    weight_oil: float | None = Field(None, ge=0.0, le=100.0)
    weight_exterior: float | None = Field(None, ge=0.0, le=100.0)
    weight_maintenance: float | None = Field(None, ge=0.0, le=100.0)


@router.get("")
def get_settings(current_user: User = Depends(get_current_user)):
    speed_status = speed_detector.get_status()
    return {
        "full_name": current_user.full_name,
        "email": current_user.email,
        "operation_mode": "simulation",
        "zero_cost_mode": True,
        "alert_email_enabled": current_user.alert_email_enabled,
        "speed_alert_threshold_offset": current_user.speed_alert_threshold_offset,
        "weights": {
            "engine": current_user.weight_engine,
            "tyre": current_user.weight_tyre,
            "oil": current_user.weight_oil,
            "exterior": current_user.weight_exterior,
            "maintenance": current_user.weight_maintenance,
        },
        "ai_engines": {
            "speed_detection": speed_status,
            "damage_detection": {
                "model_used": damage_detector.model_name,
            },
            "anomaly_detection": {
                "model_used": "scikit-learn IsolationForest (local CPU)",
            },
        },
    }


@router.put("")
def update_settings(
    payload: SettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(current_user, k, v)
    weight_sum = (
        current_user.weight_engine
        + current_user.weight_tyre
        + current_user.weight_oil
        + current_user.weight_exterior
        + current_user.weight_maintenance
    )
    if weight_sum <= 0:
        raise HTTPException(status_code=400, detail="Health score weights must sum to a positive number.")
    db.commit()
    db.refresh(current_user)

    # Recalculate assessments for all user vehicles using updated weights
    vehicles = db.query(Vehicle).filter(Vehicle.user_id == current_user.id).all()
    for v in vehicles:
        evaluate_and_record_health(db, v)

    return {
        "status": "updated",
        "weights": {
            "engine": current_user.weight_engine,
            "tyre": current_user.weight_tyre,
            "oil": current_user.weight_oil,
            "exterior": current_user.weight_exterior,
            "maintenance": current_user.weight_maintenance,
        },
        "weight_sum": round(weight_sum, 1),
    }
