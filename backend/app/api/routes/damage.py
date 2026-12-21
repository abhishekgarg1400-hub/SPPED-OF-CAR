import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.ai.damage_detector import damage_detector
from app.api.routes.vehicles import get_owned_vehicle
from app.core.config import UPLOAD_DIR
from app.core.security import get_current_user
from app.db.models import DamageInspection, User
from app.db.session import get_db
from app.services.alert_service import create_alert, evaluate_and_record_health

router = APIRouter(prefix="/api/damage", tags=["AI Exterior Damage Detection"])

ALLOWED_IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


@router.post("/inspect")
async def inspect_damage(
    vehicle_id: int = Form(...),
    part_name: str = Form("Front Bumper"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    ext = Path(file.filename or "car.jpg").suffix.lower()
    if ext not in ALLOWED_IMG_EXTS:
        raise HTTPException(status_code=400, detail="Unsupported image format. Upload JPG, PNG, or WEBP.")
    content = await file.read()
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image exceeds 15 MB limit.")

    img_name = f"dmg_{uuid.uuid4().hex[:12]}{ext}"
    save_path = UPLOAD_DIR / img_name
    save_path.write_bytes(content)

    try:
        result = damage_detector.inspect_image(save_path, part_name=part_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    record = DamageInspection(
        vehicle_id=vehicle.id,
        part_name=part_name,
        image_url=f"/media/uploads/{img_name}",
        annotated_image_url=result["annotated_image_url"],
        damage_count=result["damage_count"],
        severity=result["severity"],
        detections_json=result["detections"],
        model_used=result["model_used"],
        summary=result["summary"],
        limitations_note=result["limitations_note"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    if result["damage_count"] > 0:
        sev = "critical" if result["severity"] == "severe" else "warning"
        create_alert(
            db=db,
            user_id=current_user.id,
            vehicle_id=vehicle.id,
            severity=sev,
            component="exterior",
            title=f"Visible exterior damage candidate on {part_name}",
            message=result["summary"],
            recommended_action="Physically verify highlighted regions; 2D images cannot confirm hidden structural damage.",
            source="vision_cv",
            dedup_minutes=0,
        )

    evaluate_and_record_health(db, vehicle)

    return {
        "id": record.id,
        "vehicle_id": record.vehicle_id,
        "image_url": record.image_url,
        "created_at": record.created_at.isoformat(),
        **result,
    }


@router.get("/history")
def damage_history(
    vehicle_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(DamageInspection).join(DamageInspection.vehicle).filter_by(user_id=current_user.id)
    if vehicle_id:
        q = q.filter(DamageInspection.vehicle_id == vehicle_id)
    items = q.order_by(DamageInspection.created_at.desc()).limit(30).all()
    return [
        {
            "id": d.id,
            "vehicle_id": d.vehicle_id,
            "part_name": d.part_name,
            "image_url": d.image_url,
            "annotated_image_url": d.annotated_image_url,
            "damage_count": d.damage_count,
            "severity": d.severity,
            "detections": d.detections_json,
            "model_used": d.model_used,
            "summary": d.summary,
            "limitations_note": d.limitations_note,
            "created_at": d.created_at.isoformat(),
        }
        for d in items
    ]


@router.delete("/{inspection_id}", status_code=204)
def delete_inspection(
    inspection_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = (
        db.query(DamageInspection)
        .join(DamageInspection.vehicle)
        .filter(DamageInspection.id == inspection_id)
        .filter_by(user_id=current_user.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    db.delete(rec)
    db.commit()
    return None
