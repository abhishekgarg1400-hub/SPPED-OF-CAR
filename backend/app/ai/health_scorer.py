"""
Transparent, Configurable Vehicle Health Scoring Engine.

Principles:
- Never invents scores when a module has no readings; marks it as insufficient data.
- Re-normalizes weights transparently across available modules when >= 2 exist.
- Produces full audit breakdown showing every deduction and recommendation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.db.models import (
    DamageInspection,
    DiagnosticTroubleCode,
    EngineReading,
    MaintenanceRecord,
    OilReading,
    TyrePressureReading,
    User,
    Vehicle,
)


def categorize_score(score: Optional[float]) -> str:
    if score is None:
        return "Insufficient Data"
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 50:
        return "Needs Attention"
    return "Critical"


def compute_vehicle_health(
    vehicle: Vehicle,
    owner: User,
    latest_engine: Optional[EngineReading],
    latest_tyre: Optional[TyrePressureReading],
    latest_oil: Optional[OilReading],
    active_dtcs: list[DiagnosticTroubleCode],
    latest_damage: Optional[DamageInspection],
    maintenance_records: list[MaintenanceRecord],
) -> dict:
    raw_weights = {
        "engine": max(0.0, float(owner.weight_engine)),
        "tyre": max(0.0, float(owner.weight_tyre)),
        "oil": max(0.0, float(owner.weight_oil)),
        "exterior": max(0.0, float(owner.weight_exterior)),
        "maintenance": max(0.0, float(owner.weight_maintenance)),
    }

    module_scores: dict[str, Optional[float]] = {}
    module_details: dict[str, dict] = {}
    issues: list[str] = []
    recommendations: list[str] = []
    missing_modules: list[str] = []

    # 1. ENGINE HEALTH
    if latest_engine is None and not active_dtcs:
        module_scores["engine"] = None
        missing_modules.append("engine")
        module_details["engine"] = {"status": "insufficient_data", "notes": ["No engine readings or DTCs recorded."]}
    else:
        score = 100.0
        notes: list[str] = []
        if latest_engine is not None:
            temp = latest_engine.coolant_temp_c
            if temp >= 108:
                score -= 40
                notes.append(f"Coolant temperature critical ({temp:.1f} °C): -40")
                issues.append(f"Engine overheating detected ({temp:.1f} °C)")
                recommendations.append("Stop safely and inspect coolant system immediately.")
            elif temp >= 102:
                score -= 20
                notes.append(f"Coolant temperature elevated ({temp:.1f} °C): -20")
                issues.append(f"Coolant running warm ({temp:.1f} °C)")
                recommendations.append("Monitor coolant temperature and check radiator fan/coolant level.")
            if latest_engine.anomaly_flag:
                score -= 15
                notes.append(f"IsolationForest anomaly flag raised ({latest_engine.anomaly_score or 0:.0f}/100): -15")
                issues.append("Unusual engine operating pattern flagged by anomaly model")
            if latest_engine.battery_voltage is not None and latest_engine.battery_voltage < 12.1:
                score -= 12
                notes.append(f"Low battery voltage ({latest_engine.battery_voltage:.2f} V): -12")
                recommendations.append("Test 12V battery and charging alternator.")
            if latest_engine.rpm >= 5500:
                score -= 10
                notes.append(f"High RPM reading ({latest_engine.rpm:.0f}): -10")
        for dtc in active_dtcs:
            penalty = {"critical": 28, "high": 18, "medium": 10, "low": 5}.get(dtc.severity, 10)
            score -= penalty
            notes.append(f"Active DTC {dtc.code} ({dtc.severity}): -{penalty}")
            issues.append(f"Active fault code {dtc.code}: {dtc.description}")
            recommendations.append(dtc.recommended_action)
        module_scores["engine"] = round(max(0.0, min(100.0, score)), 1)
        module_details["engine"] = {
            "status": "scored",
            "source": latest_engine.source if latest_engine else "dtc_only",
            "notes": notes or ["Engine operating parameters and DTC status are nominal."],
        }

    # 2. TYRE HEALTH
    if latest_tyre is None:
        module_scores["tyre"] = None
        missing_modules.append("tyre")
        module_details["tyre"] = {"status": "insufficient_data", "notes": ["No tyre pressure readings recorded."]}
    else:
        score = 100.0
        notes = []
        pmin, pmax = vehicle.recommended_psi_min, vehicle.recommended_psi_max
        tyres = {
            "Front-Left": latest_tyre.front_left_psi,
            "Front-Right": latest_tyre.front_right_psi,
            "Rear-Left": latest_tyre.rear_left_psi,
            "Rear-Right": latest_tyre.rear_right_psi,
        }
        for pos, psi in tyres.items():
            if psi < pmin - 5:
                score -= 24
                notes.append(f"{pos} critically under-inflated ({psi:.1f} PSI < {pmin:.0f} min): -24")
                issues.append(f"{pos} tyre pressure critically low ({psi:.1f} PSI)")
                recommendations.append(f"Inflate {pos} tyre and inspect for punctures immediately.")
            elif psi < pmin:
                score -= 10
                notes.append(f"{pos} slightly low ({psi:.1f} PSI): -10")
                issues.append(f"{pos} tyre slightly under-inflated ({psi:.1f} PSI)")
                recommendations.append(f"Top up {pos} tyre into {pmin:.0f}–{pmax:.0f} PSI range.")
            elif psi > pmax + 5:
                score -= 18
                notes.append(f"{pos} over-inflated ({psi:.1f} PSI > {pmax:.0f} max): -18")
                issues.append(f"{pos} tyre over-inflated ({psi:.1f} PSI)")
                recommendations.append(f"Bleed excess air from {pos} tyre back to recommended range.")
            elif psi > pmax:
                score -= 8
                notes.append(f"{pos} slightly high ({psi:.1f} PSI): -8")
        module_scores["tyre"] = round(max(0.0, min(100.0, score)), 1)
        module_details["tyre"] = {
            "status": "scored",
            "source": latest_tyre.source,
            "notes": notes or [f"All four tyres are within recommended {pmin:.0f}–{pmax:.0f} PSI."],
        }

    # 3. ENGINE OIL CONDITION
    if latest_oil is None:
        module_scores["oil"] = None
        missing_modules.append("oil")
        module_details["oil"] = {"status": "insufficient_data", "notes": ["No engine oil reading recorded."]}
    else:
        score = 100.0
        notes = []
        lvl = latest_oil.oil_level_pct
        if lvl < 25:
            score -= 55
            notes.append(f"Critical low oil level ({lvl:.0f}%): -55")
            issues.append(f"Critically low oil level ({lvl:.0f}%)")
            recommendations.append("Stop driving and top up/check engine oil immediately.")
        elif lvl < 45:
            score -= 28
            notes.append(f"Low oil level ({lvl:.0f}%): -28")
            issues.append(f"Low engine oil level ({lvl:.0f}%)")
            recommendations.append("Schedule oil top-up or replacement soon.")
        elif lvl < 60:
            score -= 12
            notes.append(f"Oil level trending lower ({lvl:.0f}%): -12")
        if latest_oil.oil_temp_c is not None and latest_oil.oil_temp_c >= 120:
            score -= 22
            notes.append(f"High oil temperature ({latest_oil.oil_temp_c:.1f} °C): -22")
            issues.append(f"Engine oil temperature elevated ({latest_oil.oil_temp_c:.1f} °C)")
        module_scores["oil"] = round(max(0.0, min(100.0, score)), 1)
        module_details["oil"] = {
            "status": "scored",
            "source": latest_oil.source,
            "is_estimated": latest_oil.is_estimated,
            "notes": notes or [f"Oil level nominal ({lvl:.0f}%)."],
        }

    # 4. EXTERIOR CONDITION
    if latest_damage is None:
        module_scores["exterior"] = None
        missing_modules.append("exterior")
        module_details["exterior"] = {
            "status": "insufficient_data",
            "notes": ["No exterior damage inspection uploaded yet."],
        }
    else:
        score = 100.0
        notes = []
        if latest_damage.severity == "none" or latest_damage.damage_count == 0:
            notes.append("Latest exterior scan reported no visible damage candidates.")
        else:
            for d in (latest_damage.detections_json or []):
                sev = d.get("severity", "minor")
                penalty = {"severe": 24, "moderate": 12, "minor": 5}.get(sev, 5)
                score -= penalty
                notes.append(f"Visible {d.get('type', 'anomaly').replace('_', ' ')} ({sev}): -{penalty}")
            issues.append(
                f"{latest_damage.damage_count} visible anomaly region(s) flagged on {latest_damage.part_name}"
            )
            recommendations.append(
                f"Physically inspect {latest_damage.part_name} to verify detected surface anomalies."
            )
        module_scores["exterior"] = round(max(0.0, min(100.0, score)), 1)
        module_details["exterior"] = {
            "status": "scored",
            "source": latest_damage.model_used,
            "notes": notes,
        }

    # 5. MAINTENANCE STATUS
    if not maintenance_records:
        module_scores["maintenance"] = None
        missing_modules.append("maintenance")
        module_details["maintenance"] = {
            "status": "insufficient_data",
            "notes": ["No maintenance records logged yet."],
        }
    else:
        score = 100.0
        notes = []
        now = datetime.now(timezone.utc)
        overdue_items = 0
        for rec in maintenance_records:
            if rec.status == "overdue":
                overdue_items += 1
            elif rec.next_due_km is not None and vehicle.odometer_km > rec.next_due_km:
                overdue_items += 1
            elif rec.next_due_date is not None:
                due_dt = rec.next_due_date
                if due_dt.tzinfo is None:
                    due_dt = due_dt.replace(tzinfo=timezone.utc)
                if due_dt < now and rec.status != "completed":
                    overdue_items += 1

        if overdue_items > 0:
            pen = min(50, overdue_items * 22)
            score -= pen
            notes.append(f"{overdue_items} overdue maintenance item(s): -{pen}")
            issues.append(f"{overdue_items} maintenance service(s) overdue")
            recommendations.append("Book overdue preventive maintenance promptly.")

        # Check mileage since last oil change
        oil_changes = [r for r in maintenance_records if "oil" in r.service_type.lower() and r.status == "completed"]
        if oil_changes:
            last_oil_km = max(r.odometer_km for r in oil_changes)
            km_since = max(0.0, vehicle.odometer_km - last_oil_km)
            if km_since > vehicle.oil_change_interval_km:
                score -= 25
                notes.append(f"Oil change overdue by {km_since - vehicle.oil_change_interval_km:.0f} km: -25")
                recommendations.append("Perform scheduled oil & filter replacement.")
            elif km_since > vehicle.oil_change_interval_km * 0.85:
                score -= 10
                notes.append(f"Approaching oil change interval ({km_since:.0f}/{vehicle.oil_change_interval_km:.0f} km): -10")
        module_scores["maintenance"] = round(max(0.0, min(100.0, score)), 1)
        module_details["maintenance"] = {
            "status": "scored",
            "source": "maintenance_log",
            "notes": notes or ["Maintenance history is up to date."],
        }

    available = {k: v for k, v in module_scores.items() if v is not None}
    completeness_pct = round(len(available) / 5.0 * 100.0, 1)

    if len(available) < 2:
        overall_score: Optional[float] = None
        effective_weights = {k: 0.0 for k in raw_weights}
    else:
        avail_weight_sum = sum(raw_weights[k] for k in available)
        if avail_weight_sum <= 0:
            effective_weights = {k: (100.0 / len(available) if k in available else 0.0) for k in raw_weights}
        else:
            effective_weights = {
                k: round((raw_weights[k] / avail_weight_sum) * 100.0, 2) if k in available else 0.0
                for k in raw_weights
            }
        overall_score = round(
            sum((available[k] or 0.0) * (effective_weights[k] / 100.0) for k in available),
            1,
        )

    # Deduplicate recommendations preserving order
    unique_recs = list(dict.fromkeys(recommendations))
    if not unique_recs and overall_score is not None:
        unique_recs.append("All monitored modules are healthy. Continue routine visual checks and scheduled servicing.")

    return {
        "overall_score": overall_score,
        "category": categorize_score(overall_score),
        "engine_score": module_scores["engine"],
        "tyre_score": module_scores["tyre"],
        "oil_score": module_scores["oil"],
        "exterior_score": module_scores["exterior"],
        "maintenance_score": module_scores["maintenance"],
        "data_completeness_pct": completeness_pct,
        "missing_modules": missing_modules,
        "scoring_breakdown": {
            "configured_weights": raw_weights,
            "effective_weights": effective_weights,
            "modules": module_details,
            "issues": issues,
            "recommendations": unique_recs,
            "transparency_note": (
                "Weights are dynamically re-normalized only across modules with real/simulated readings. "
                "Missing modules are never guessed or filled with default scores."
            ),
        },
    }
