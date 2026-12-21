import io
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app


def _get_client_and_token():
    client = TestClient(app)
    resp = client.post(
        "/api/auth/login",
        json={"email": "demo@autoguard.ai", "password": "AutoGuard123!"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return client, {"Authorization": f"Bearer {token}"}


def test_ping_and_demo_auth():
    with TestClient(app) as client:
        r = client.get("/api/ping")
        assert r.status_code == 200
        login = client.post(
            "/api/auth/login",
            json={"email": "demo@autoguard.ai", "password": "AutoGuard123!"},
        )
        assert login.status_code == 200
        assert "access_token" in login.json()


def test_vehicles_and_dashboard():
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={"email": "demo@autoguard.ai", "password": "AutoGuard123!"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        vehicles = client.get("/api/vehicles", headers=headers).json()
        assert len(vehicles) >= 3

        dash = client.get(f"/api/dashboard?vehicle_id={vehicles[0]['id']}", headers=headers)
        assert dash.status_code == 200
        data = dash.json()
        assert data["total_vehicles"] >= 3
        assert data["latest_health"]["overall_score"] is not None

        # Vehicle 3 has missing modules -> verify transparent missing_modules reporting
        h3 = client.get(f"/api/health?vehicle_id={vehicles[2]['id']}", headers=headers).json()
        assert "exterior" in h3["latest"]["missing_modules"]
        assert h3["latest"]["data_completeness_pct"] < 100.0


def test_simulation_alerts_and_pdf():
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={"email": "demo@autoguard.ai", "password": "AutoGuard123!"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        v_id = client.get("/api/vehicles", headers=headers).json()[0]["id"]

        sim = client.post(f"/api/engine/simulate?vehicle_id={v_id}&scenario=overheat", headers=headers)
        assert sim.status_code == 200
        assert sim.json()["engine"]["anomaly_flag"] is True
        assert sim.json()["injected_dtc"] == "P0217"

        pdf = client.get(f"/api/reports/pdf?vehicle_id={v_id}", headers=headers)
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content[:4] == b"%PDF"


def test_damage_cv_and_speed_demo_video():
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={"email": "demo@autoguard.ai", "password": "AutoGuard123!"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        v_id = client.get("/api/vehicles", headers=headers).json()[0]["id"]

        # Create synthetic car panel image with a scratch & scuff for CV inspection
        img = np.full((360, 600, 3), (120, 130, 145), dtype=np.uint8)
        cv2.line(img, (150, 140), (390, 175), (245, 245, 245), 4)
        cv2.ellipse(img, (260, 240), (55, 32), 0, 0, 360, (60, 50, 45), -1)
        ok, buf = cv2.imencode(".jpg", img)
        assert ok

        dmg = client.post(
            "/api/damage/inspect",
            headers=headers,
            data={"vehicle_id": str(v_id), "part_name": "Left Door"},
            files={"file": ("panel.jpg", io.BytesIO(buf.tobytes()), "image/jpeg")},
        )
        assert dmg.status_code == 200, dmg.text
        assert "annotated_image_url" in dmg.json()
        assert "limitations_note" in dmg.json()

        # Synthetic demo traffic clip + calibrated speed analysis
        demo = client.post("/api/speed/demo-video", headers=headers)
        assert demo.status_code == 200, demo.text
        token = demo.json()["video_token"]
        cal = demo.json()["suggested_calibration"]

        spd = client.post(
            "/api/speed/analyze",
            headers=headers,
            data={
                "vehicle_id": str(v_id),
                "video_token": token,
                "speed_limit_kmh": "50",
                "reference_distance_m": str(cal["reference_distance_m"]),
                "cal_x1": str(cal["x1"]),
                "cal_y1": str(cal["y1"]),
                "cal_x2": str(cal["x2"]),
                "cal_y2": str(cal["y2"]),
            },
        )
        assert spd.status_code == 200, spd.text
        result = spd.json()
        assert result["is_calibrated"] is True
        assert result["vehicles_detected"] >= 1
        assert result["max_speed_kmh"] is not None
