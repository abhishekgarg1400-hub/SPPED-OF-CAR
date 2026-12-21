from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="owner")
    operation_mode: Mapped[str] = mapped_column(String(32), default="simulation")
    alert_email_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    speed_alert_threshold_offset: Mapped[float] = mapped_column(Float, default=0.0)
    # Configurable transparent health weights
    weight_engine: Mapped[float] = mapped_column(Float, default=28.0)
    weight_tyre: Mapped[float] = mapped_column(Float, default=22.0)
    weight_oil: Mapped[float] = mapped_column(Float, default=18.0)
    weight_exterior: Mapped[float] = mapped_column(Float, default=17.0)
    weight_maintenance: Mapped[float] = mapped_column(Float, default=15.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    vehicles: Mapped[list["Vehicle"]] = relationship(
        "Vehicle", back_populates="owner", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        "Alert", back_populates="user", cascade="all, delete-orphan"
    )


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    make: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    license_plate: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    vin: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    fuel_type: Mapped[str] = mapped_column(String(32), default="Petrol")
    vehicle_type: Mapped[str] = mapped_column(String(32), default="Sedan")
    odometer_km: Mapped[float] = mapped_column(Float, default=0.0)
    color: Mapped[str] = mapped_column(String(40), default="Graphite")
    # Configurable per-vehicle thresholds
    recommended_psi_min: Mapped[float] = mapped_column(Float, default=30.0)
    recommended_psi_max: Mapped[float] = mapped_column(Float, default=35.0)
    speed_limit_kmh: Mapped[float] = mapped_column(Float, default=80.0)
    oil_change_interval_km: Mapped[float] = mapped_column(Float, default=10000.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    owner: Mapped["User"] = relationship("User", back_populates="vehicles")
    sensor_readings: Mapped[list["SensorReading"]] = relationship(
        "SensorReading", back_populates="vehicle", cascade="all, delete-orphan"
    )
    tyre_readings: Mapped[list["TyrePressureReading"]] = relationship(
        "TyrePressureReading", back_populates="vehicle", cascade="all, delete-orphan"
    )
    oil_readings: Mapped[list["OilReading"]] = relationship(
        "OilReading", back_populates="vehicle", cascade="all, delete-orphan"
    )
    engine_readings: Mapped[list["EngineReading"]] = relationship(
        "EngineReading", back_populates="vehicle", cascade="all, delete-orphan"
    )
    dtcs: Mapped[list["DiagnosticTroubleCode"]] = relationship(
        "DiagnosticTroubleCode", back_populates="vehicle", cascade="all, delete-orphan"
    )
    damage_inspections: Mapped[list["DamageInspection"]] = relationship(
        "DamageInspection", back_populates="vehicle", cascade="all, delete-orphan"
    )
    speed_sessions: Mapped[list["SpeedSession"]] = relationship(
        "SpeedSession", back_populates="vehicle", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        "Alert", back_populates="vehicle", cascade="all, delete-orphan"
    )
    maintenance_records: Mapped[list["MaintenanceRecord"]] = relationship(
        "MaintenanceRecord", back_populates="vehicle", cascade="all, delete-orphan"
    )
    health_assessments: Mapped[list["HealthAssessment"]] = relationship(
        "HealthAssessment", back_populates="vehicle", cascade="all, delete-orphan"
    )


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    sensor_type: Mapped[str] = mapped_column(String(48), index=True)  # obd, gps, tpms, oil, vision
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    source: Mapped[str] = mapped_column(String(24), default="simulated")  # simulated, hardware, manual
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="sensor_readings")


class TyrePressureReading(Base):
    __tablename__ = "tyre_pressure_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    front_left_psi: Mapped[float] = mapped_column(Float, nullable=False)
    front_right_psi: Mapped[float] = mapped_column(Float, nullable=False)
    rear_left_psi: Mapped[float] = mapped_column(Float, nullable=False)
    rear_right_psi: Mapped[float] = mapped_column(Float, nullable=False)
    overall_status: Mapped[str] = mapped_column(String(24), default="optimal")  # optimal, warning, critical
    source: Mapped[str] = mapped_column(String(24), default="simulated")  # simulated, hardware, manual
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="tyre_readings")


class OilReading(Base):
    __tablename__ = "oil_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    oil_level_pct: Mapped[float] = mapped_column(Float, nullable=False)
    oil_temp_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    oil_pressure_psi: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="optimal")  # optimal, low, critical
    is_estimated: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(24), default="simulated")  # simulated, hardware, manual
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="oil_readings")


class EngineReading(Base):
    __tablename__ = "engine_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    rpm: Mapped[float] = mapped_column(Float, nullable=False)
    coolant_temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    vehicle_speed_kmh: Mapped[float] = mapped_column(Float, default=0.0)
    engine_load_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    battery_voltage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    anomaly_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    anomaly_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    anomaly_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(24), default="simulated")  # simulated, hardware, manual
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="engine_readings")


class DiagnosticTroubleCode(Base):
    __tablename__ = "diagnostic_trouble_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="medium")  # low, medium, high, critical
    possible_causes: Mapped[list] = mapped_column(JSON, default=list)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(24), default="simulated")
    disclaimer: Mapped[str] = mapped_column(
        Text,
        default="AI/DTC guidance only — not a confirmed mechanical diagnosis. Consult a certified technician.",
    )
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="dtcs")


class DamageInspection(Base):
    __tablename__ = "damage_inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    part_name: Mapped[str] = mapped_column(String(64), default="Full Exterior")
    image_url: Mapped[str] = mapped_column(String(255), nullable=False)
    annotated_image_url: Mapped[str] = mapped_column(String(255), nullable=False)
    damage_count: Mapped[int] = mapped_column(Integer, default=0)
    severity: Mapped[str] = mapped_column(String(24), default="none")  # none, minor, moderate, severe
    detections_json: Mapped[list] = mapped_column(JSON, default=list)
    model_used: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    limitations_note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="damage_inspections")


class SpeedSession(Base):
    __tablename__ = "speed_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    source_type: Mapped[str] = mapped_column(String(32), default="video_calibrated")
    is_calibrated: Mapped[bool] = mapped_column(Boolean, default=False)
    reference_distance_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pixels_per_meter: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    speed_limit_kmh: Mapped[float] = mapped_column(Float, default=80.0)
    vehicles_detected: Mapped[int] = mapped_column(Integer, default=0)
    overspeed_count: Mapped[int] = mapped_column(Integer, default=0)
    max_speed_kmh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_speed_kmh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    model_used: Mapped[str] = mapped_column(String(140), nullable=False)
    preview_image_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    annotated_video_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    detections_json: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="speed_sessions")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    severity: Mapped[str] = mapped_column(String(24), default="warning", index=True)  # info, warning, critical
    component: Mapped[str] = mapped_column(String(48), index=True)  # speed, tyre, oil, engine, exterior, maintenance
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    source: Mapped[str] = mapped_column(String(24), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    user: Mapped["User"] = relationship("User", back_populates="alerts")
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="alerts")


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    service_type: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    service_provider: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    odometer_km: Mapped[float] = mapped_column(Float, default=0.0)
    service_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    next_due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_due_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="completed")  # completed, scheduled, overdue
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="maintenance_records")


class HealthAssessment(Base):
    __tablename__ = "health_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    overall_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    category: Mapped[str] = mapped_column(String(32), default="Insufficient Data")
    engine_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tyre_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    oil_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    exterior_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    maintenance_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    data_completeness_pct: Mapped[float] = mapped_column(Float, default=0.0)
    missing_modules_json: Mapped[list] = mapped_column(JSON, default=list)
    scoring_breakdown_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="health_assessments")
