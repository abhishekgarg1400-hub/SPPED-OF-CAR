"""
Structured OBD-II Diagnostic Trouble Code (DTC) Knowledge Base.
Provides educational explanations, severity levels, possible causes, and recommended actions.
Always includes a disclaimer that DTC lookup is guidance, not a confirmed mechanical diagnosis.
"""

from __future__ import annotations

DTC_DATABASE: dict[str, dict] = {
    "P0300": {
        "description": "Random or Multiple Cylinder Misfire Detected",
        "severity": "high",
        "possible_causes": [
            "Worn spark plugs or faulty ignition coils",
            "Vacuum leaks in intake manifold",
            "Low fuel pressure or clogged fuel injectors",
            "Faulty crankshaft or camshaft position sensor",
        ],
        "recommended_action": "Avoid hard acceleration and schedule engine inspection soon to prevent catalytic converter damage.",
    },
    "P0301": {
        "description": "Cylinder 1 Misfire Detected",
        "severity": "high",
        "possible_causes": [
            "Faulty Cylinder 1 spark plug or ignition coil",
            "Clogged fuel injector on Cylinder 1",
            "Low compression or air leak near Cylinder 1",
        ],
        "recommended_action": "Inspect ignition coil and spark plug on Cylinder 1; visit a technician if rough idling persists.",
    },
    "P0171": {
        "description": "System Too Lean (Bank 1)",
        "severity": "medium",
        "possible_causes": [
            "Dirty or failing Mass Air Flow (MAF) sensor",
            "Intake vacuum leak or cracked PCV hose",
            "Weak fuel pump or partially clogged injector",
        ],
        "recommended_action": "Check air intake hoses for leaks and clean/inspect the MAF sensor at the next service.",
    },
    "P0128": {
        "description": "Coolant Thermostat (Coolant Temp Below Thermostat Regulating Temperature)",
        "severity": "medium",
        "possible_causes": [
            "Thermostat stuck open",
            "Faulty Engine Coolant Temperature (ECT) sensor",
            "Low engine coolant level",
        ],
        "recommended_action": "Verify coolant level when engine is cold and test thermostat operation.",
    },
    "P0217": {
        "description": "Engine Coolant Over Temperature Condition",
        "severity": "critical",
        "possible_causes": [
            "Coolant leak or low coolant level",
            "Failed radiator cooling fan or thermostat stuck closed",
            "Failing water pump or blocked radiator",
        ],
        "recommended_action": "Pull over safely and shut off the engine immediately when safe. Do not open a hot radiator cap.",
    },
    "P0420": {
        "description": "Catalyst System Efficiency Below Threshold (Bank 1)",
        "severity": "medium",
        "possible_causes": [
            "Aging or damaged catalytic converter",
            "Faulty downstream oxygen (O2) sensor",
            "Exhaust leak upstream of the catalytic converter",
        ],
        "recommended_action": "Have exhaust leaks and O2 sensors tested before replacing the catalytic converter.",
    },
    "P0520": {
        "description": "Engine Oil Pressure Sensor/Switch Circuit Malfunction",
        "severity": "critical",
        "possible_causes": [
            "Low engine oil level",
            "Faulty oil pressure sensor or wiring harness",
            "Worn oil pump (rare, serious)",
        ],
        "recommended_action": "Stop driving safely and check the physical oil dipstick immediately. Tow if oil pressure warning persists.",
    },
    "P0562": {
        "description": "System Voltage Low",
        "severity": "medium",
        "possible_causes": [
            "Weak or failing 12V battery",
            "Failing alternator or loose serpentine belt",
            "Corroded battery terminals or ground strap",
        ],
        "recommended_action": "Test battery resting voltage and alternator charging output (expected ~13.5–14.5 V running).",
    },
    "P0113": {
        "description": "Intake Air Temperature (IAT) Sensor Circuit High Input",
        "severity": "low",
        "possible_causes": [
            "Unplugged or damaged IAT sensor connector",
            "Open circuit in sensor wiring",
            "Failed IAT sensor element",
        ],
        "recommended_action": "Inspect IAT connector near the air filter box; safe for short trips pending repair.",
    },
    "P0455": {
        "description": "Evaporative Emission (EVAP) System Leak Detected (Large Leak)",
        "severity": "low",
        "possible_causes": [
            "Loose or damaged fuel cap",
            "Cracked EVAP purge hose",
            "Stuck-open purge or vent solenoid",
        ],
        "recommended_action": "First tighten or inspect the fuel filler cap; re-check after several drive cycles.",
    },
    "C0035": {
        "description": "Left Front Wheel Speed Sensor Circuit",
        "severity": "high",
        "possible_causes": [
            "Dirty or damaged ABS wheel speed sensor",
            "Damaged tone ring or sensor wiring",
            "Faulty ABS control module",
        ],
        "recommended_action": "Drive cautiously (ABS/stability control may be degraded) and inspect wheel speed sensor.",
    },
    "U0100": {
        "description": "Lost Communication With ECM/PCM 'A'",
        "severity": "critical",
        "possible_causes": [
            "Loose CAN-bus connector or wiring fault",
            "Low battery voltage causing module dropout",
            "Blown ECU fuse or failing control module",
        ],
        "recommended_action": "Seek professional diagnostic inspection promptly; verify battery and main fuses first.",
    },
}

DISCLAIMER_TEXT = (
    "Diagnostic guidance only — not a confirmed mechanical diagnosis. "
    "Actual root cause must be confirmed by a qualified automotive technician."
)


def lookup_dtc(code: str) -> dict:
    clean = code.strip().upper()
    if clean in DTC_DATABASE:
        entry = DTC_DATABASE[clean]
        return {
            "code": clean,
            "description": entry["description"],
            "severity": entry["severity"],
            "possible_causes": entry["possible_causes"],
            "recommended_action": entry["recommended_action"],
            "disclaimer": DISCLAIMER_TEXT,
            "known": True,
        }

    # Generic structural decoder for unknown standard OBD-II codes
    prefix_map = {
        "P": "Powertrain (Engine / Transmission)",
        "C": "Chassis (ABS / Steering / Suspension)",
        "B": "Body (Airbags / Climate / Lighting)",
        "U": "Network / CAN-Bus Communication",
    }
    subsystem = prefix_map.get(clean[0], "Vehicle Subsystem") if clean else "Unknown"
    return {
        "code": clean,
        "description": f"Unlisted {subsystem} Diagnostic Trouble Code ({clean})",
        "severity": "medium",
        "possible_causes": [
            "Manufacturer-specific sensor, actuator, or wiring fault",
            "Intermittent electrical connection or low system voltage",
        ],
        "recommended_action": f"Consult the manufacturer service manual for {clean} or have a certified mechanic scan freeze-frame data.",
        "disclaimer": DISCLAIMER_TEXT,
        "known": False,
    }


def list_common_dtcs() -> list[dict]:
    return [lookup_dtc(code) for code in sorted(DTC_DATABASE.keys())]
