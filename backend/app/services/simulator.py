"""Realistic Zero-Cost Sensor Simulator for Testing & Live Demonstrations."""

from __future__ import annotations

import random
from sqlalchemy.orm import Session

from app.ai.anomaly_detector import engine_anomaly_detector
from app.ai.dtc_knowledge import lookup_dtc
from app.db.models import (
    DiagnosticTroubleCode,
    EngineReading,
    OilReading,
    SensorReading,
    TyrePressureReading,
    Vehicle,
)
from app.services.alert_service import check_tyre_alerts, create_alert, evaluate_and_record_health


def run_simulation_scenario(db: Session, vehicle: Vehicle, scenario: str = "normal") -> dict:
    """
    Generates clearly labeled simulated telemetry for a selected scenario:
    - normal: healthy highway/city driving readings
    - low_tyre: front-left tyre pressure drops significantly below threshold
    - high_tyre: rear tyres over-inflated
    - low_oil: engine oil level drops below 30%
    - overheat: coolant temperature spikes above 109°C with DTC P0217
    - overspeed: simulated speed exceeds vehicle speed limit
    - engine_fault: injects DTC P0300 and anomalous RPM/load
    """
    scenario = scenario.lower().strip()
    pmin, pmax = vehicle.recommended_psi_min, vehicle.recommended_psi_max
    target_psi = (pmin + pmax) / 2.0

    fl = round(target_psi + random.uniform(-0.8, 0.8), 1)
    fr = round(target_psi + random.uniform(-0.8, 0.8), 1)
    rl = round(target_psi + random.uniform(-0.8, 0.8), 1)
    rr = round(target_psi + random.uniform(-0.8, 0.8), 1)

    oil_pct = round(random.uniform(72, 92), 1)
    oil_temp = round(random.uniform(86, 100), 1)
    oil_press = round(random.uniform(36, 52), 1)

    rpm = round(random.uniform(1900, 2900), 0)
    coolant = round(random.uniform(87, 94), 1)
    speed = round(random.uniform(42, min(72, vehicle.speed_limit_kmh - 6)), 1)
    load = round(random.uniform(28, 48), 1)
    battery = round(random.uniform(13.7, 14.3), 2)

    injected_dtc = None

    if scenario == "low_tyre":
        fl = round(max(18.0, pmin - 7.5), 1)
    elif scenario == "high_tyre":
        rl = round(pmax + 7.2, 1)
        rr = round(pmax + 6.4, 1)
    elif scenario == "low_oil":
        oil_pct = round(random.uniform(16, 24), 1)
        oil_temp = round(random.uniform(112, 122), 1)
        oil_press = round(random.uniform(14, 21), 1)
    elif scenario == "overheat":
        coolant = round(random.uniform(110, 117), 1)
        rpm = round(random.uniform(3400, 4400), 0)
        load = round(random.uniform(76, 90), 1)
        injected_dtc = "P0217"
    elif scenario == "overspeed":
        speed = round(vehicle.speed_limit_kmh + random.uniform(18, 34), 1)
        rpm = round(random.uniform(4100, 5100), 0)
        load = round(random.uniform(68, 82), 1)
    elif scenario == "engine_fault":
        rpm = round(random.uniform(540, 680), 0)
        load = round(random.uniform(84, 94), 1)
        battery = round(random.uniform(11.6, 11.9), 2)
        injected_dtc = "P0300"

    # Record tyres
    tyre_status = check_tyre_alerts(db, vehicle, fl, fr, rl, rr, source="simulated")
    tyre_rec = TyrePressureReading(
        vehicle_id=vehicle.id,
        front_left_psi=fl,
        front_right_psi=fr,
        rear_left_psi=rl,
        rear_right_psi=rr,
        overall_status=tyre_status,
        source="simulated",
        notes=f"Simulated scenario: {scenario}",
    )
    db.add(tyre_rec)

    # Record oil
    oil_status = "critical" if oil_pct < 25 else ("low" if oil_pct < 45 else "optimal")
    oil_rec = OilReading(
        vehicle_id=vehicle.id,
        oil_level_pct=oil_pct,
        oil_temp_c=oil_temp,
        oil_pressure_psi=oil_press,
        status=oil_status,
        is_estimated=True,
        source="simulated",
        notes=f"Simulated reading ({scenario}) — not measured from a physical oil sensor.",
    )
    db.add(oil_rec)
    if oil_status != "optimal":
        create_alert(
            db=db,
            user_id=vehicle.user_id,
            vehicle_id=vehicle.id,
            severity="critical" if oil_status == "critical" else "warning",
            component="oil",
            title=f"Engine oil level is {oil_status} ({oil_pct:.0f}%)",
            message=f"{vehicle.name}: Simulated oil level dropped to {oil_pct:.0f}% (oil temp {oil_temp:.1f} °C).",
            recommended_action="Check physical oil dipstick in a real vehicle and top up/change oil promptly.",
            source="simulated",
            dedup_minutes=1,
        )

    # Record engine reading + IsolationForest anomaly check
    anom = engine_anomaly_detector.evaluate(rpm, coolant, speed, load, battery)
    eng_rec = EngineReading(
        vehicle_id=vehicle.id,
        rpm=rpm,
        coolant_temp_c=coolant,
        vehicle_speed_kmh=speed,
        engine_load_pct=load,
        battery_voltage=battery,
        anomaly_flag=anom["anomaly_flag"],
        anomaly_score=anom["anomaly_score"],
        anomaly_reason=anom["anomaly_reason"],
        source="simulated",
    )
    db.add(eng_rec)

    if coolant >= 102:
        create_alert(
            db=db,
            user_id=vehicle.user_id,
            vehicle_id=vehicle.id,
            severity="critical" if coolant >= 108 else "warning",
            component="engine",
            title=f"Engine coolant temperature high ({coolant:.1f} °C)",
            message=f"{vehicle.name}: Simulated coolant temp reached {coolant:.1f} °C.",
            recommended_action="Pull over safely if overheating persists and inspect coolant level & cooling fan.",
            source="simulated",
            dedup_minutes=1,
        )
    elif anom["anomaly_flag"]:
        create_alert(
            db=db,
            user_id=vehicle.user_id,
            vehicle_id=vehicle.id,
            severity="warning",
            component="engine",
            title="Abnormal engine telemetry detected (ML)",
            message=f"{vehicle.name}: {anom['anomaly_reason']}",
            recommended_action="Review engine diagnostics and inspect affected readings.",
            source="simulated",
            dedup_minutes=1,
        )

    if speed > vehicle.speed_limit_kmh:
        create_alert(
            db=db,
            user_id=vehicle.user_id,
            vehicle_id=vehicle.id,
            severity="warning",
            component="speed",
            title=f"Overspeed detected ({speed:.0f} km/h)",
            message=f"{vehicle.name} simulated speed {speed:.1f} km/h exceeded limit {vehicle.speed_limit_kmh:.0f} km/h.",
            recommended_action="Reduce speed to remain within configured safety limit.",
            source="simulated",
            dedup_minutes=1,
        )

    # Generic sensor_readings audit log
    for metric, val, unit in (
        ("rpm", rpm, "RPM"),
        ("coolant_temp", coolant, "°C"),
        ("speed", speed, "km/h"),
        ("oil_level", oil_pct, "%"),
        ("tyre_fl", fl, "PSI"),
    ):
        db.add(
            SensorReading(
                vehicle_id=vehicle.id,
                sensor_type="simulator",
                metric_name=metric,
                metric_value=val,
                unit=unit,
                source="simulated",
                is_estimated=True,
            )
        )

    if injected_dtc:
        existing_dtc = (
            db.query(DiagnosticTroubleCode)
            .filter(
                DiagnosticTroubleCode.vehicle_id == vehicle.id,
                DiagnosticTroubleCode.code == injected_dtc,
                DiagnosticTroubleCode.is_active.is_(True),
            )
            .first()
        )
        if not existing_dtc:
            info = lookup_dtc(injected_dtc)
            db.add(
                DiagnosticTroubleCode(
                    vehicle_id=vehicle.id,
                    code=info["code"],
                    description=info["description"],
                    severity=info["severity"],
                    possible_causes=info["possible_causes"],
                    recommended_action=info["recommended_action"],
                    source="simulated",
                    is_active=True,
                )
            )
            create_alert(
                db=db,
                user_id=vehicle.user_id,
                vehicle_id=vehicle.id,
                severity="critical" if info["severity"] == "critical" else "warning",
                component="engine",
                title=f"Simulated DTC fault {info['code']} detected",
                message=f"{vehicle.name}: {info['description']}",
                recommended_action=info["recommended_action"],
                source="simulated",
                dedup_minutes=1,
            )

    db.commit()
    assessment = evaluate_and_record_health(db, vehicle)

    return {
        "scenario": scenario,
        "source": "simulated",
        "tyre": {"fl": fl, "fr": fr, "rl": rl, "rr": rr, "status": tyre_status},
        "oil": {"level_pct": oil_pct, "temp_c": oil_temp, "pressure_psi": oil_press, "status": oil_status},
        "engine": {
            "rpm": rpm,
            "coolant_temp_c": coolant,
            "speed_kmh": speed,
            "load_pct": load,
            "battery_voltage": battery,
            **anom,
        },
        "injected_dtc": injected_dtc,
        "health_score": assessment.overall_score,
        "health_category": assessment.category,
    }
