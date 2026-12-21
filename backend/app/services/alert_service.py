from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.db.models import Alert, HealthAssessment, Vehicle


def create_alert(
    db: Session,
    user_id: int,
    vehicle_id: int,
    severity: str,
    component: str,
    title: str,
    message: str,
    recommended_action: str,
    source: str = "system",
    dedup_minutes: int = 10,
) -> Alert | None:
    """Create an alert while avoiding duplicate spam for identical recent alerts."""
    if dedup_minutes > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=dedup_minutes)
        existing = (
            db.query(Alert)
            .filter(
                Alert.vehicle_id == vehicle_id,
                Alert.component == component,
                Alert.title == title,
                Alert.created_at >= cutoff,
            )
            .first()
        )
        if existing:
            return existing

    alert = Alert(
        user_id=user_id,
        vehicle_id=vehicle_id,
        severity=severity,
        component=component,
        title=title,
        message=message,
        recommended_action=recommended_action,
        source=source,
        is_read=False,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def evaluate_tyre_status(psi: float, pmin: float, pmax: float) -> str:
    if psi < pmin - 5 or psi > pmax + 5:
        return "critical"
    if psi < pmin or psi > pmax:
        return "warning"
    return "optimal"


def check_tyre_alerts(
    db: Session,
    vehicle: Vehicle,
    fl: float,
    fr: float,
    rl: float,
    rr: float,
    source: str,
) -> str:
    positions = {
        "Front-Left": fl,
        "Front-Right": fr,
        "Rear-Left": rl,
        "Rear-Right": rr,
    }
    worst = "optimal"
    pmin, pmax = vehicle.recommended_psi_min, vehicle.recommended_psi_max

    for label, psi in positions.items():
        st = evaluate_tyre_status(psi, pmin, pmax)
        if st == "critical":
            worst = "critical"
        elif st == "warning" and worst != "critical":
            worst = "warning"

        if st != "optimal":
            is_low = psi < pmin
            severity = "critical" if st == "critical" else "warning"
            direction = "low" if is_low else "high"
            create_alert(
                db=db,
                user_id=vehicle.user_id,
                vehicle_id=vehicle.id,
                severity=severity,
                component="tyre",
                title=f"{label} tyre pressure is {direction}",
                message=(
                    f"{vehicle.name}: {label} tyre reads {psi:.1f} PSI "
                    f"(recommended range {pmin:.0f}–{pmax:.0f} PSI, source: {source})."
                ),
                recommended_action=(
                    f"Inflate {label} tyre to {((pmin + pmax) / 2):.0f} PSI and inspect for leaks."
                    if is_low
                    else f"Release excess pressure from {label} tyre down to {((pmin + pmax) / 2):.0f} PSI."
                ),
                source=source,
                dedup_minutes=2,
            )
    return worst


def evaluate_and_record_health(db: Session, vehicle: Vehicle) -> HealthAssessment:
    from app.ai.health_scorer import compute_vehicle_health
    from app.db.models import (
        DamageInspection,
        DiagnosticTroubleCode,
        EngineReading,
        MaintenanceRecord,
        OilReading,
        TyrePressureReading,
        User,
    )

    owner = db.query(User).filter(User.id == vehicle.user_id).first()
    latest_engine = (
        db.query(EngineReading)
        .filter(EngineReading.vehicle_id == vehicle.id)
        .order_by(EngineReading.recorded_at.desc())
        .first()
    )
    latest_tyre = (
        db.query(TyrePressureReading)
        .filter(TyrePressureReading.vehicle_id == vehicle.id)
        .order_by(TyrePressureReading.recorded_at.desc())
        .first()
    )
    latest_oil = (
        db.query(OilReading)
        .filter(OilReading.vehicle_id == vehicle.id)
        .order_by(OilReading.recorded_at.desc())
        .first()
    )
    active_dtcs = (
        db.query(DiagnosticTroubleCode)
        .filter(DiagnosticTroubleCode.vehicle_id == vehicle.id, DiagnosticTroubleCode.is_active.is_(True))
        .all()
    )
    latest_damage = (
        db.query(DamageInspection)
        .filter(DamageInspection.vehicle_id == vehicle.id)
        .order_by(DamageInspection.created_at.desc())
        .first()
    )
    maint_records = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.vehicle_id == vehicle.id)
        .all()
    )

    result = compute_vehicle_health(
        vehicle=vehicle,
        owner=owner,
        latest_engine=latest_engine,
        latest_tyre=latest_tyre,
        latest_oil=latest_oil,
        active_dtcs=active_dtcs,
        latest_damage=latest_damage,
        maintenance_records=maint_records,
    )

    assessment = HealthAssessment(
        vehicle_id=vehicle.id,
        overall_score=result["overall_score"],
        category=result["category"],
        engine_score=result["engine_score"],
        tyre_score=result["tyre_score"],
        oil_score=result["oil_score"],
        exterior_score=result["exterior_score"],
        maintenance_score=result["maintenance_score"],
        data_completeness_pct=result["data_completeness_pct"],
        missing_modules_json=result["missing_modules"],
        scoring_breakdown_json=result["scoring_breakdown"],
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return assessment
