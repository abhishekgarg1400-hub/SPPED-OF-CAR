import math
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.ai.speed_detector import speed_detector
from app.api.routes.vehicles import get_owned_vehicle
from app.core.config import UPLOAD_DIR
from app.core.security import get_current_user
from app.db.models import SpeedSession, User
from app.db.session import get_db
from app.services.alert_service import create_alert

router = APIRouter(prefix="/api/speed", tags=["AI Speed Detection"])

ALLOWED_VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


@router.get("/engine-status")
def engine_status():
    return speed_detector.get_status()


@router.post("/preview")
async def upload_preview_video(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    ext = Path(file.filename or "video.mp4").suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise HTTPException(status_code=400, detail=f"Unsupported video format ({ext}). Use MP4, AVI, MOV, MKV, or WEBM.")
    token = f"vid_{uuid.uuid4().hex[:12]}{ext}"
    save_path = UPLOAD_DIR / token
    content = await file.read()
    if len(content) > 80 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Video exceeds 80 MB local demo upload limit.")
    save_path.write_bytes(content)

    try:
        meta = speed_detector.extract_preview_frame(save_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {"video_token": token, **meta}


@router.post("/demo-video")
def generate_demo_video(current_user: User = Depends(get_current_user)):
    token = f"demo_traffic_{uuid.uuid4().hex[:8]}.mp4"
    save_path = UPLOAD_DIR / token
    speed_detector.generate_demo_traffic_video(save_path)
    meta = speed_detector.extract_preview_frame(save_path)
    return {
        "video_token": token,
        "suggested_calibration": {
            "x1": 200,
            "y1": 105,
            "x2": 400,
            "y2": 105,
            "reference_distance_m": 10.0,
        },
        "note": "Synthetic demo traffic clip generated locally (200 px = 10 meters).",
        **meta,
    }


@router.post("/analyze")
def analyze_video(
    vehicle_id: int = Form(...),
    video_token: str = Form(...),
    speed_limit_kmh: float = Form(80.0),
    reference_distance_m: Optional[float] = Form(None),
    cal_x1: Optional[float] = Form(None),
    cal_y1: Optional[float] = Form(None),
    cal_x2: Optional[float] = Form(None),
    cal_y2: Optional[float] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = get_owned_vehicle(db, vehicle_id, current_user.id)
    # Prevent path traversal
    safe_name = Path(video_token).name
    video_path = UPLOAD_DIR / safe_name
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Uploaded video token not found. Upload again.")

    ref_pixels: Optional[float] = None
    cal_line: Optional[tuple[int, int, int, int]] = None
    if all(v is not None for v in (cal_x1, cal_y1, cal_x2, cal_y2)):
        dx = float(cal_x2) - float(cal_x1)
        dy = float(cal_y2) - float(cal_y1)
        dist = math.hypot(dx, dy)
        if dist >= 10.0:
            ref_pixels = dist
            cal_line = (int(cal_x1), int(cal_y1), int(cal_x2), int(cal_y2))

    try:
        result = speed_detector.process_video(
            video_path=video_path,
            speed_limit_kmh=speed_limit_kmh,
            reference_distance_m=reference_distance_m,
            reference_pixels=ref_pixels,
            calibration_line=cal_line,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    session = SpeedSession(
        vehicle_id=vehicle.id,
        source_type=result["source_type"],
        is_calibrated=result["is_calibrated"],
        reference_distance_m=result["reference_distance_m"],
        pixels_per_meter=result["pixels_per_meter"],
        speed_limit_kmh=speed_limit_kmh,
        vehicles_detected=result["vehicles_detected"],
        overspeed_count=result["overspeed_count"],
        max_speed_kmh=result["max_speed_kmh"],
        avg_speed_kmh=result["avg_speed_kmh"],
        model_used=result["model_used"],
        preview_image_url=result["preview_image_url"],
        annotated_video_url=result["annotated_video_url"],
        detections_json=result["detections"],
        notes=result["accuracy_note"],
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    if result["overspeed_count"] > 0 and result["is_calibrated"]:
        create_alert(
            db=db,
            user_id=current_user.id,
            vehicle_id=vehicle.id,
            severity="warning",
            component="speed",
            title=f"Overspeed detected ({result['overspeed_count']} vehicle(s))",
            message=(
                f"Calibrated video analysis detected {result['overspeed_count']} vehicle(s) exceeding "
                f"{speed_limit_kmh:.0f} km/h (max estimate: {result['max_speed_kmh']:.1f} km/h)."
            ),
            recommended_action="Review annotated speed detection snapshot and verify camera calibration against ground truth.",
            source="video_calibrated",
            dedup_minutes=0,
        )

    return {"id": session.id, "created_at": session.created_at.isoformat(), **result}


@router.get("/sessions")
def list_sessions(
    vehicle_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(SpeedSession).join(SpeedSession.vehicle).filter_by(user_id=current_user.id)
    if vehicle_id:
        q = q.filter(SpeedSession.vehicle_id == vehicle_id)
    items = q.order_by(SpeedSession.created_at.desc()).limit(25).all()
    return [
        {
            "id": s.id,
            "vehicle_id": s.vehicle_id,
            "source_type": s.source_type,
            "is_calibrated": s.is_calibrated,
            "reference_distance_m": s.reference_distance_m,
            "pixels_per_meter": s.pixels_per_meter,
            "speed_limit_kmh": s.speed_limit_kmh,
            "vehicles_detected": s.vehicles_detected,
            "overspeed_count": s.overspeed_count,
            "max_speed_kmh": s.max_speed_kmh,
            "avg_speed_kmh": s.avg_speed_kmh,
            "model_used": s.model_used,
            "preview_image_url": s.preview_image_url,
            "annotated_video_url": s.annotated_video_url,
            "detections": s.detections_json,
            "notes": s.notes,
            "created_at": s.created_at.isoformat(),
        }
        for s in items
    ]
