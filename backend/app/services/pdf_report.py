"""Professional PDF Vehicle Health Report Generator (ReportLab, Zero-Cost Local)."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import REPORTS_DIR
from app.db.models import (
    Alert,
    DamageInspection,
    DiagnosticTroubleCode,
    EngineReading,
    HealthAssessment,
    MaintenanceRecord,
    OilReading,
    SpeedSession,
    TyrePressureReading,
    Vehicle,
)


def _fmt_score(val: float | None) -> str:
    return f"{val:.1f} / 100" if val is not None else "Insufficient Data"


def generate_vehicle_health_pdf(
    vehicle: Vehicle,
    health: HealthAssessment | None,
    latest_tyre: TyrePressureReading | None,
    latest_oil: OilReading | None,
    latest_engine: EngineReading | None,
    dtcs: list[DiagnosticTroubleCode],
    damages: list[DamageInspection],
    speed_sessions: list[SpeedSession],
    alerts: list[Alert],
    maintenance: list[MaintenanceRecord],
) -> tuple[str, Path]:
    filename = f"autoguard_report_{vehicle.id}_{uuid.uuid4().hex[:8]}.pdf"
    filepath = REPORTS_DIR / filename

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    accent = colors.HexColor("#0284C7")
    dark_bg = colors.HexColor("#0F172A")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#F1F5F9")

    title_style = ParagraphStyle(
        "AGTitle", parent=styles["Heading1"], textColor=dark_bg, fontSize=20, spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        "AGSubtitle", parent=styles["Normal"], textColor=slate, fontSize=9.5, spaceAfter=14
    )
    section_style = ParagraphStyle(
        "AGSection", parent=styles["Heading2"], textColor=accent, fontSize=12.5, spaceBefore=12, spaceAfter=6
    )
    body_style = ParagraphStyle("AGBody", parent=styles["Normal"], fontSize=9, leading=13, textColor=slate)
    disclaimer_style = ParagraphStyle(
        "AGDisc",
        parent=styles["Normal"],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#64748B"),
    )

    story = []

    story.append(Paragraph("AUTOGUARD AI — VEHICLE HEALTH REPORT", title_style))
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(
        Paragraph(
            f"AI-Powered Smart Vehicle Health, Safety &amp; Monitoring System | Generated: {generated_at}",
            subtitle_style,
        )
    )

    # Vehicle profile box
    profile_data = [
        ["Vehicle Name", vehicle.name, "License Plate", vehicle.license_plate],
        ["Make / Model", f"{vehicle.make} {vehicle.model} ({vehicle.year})", "Fuel / Body", f"{vehicle.fuel_type} / {vehicle.vehicle_type}"],
        ["Odometer", f"{vehicle.odometer_km:,.0f} km", "Speed Limit", f"{vehicle.speed_limit_kmh:.0f} km/h"],
        ["Tyre PSI Range", f"{vehicle.recommended_psi_min:.0f} – {vehicle.recommended_psi_max:.0f} PSI", "Oil Interval", f"{vehicle.oil_change_interval_km:,.0f} km"],
    ]
    profile_tbl = Table(profile_data, colWidths=[3.2 * cm, 5.8 * cm, 3.2 * cm, 5.8 * cm])
    profile_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_bg),
                ("BACKGROUND", (2, 0), (2, -1), light_bg),
                ("TEXTCOLOR", (0, 0), (-1, -1), dark_bg),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(profile_tbl)

    # Overall Health Score Breakdown
    story.append(Paragraph("1. Vehicle Health Assessment", section_style))
    if health:
        overall_txt = f"{health.overall_score:.1f} / 100" if health.overall_score is not None else "Insufficient Data"
        score_rows = [
            ["Metric", "Score", "Status / Notes"],
            ["Overall Health Score", overall_txt, f"{health.category} (Completeness: {health.data_completeness_pct:.0f}%)"],
            ["Engine Health", _fmt_score(health.engine_score), "Simulated/Manual telemetry + DTCs"],
            ["Tyre Health", _fmt_score(health.tyre_score), "Four-wheel PSI range evaluation"],
            ["Engine Oil Condition", _fmt_score(health.oil_score), "Simulated/Manual estimate"],
            ["Exterior Condition", _fmt_score(health.exterior_score), "Latest uploaded CV inspection"],
            ["Maintenance Status", _fmt_score(health.maintenance_score), "Service history & due intervals"],
        ]
    else:
        score_rows = [["Metric", "Score", "Status"], ["Overall Health Score", "Insufficient Data", "Run Health Assessment"]]

    score_tbl = Table(score_rows, colWidths=[5.2 * cm, 4.0 * cm, 8.8 * cm])
    score_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), dark_bg),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(score_tbl)

    # Latest Telemetry Snapshot
    story.append(Paragraph("2. Latest Sensor Snapshot (Provenance Labeled)", section_style))
    tyre_str = (
        f"FL: {latest_tyre.front_left_psi:.1f} | FR: {latest_tyre.front_right_psi:.1f} | "
        f"RL: {latest_tyre.rear_left_psi:.1f} | RR: {latest_tyre.rear_right_psi:.1f} PSI ({latest_tyre.source})"
        if latest_tyre
        else "No readings recorded"
    )
    oil_str = (
        f"Level: {latest_oil.oil_level_pct:.0f}% | Temp: {latest_oil.oil_temp_c or 'N/A'} °C "
        f"({latest_oil.source}, {'estimated' if latest_oil.is_estimated else 'manual'})"
        if latest_oil
        else "No readings recorded"
    )
    eng_str = (
        f"RPM: {latest_engine.rpm:.0f} | Coolant: {latest_engine.coolant_temp_c:.1f} °C | "
        f"Speed: {latest_engine.vehicle_speed_kmh:.1f} km/h | Load: {latest_engine.engine_load_pct or 'N/A'}% ({latest_engine.source})"
        if latest_engine
        else "No readings recorded"
    )
    snap_tbl = Table(
        [["Tyre Pressure", tyre_str], ["Engine Oil", oil_str], ["Engine Telemetry", eng_str]],
        colWidths=[4.0 * cm, 14.0 * cm],
    )
    snap_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_bg),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(snap_tbl)

    # Diagnostic Trouble Codes
    story.append(Paragraph("3. Active & Recent Diagnostic Trouble Codes (DTCs)", section_style))
    if dtcs:
        dtc_rows = [["Code", "Severity", "Description", "Recommended Action"]]
        for d in dtcs[:8]:
            dtc_rows.append([d.code, d.severity.upper(), d.description[:60], d.recommended_action[:70]])
        dtc_tbl = Table(dtc_rows, colWidths=[2.0 * cm, 2.2 * cm, 6.8 * cm, 7.0 * cm])
        dtc_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), dark_bg),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(dtc_tbl)
    else:
        story.append(Paragraph("No diagnostic trouble codes recorded.", body_style))

    # Exterior Damage Inspections & Speed Detection
    story.append(Paragraph("4. Computer Vision Inspection Summary", section_style))
    if damages:
        d_rows = [["Part", "Candidates", "Severity", "Engine"]]
        for dm in damages[:5]:
            d_rows.append([dm.part_name, str(dm.damage_count), dm.severity.upper(), dm.model_used[:48]])
        d_tbl = Table(d_rows, colWidths=[3.8 * cm, 2.5 * cm, 2.7 * cm, 9.0 * cm])
        d_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), accent),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(d_tbl)
    else:
        story.append(Paragraph("No exterior damage inspection images analyzed yet.", body_style))

    story.append(Spacer(1, 6))
    if speed_sessions:
        s = speed_sessions[0]
        cal = f"Calibrated ({s.reference_distance_m:.1f} m ref)" if s.is_calibrated else "Uncalibrated"
        story.append(
            Paragraph(
                f"Latest Speed Detection Session: {s.vehicles_detected} vehicle(s) tracked, "
                f"{s.overspeed_count} overspeed event(s), Max Speed: "
                f"{f'{s.max_speed_kmh:.1f} km/h' if s.max_speed_kmh else 'N/A (uncalibrated)'} — {cal}.",
                body_style,
            )
        )
    else:
        story.append(Paragraph("No video speed detection sessions recorded yet.", body_style))

    # Alerts & Maintenance
    story.append(Paragraph("5. Recent Alerts & Maintenance Logs", section_style))
    if alerts:
        a_rows = [["Severity", "Component", "Alert", "Date"]]
        for a in alerts[:6]:
            a_rows.append([a.severity.upper(), a.component.title(), a.title[:55], a.created_at.strftime("%Y-%m-%d")])
        a_tbl = Table(a_rows, colWidths=[2.3 * cm, 2.8 * cm, 10.2 * cm, 2.7 * cm])
        a_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), dark_bg),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(a_tbl)
    else:
        story.append(Paragraph("No alerts recorded.", body_style))

    story.append(Spacer(1, 6))
    if maintenance:
        m_rows = [["Service", "Odometer", "Status", "Date"]]
        for m in maintenance[:6]:
            m_rows.append([m.service_type, f"{m.odometer_km:,.0f} km", m.status.title(), m.service_date.strftime("%Y-%m-%d")])
        m_tbl = Table(m_rows, colWidths=[7.2 * cm, 3.6 * cm, 3.2 * cm, 4.0 * cm])
        m_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(m_tbl)
    else:
        story.append(Paragraph("No maintenance logs recorded.", body_style))

    # Recommendations
    if health and health.scoring_breakdown_json:
        recs = health.scoring_breakdown_json.get("recommendations", [])
        if recs:
            story.append(Paragraph("6. Recommended Actions", section_style))
            for r in recs[:6]:
                story.append(Paragraph(f"• {escape(str(r))}", body_style))

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<b>DATA PROVENANCE &amp; SAFETY DISCLAIMER:</b> AutoGuard AI is a zero-cost software engineering "
            "demonstration platform. Tyre pressure, engine oil, and engine telemetry marked <i>simulated</i> are "
            "software-generated for demonstration and do NOT reflect physical sensor measurements. Video speed "
            "estimates are approximate 2D projections sensitive to camera angle and calibration. Exterior computer "
            "vision scans highlight visible surface anomalies only and cannot confirm hidden structural damage. "
            "DTC interpretations are educational guidance, not a confirmed mechanical diagnosis.",
            disclaimer_style,
        )
    )

    doc.build(story)
    return filename, filepath
