from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.models import Alert, User, Vehicle
from app.db.session import get_db

router = APIRouter(prefix="/api/alerts", tags=["Alerts & Notifications"])


@router.get("")
def list_alerts(
    severity: Optional[str] = Query(None),
    component: Optional[str] = Query(None),
    unread_only: bool = Query(False),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Alert, Vehicle.name).join(Vehicle, Alert.vehicle_id == Vehicle.id).filter(Alert.user_id == current_user.id)
    if severity:
        q = q.filter(Alert.severity == severity.lower())
    if component:
        q = q.filter(Alert.component == component.lower())
    if unread_only:
        q = q.filter(Alert.is_read.is_(False))
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Alert.title.ilike(like)) | (Alert.message.ilike(like)))

    rows = q.order_by(Alert.created_at.desc()).limit(100).all()
    unread_count = (
        db.query(Alert).filter(Alert.user_id == current_user.id, Alert.is_read.is_(False)).count()
    )
    return {
        "unread_count": unread_count,
        "items": [
            {
                "id": a.id,
                "vehicle_id": a.vehicle_id,
                "vehicle_name": vname,
                "severity": a.severity,
                "component": a.component,
                "title": a.title,
                "message": a.message,
                "recommended_action": a.recommended_action,
                "is_read": a.is_read,
                "source": a.source,
                "created_at": a.created_at.isoformat(),
            }
            for a, vname in rows
        ],
    }


@router.patch("/{alert_id}/read")
def mark_read(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    alert = db.query(Alert).filter(Alert.id == alert_id, Alert.user_id == current_user.id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.is_read = not alert.is_read
    db.commit()
    return {"id": alert.id, "is_read": alert.is_read}


@router.post("/mark-all-read")
def mark_all_read(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    db.query(Alert).filter(Alert.user_id == current_user.id, Alert.is_read.is_(False)).update(
        {"is_read": True}
    )
    db.commit()
    return {"status": "ok"}


@router.delete("/{alert_id}", status_code=204)
def delete_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    alert = db.query(Alert).filter(Alert.id == alert_id, Alert.user_id == current_user.id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    db.delete(alert)
    db.commit()
    return None
