"""
Machine-Learning Engine Telemetry Anomaly Detection using scikit-learn IsolationForest.

Trained deterministically at startup on a realistic synthetic baseline envelope of
healthy passenger-vehicle operating regimes (idle, city cruise, highway cruise,
acceleration) so anomaly detection works locally at zero cost with zero paid APIs.
Clearly combines ML outlier score with transparent physical safety limits.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


class EngineAnomalyDetector:
    def __init__(self) -> None:
        self._scaler = StandardScaler()
        self._model = IsolationForest(
            n_estimators=120,
            contamination=0.05,
            random_state=42,
        )
        self._fit_baseline()

    def _fit_baseline(self) -> None:
        rng = np.random.default_rng(42)
        # Normal operating regimes: [rpm, coolant_temp_c, speed_kmh, load_pct, battery_v]
        idle = rng.normal([820, 88, 0, 18, 13.8], [90, 4, 0.5, 5, 0.35], (180, 5))
        city = rng.normal([2100, 91, 45, 36, 14.0], [380, 4, 15, 11, 0.3], (260, 5))
        highway = rng.normal([2850, 93, 92, 52, 14.1], [420, 3.5, 16, 12, 0.28], (240, 5))
        accel = rng.normal([3850, 96, 72, 74, 14.0], [520, 4, 18, 10, 0.32], (120, 5))
        X = np.vstack([idle, city, highway, accel])
        X[:, 2] = np.clip(X[:, 2], 0, 160)
        X[:, 3] = np.clip(X[:, 3], 5, 95)
        X_scaled = self._scaler.fit_transform(X)
        self._model.fit(X_scaled)

    def evaluate(
        self,
        rpm: float,
        coolant_temp_c: float,
        vehicle_speed_kmh: float = 0.0,
        engine_load_pct: float = 35.0,
        battery_voltage: float = 13.9,
    ) -> dict:
        sample = np.array([[rpm, coolant_temp_c, vehicle_speed_kmh, engine_load_pct, battery_voltage]])
        scaled = self._scaler.transform(sample)
        raw_score = float(self._model.decision_function(scaled)[0])  # negative => more anomalous
        is_ml_outlier = int(self._model.predict(scaled)[0]) == -1

        # Normalize score to intuitive 0..100 risk index (higher = more unusual)
        risk_index = round(float(np.clip((0.18 - raw_score) / 0.38 * 100.0, 0.0, 100.0)), 1)

        reasons: list[str] = []
        if coolant_temp_c >= 108.0:
            reasons.append(f"Critical coolant temperature ({coolant_temp_c:.1f} °C >= 108 °C).")
        elif coolant_temp_c >= 102.0:
            reasons.append(f"Elevated coolant temperature ({coolant_temp_c:.1f} °C >= 102 °C).")
        elif coolant_temp_c < 60.0 and rpm > 1800:
            reasons.append("High RPM while engine coolant is still cold.")

        if rpm >= 5500:
            reasons.append(f"Very high engine RPM ({rpm:.0f} RPM).")
        if engine_load_pct >= 92:
            reasons.append(f"Near-maximum engine load ({engine_load_pct:.0f}%).")
        if battery_voltage < 12.1:
            reasons.append(f"Low charging/battery voltage ({battery_voltage:.2f} V).")
        elif battery_voltage > 15.0:
            reasons.append(f"Over-voltage detected ({battery_voltage:.2f} V).")
        if is_ml_outlier and not reasons:
            reasons.append(
                f"IsolationForest flagged an unusual operating combination (anomaly risk {risk_index:.0f}/100)."
            )

        flagged = bool(is_ml_outlier or reasons)
        return {
            "anomaly_flag": flagged,
            "anomaly_score": risk_index,
            "anomaly_reason": " ".join(reasons) if reasons else None,
            "model_used": "scikit-learn IsolationForest + physical safety envelope",
        }


engine_anomaly_detector = EngineAnomalyDetector()
