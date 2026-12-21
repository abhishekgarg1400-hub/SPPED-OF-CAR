from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.vehicles import get_owned_vehicle
from app.core.security import get_current_user
from app.db.models import HealthAssessment, User
from app.db.session import get_db
from app.services.alert_service import evaluate_and_record_health

router = APIRouter(prefix="/api/health", tags=["AI Vehicle Health Score"])


def _serialize(h: HealthAssessment) -> dict:
    return {
        "id": h.id,
        "vehicle_id": h.vehicle_id,
        "overall_score": h.overall_score,
        "category": h.category,
        "engine_score": h.engine_score,
        "tyre_score": h.tyre_score,
        "oil_score": h.oil_score,
        "exterior_score": h.exterior_score,
        "maintenance_score": h.maintenance_score,
        "data_completeness_pct": h.data_completeness_pct,
        "missing_modules": h.missing_modules_json,
        "scoring_breakdown": h.scoring_breakdown_json,
        "created_at": h.created_at.isoformat(),
    }


@router.get("")
def get_health_assessment(
    vehicle_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    history = (
        db.query(HealthAssessment)
        .filter(HealthAssessment.vehicle_id == vehicle.id)
        .order_by(HealthAssessment.created_at.desc())
        .limit(15)
        .all()
    )
    if not history:
        latest = evaluate_and_record_health(db, vehicle)
        history = [latest]
    return {
        "vehicle_id": vehicle.id,
        "latest": _serialize(history[0]),
        "history": [_serialize(h) for h in reversed(history)],
    }


@router.post("/recalculate")
def recalculate_health(
    vehicle_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    assessment = evaluate_and_record_health(db, vehicle)
    return _serialize(assessment)
