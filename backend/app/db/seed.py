"""Seed realistic sample data for instant zero-cost demonstration mode."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.ai.anomaly_detector import engine_anomaly_detector
from app.ai.dtc_knowledge import lookup_dtc
from app.core.security import hash_password
from app.db.models import (
    Alert,
    DiagnosticTroubleCode,
    EngineReading,
    MaintenanceRecord,
    OilReading,
    SensorReading,
    TyrePressureReading,
    User,
    Vehicle,
)
from app.services.alert_service import evaluate_and_record_health


def seed_demo_data(db: Session) -> None:
    if db.query(User).first() is not None:
        return

    now = datetime.now(timezone.utc)

    demo_user = User(
        full_name="Arjun Mehta",
        email="demo@autoguard.ai",
        hashed_password=hash_password("AutoGuard123!"),
        role="owner",
        operation_mode="simulation",
    )
    db.add(demo_user)
    db.commit()
    db.refresh(demo_user)

    vehicles_data = [
        {
            "name": "Apex Sedan GT",
            "make": "Honda",
            "model": "Civic RS",
            "year": 2023,
            "license_plate": "MH-12-AG-2026",
            "vin": "1HGCV1F14PA012345",
            "fuel_type": "Petrol",
            "vehicle_type": "Sedan",
            "odometer_km": 24850,
            "color": "Obsidian Blue",
            "recommended_psi_min": 31.0,
            "recommended_psi_max": 35.0,
            "speed_limit_kmh": 80.0,
            "oil_change_interval_km": 10000.0,
        },
        {
            "name": "TrailBlazer SUV",
            "make": "Hyundai",
            "model": "Creta SX",
            "year": 2022,
            "license_plate": "DL-08-EV-4410",
            "vin": "MALC381CLNM098765",
            "fuel_type": "Diesel",
            "vehicle_type": "SUV",
            "odometer_km": 41200,
            "color": "Titanium Gray",
            "recommended_psi_min": 32.0,
            "recommended_psi_max": 36.0,
            "speed_limit_kmh": 90.0,
            "oil_change_interval_km": 10000.0,
        },
        {
            "name": "CityPulse Hatch",
            "make": "Maruti Suzuki",
            "model": "Swift ZXi",
            "year": 2024,
            "license_plate": "KA-01-AG-7789",
            "vin": "MBHCZFB3SRA543210",
            "fuel_type": "Petrol",
            "vehicle_type": "Hatchback",
            "odometer_km": 9420,
            "color": "Pearl White",
            "recommended_psi_min": 30.0,
            "recommended_psi_max": 33.0,
            "speed_limit_kmh": 70.0,
            "oil_change_interval_km": 8000.0,
        },
    ]

    vehicles: list[Vehicle] = []
    for vd in vehicles_data:
        v = Vehicle(user_id=demo_user.id, **vd)
        db.add(v)
        vehicles.append(v)
    db.commit()
    for v in vehicles:
        db.refresh(v)

    # Historical telemetry for Vehicle 1 (Apex Sedan GT)
    v1 = vehicles[0]
    for i in range(10):
        ts = now - timedelta(days=9 - i)
        fl = 33.4 - (i * 0.25 if i < 8 else 2.2)
        db.add(
            TyrePressureReading(
                vehicle_id=v1.id,
                front_left_psi=round(fl, 1),
                front_right_psi=round(33.2 - i * 0.05, 1),
                rear_left_psi=round(33.5 - i * 0.04, 1),
                rear_right_psi=round(33.4 - i * 0.03, 1),
                overall_status="warning" if fl < 31.0 else "optimal",
                source="simulated",
                notes="Seeded demonstration history (simulated)",
                recorded_at=ts,
            )
        )
        oil_lvl = round(84.0 - i * 1.4, 1)
        db.add(
            OilReading(
                vehicle_id=v1.id,
                oil_level_pct=oil_lvl,
                oil_temp_c=round(90 + (i % 4) * 2.1, 1),
                oil_pressure_psi=round(44 - i * 0.3, 1),
                status="optimal",
                is_estimated=True,
                source="simulated",
                notes="Seeded demonstration history (simulated)",
                recorded_at=ts,
            )
        )
        rpm = 2250 + (i % 3) * 320
        coolant = 89.5 + (i % 4) * 1.8
        spd = 58 + (i % 5) * 6
        load = 38 + (i % 4) * 7
        batt = 14.0
        anom = engine_anomaly_detector.evaluate(rpm, coolant, spd, load, batt)
        db.add(
            EngineReading(
                vehicle_id=v1.id,
                rpm=rpm,
                coolant_temp_c=coolant,
                vehicle_speed_kmh=spd,
                engine_load_pct=load,
                battery_voltage=batt,
                anomaly_flag=anom["anomaly_flag"],
                anomaly_score=anom["anomaly_score"],
                anomaly_reason=anom["anomaly_reason"],
                source="simulated",
                recorded_at=ts,
            )
        )

    # Historical telemetry for Vehicle 2 (TrailBlazer SUV — has a DTC & low oil for contrast)
    v2 = vehicles[1]
    for i in range(6):
        ts = now - timedelta(days=5 - i)
        db.add(
            TyrePressureReading(
                vehicle_id=v2.id,
                front_left_psi=round(33.0 - i * 0.7, 1),
                front_right_psi=33.8,
                rear_left_psi=34.2,
                rear_right_psi=34.0,
                overall_status="warning" if i >= 4 else "optimal",
                source="simulated",
                recorded_at=ts,
            )
        )
        oil_lvl = round(58.0 - i * 4.5, 1)
        db.add(
            OilReading(
                vehicle_id=v2.id,
                oil_level_pct=oil_lvl,
                oil_temp_c=round(104 + i * 1.8, 1),
                oil_pressure_psi=round(32 - i * 1.4, 1),
                status="low" if oil_lvl < 45 else "optimal",
                is_estimated=True,
                source="simulated",
                recorded_at=ts,
            )
        )
        db.add(
            EngineReading(
                vehicle_id=v2.id,
                rpm=2950 + i * 110,
                coolant_temp_c=round(96 + i * 1.6, 1),
                vehicle_speed_kmh=68 + i * 4,
                engine_load_pct=58 + i * 4,
                battery_voltage=13.5,
                anomaly_flag=i >= 4,
                anomaly_score=round(28 + i * 9, 1),
                anomaly_reason="Coolant running slightly elevated during simulated heavy load." if i >= 4 else None,
                source="simulated",
                recorded_at=ts,
            )
        )

    dtc_info = lookup_dtc("P0171")
    db.add(
        DiagnosticTroubleCode(
            vehicle_id=v2.id,
            code=dtc_info["code"],
            description=dtc_info["description"],
            severity=dtc_info["severity"],
            possible_causes=dtc_info["possible_causes"],
            recommended_action=dtc_info["recommended_action"],
            source="simulated",
            is_active=True,
            detected_at=now - timedelta(days=1),
        )
    )

    # Vehicle 3 intentionally left with partial data (tyre + oil only) to demonstrate honest "insufficient data" handling!
    v3 = vehicles[2]
    db.add(
        TyrePressureReading(
            vehicle_id=v3.id,
            front_left_psi=31.5,
            front_right_psi=31.8,
            rear_left_psi=31.2,
            rear_right_psi=31.4,
            overall_status="optimal",
            source="simulated",
            recorded_at=now - timedelta(hours=6),
        )
    )
    db.add(
        OilReading(
            vehicle_id=v3.id,
            oil_level_pct=91.0,
            oil_temp_c=88.0,
            oil_pressure_psi=45.0,
            status="optimal",
            is_estimated=True,
            source="simulated",
            recorded_at=now - timedelta(hours=6),
        )
    )

    # Maintenance logs
    db.add_all(
        [
            MaintenanceRecord(
                vehicle_id=v1.id,
                service_type="Engine Oil & Filter Change",
                description="Full synthetic 5W-30 replacement and oil filter swap.",
                service_provider="AutoGuard Demo Garage",
                cost=4200,
                odometer_km=20000,
                service_date=now - timedelta(days=95),
                next_due_date=now + timedelta(days=90),
                next_due_km=30000,
                status="completed",
            ),
            MaintenanceRecord(
                vehicle_id=v1.id,
                service_type="Wheel Alignment & Balancing",
                description="4-wheel laser alignment and rotation.",
                service_provider="City Tyre Center",
                cost=1800,
                odometer_km=22500,
                service_date=now - timedelta(days=40),
                next_due_date=now + timedelta(days=140),
                next_due_km=32500,
                status="completed",
            ),
            MaintenanceRecord(
                vehicle_id=v2.id,
                service_type="Engine Oil & Filter Change",
                description="Scheduled diesel oil service approaching overdue threshold.",
                service_provider="Metro Motors Service",
                cost=5400,
                odometer_km=30200,
                service_date=now - timedelta(days=210),
                next_due_date=now - timedelta(days=15),
                next_due_km=40200,
                status="overdue",
            ),
        ]
    )

    # Seed initial alerts
    db.add_all(
        [
            Alert(
                user_id=demo_user.id,
                vehicle_id=v1.id,
                severity="warning",
                component="tyre",
                title="Front-Left tyre pressure is low",
                message="Apex Sedan GT: Front-Left tyre reads 29.0 PSI (recommended 31–35 PSI, simulated).",
                recommended_action="Inflate Front-Left tyre to 33 PSI and inspect tread for punctures.",
                source="simulated",
                is_read=False,
                created_at=now - timedelta(hours=3),
            ),
            Alert(
                user_id=demo_user.id,
                vehicle_id=v2.id,
                severity="critical",
                component="oil",
                title="Engine oil level is low (35%)",
                message="TrailBlazer SUV: Simulated oil level dropped to 35% and overdue oil service logged.",
                recommended_action="Complete oil & filter change immediately.",
                source="simulated",
                is_read=False,
                created_at=now - timedelta(hours=5),
            ),
            Alert(
                user_id=demo_user.id,
                vehicle_id=v2.id,
                severity="warning",
                component="engine",
                title="Simulated DTC P0171 active",
                message="TrailBlazer SUV: System Too Lean (Bank 1) — educational guidance only.",
                recommended_action="Inspect intake vacuum hoses and MAF sensor at next service.",
                source="simulated",
                is_read=True,
                created_at=now - timedelta(days=1),
            ),
        ]
    )

    # Sensor readings audit sample
    db.add(
        SensorReading(
            vehicle_id=v1.id,
            sensor_type="simulator",
            metric_name="coolant_temp",
            metric_value=91.3,
            unit="°C",
            source="simulated",
            is_estimated=True,
            recorded_at=now - timedelta(hours=1),
        )
    )
    db.commit()

    # Initial transparent health assessments for all 3 vehicles
    for v in vehicles:
        evaluate_and_record_health(db, v)
