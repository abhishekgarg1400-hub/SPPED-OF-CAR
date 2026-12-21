# AutoGuard AI — Zero-Cost Smart Vehicle Health, Safety & Monitoring System

**AutoGuard AI** is a complete, full-stack, zero-budget engineering software platform built for a third-year B.Tech demonstration, GitHub portfolio, and technical resume.

It runs **100% locally on your laptop** with **zero hardware purchases** (no ESP32, Arduino, GPS, TPMS, OBD-II, or external cameras required) and **zero paid APIs or cloud databases**.

---

## Key Modules & All 13 Pages

| # | Page | Route | Capabilities |
|---|------|-------|--------------|
| 1 | Login & Registration | `/login` | PBKDF2-SHA256 + JWT auth, registration, and 1-click Demo Account |
| 2 | Main Dashboard | `/` | KPI cards, radial Health Score gauge, 4-tyre mini diagram, CV summary, Recharts trends, alerts, maintenance reminders |
| 3 | Vehicle Management | `/vehicles` | Full multi-vehicle CRUD, configurable PSI range, speed limit, oil interval, odometer |
| 4 | AI Speed Detection | `/speed` | Video upload **or** synthetic demo traffic clip generator, interactive 2-point camera calibration, OpenCV/YOLOv8 tracking with unique IDs, km/h vs uncalibrated `px/s` safeguards, overspeed alerts |
| 5 | AI Vehicle Damage Detection | `/damage` | Image upload by vehicle part, OpenCV surface anomaly detection (or custom YOLOv8 weights), side-by-side annotated bounding boxes, zone mapping, honest limitations notice, inspection history |
| 6 | Tyre Monitoring | `/tyres` | Interactive SVG 4-wheel schematic (green/amber/red), simulated scenarios, manual PSI gauge entry, Recharts history |
| 7 | Engine Oil Monitoring | `/oil` | Visual vertical oil gauge, temp/pressure readouts, low-oil simulation, manual dipstick entry, OBD-II limitation transparency |
| 8 | Engine Diagnostics | `/diagnostics` | Simulated/manual RPM, coolant, speed, load, battery, **scikit-learn IsolationForest** anomaly risk index, DTC catalog/decoder, manual DTC logging, resolve workflow |
| 9 | Vehicle Health Assessment | `/health` | Transparent weighted score (`0–100`), dynamic weight re-normalization, `Insufficient Data` honesty when modules lack readings, audit breakdown |
| 10 | Alerts & Notifications | `/alerts` | Search, severity/component/unread filters, mark read/all read, delete |
| 11 | Maintenance History | `/maintenance` | Log servicing, track overdue items, mark done, spending bar chart |
| 12 | PDF Reports | `/reports` | Live report preview + downloadable **ReportLab** PDF with provenance labels & disclaimers |
| 13 | Settings | `/settings` | Edit display name, customize transparent health score weights (auto-recalculates all vehicles), inspect active local AI engines |

---

## Architecture & Folder Structure

```text
speed of car/
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   │   ├── speed_detector.py     # OpenCV MOG2 / optional YOLOv8 + Centroid/IoU tracker + calibration
│   │   │   ├── damage_detector.py    # OpenCV multi-feature defect CV / optional custom YOLOv8
│   │   │   ├── anomaly_detector.py   # scikit-learn IsolationForest + physical safety limits
│   │   │   ├── dtc_knowledge.py      # OBD-II DTC fault knowledge base & guidance disclaimer
│   │   │   └── health_scorer.py      # Transparent configurable health scoring engine
│   │   ├── api/routes/               # 13 modular FastAPI REST routers
│   │   ├── core/                     # Settings & PBKDF2/JWT security
│   │   ├── db/                       # SQLAlchemy ORM models, session, demo seed data
│   │   ├── services/                 # Alert dedup service, simulator, ReportLab PDF builder
│   │   └── main.py                   # FastAPI entrypoint & static media mount
│   ├── tests/test_api.py             # End-to-end automated pytest suite
│   ├── requirements.txt              # Free core dependencies (CPU-only, fast install)
│   ├── requirements-yolo.txt         # Optional YOLOv8 deep-learning upgrade
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/               # Sidebar Layout, Gauges, Badges, Banners
│   │   ├── context/AuthContext.tsx   # JWT session, active vehicle & unread alerts state
│   │   ├── lib/api.ts                # Fetch wrapper + authenticated PDF downloader
│   │   ├── pages/                    # All 13 functional pages
│   │   ├── App.tsx
│   │   └── index.css
│   ├── package.json
│   └── Dockerfile
├── docs/AI_MODELS.md                 # AI architecture, calibration math & limitations
├── docker-compose.yml                # Optional PostgreSQL + Docker deployment
├── start_autoguard.ps1               # Windows 1-click launcher script
└── .env.example
```

---

## Quick Start (Windows / Laptop, Zero Cost)

### 1. Start the Backend (FastAPI + SQLite)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- API Docs (Swagger): `http://127.0.0.1:8000/docs`
- SQLite DB (`backend/autoguard.db`) is auto-created and seeded on first startup!

*(To install from scratch on another machine: `uv venv backend\.venv --python 3.12` then `uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements.txt`.)*

### 2. Start the Frontend (React + Vite + Tailwind)
```powershell
cd frontend
npm run dev
```
Open: **`http://localhost:5173`**

Or run both with one command from the project root:
```powershell
.\start_autoguard.ps1
```

### 3. Demo Account Credentials
- **Email**: `demo@autoguard.ai`
- **Password**: `AutoGuard123!`
*(Or click **"Instant Demo Account"** on the login page!)*

---

## Optional: Enable Neural YOLOv8 Detection
By default, AutoGuard AI uses fast CPU-only OpenCV pipelines so everything installs in seconds with zero GPU requirement. To upgrade vehicle speed detection to pretrained **YOLOv8 (`yolov8n.pt`)**:
```powershell
uv pip install --python backend\.venv\Scripts\python.exe -r backend\requirements-yolo.txt
```
Restart the backend — AutoGuard AI automatically detects `ultralytics` and switches to YOLOv8, updating the badge in the UI and Settings page.

---

## Running Automated Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v tests\test_api.py
```

---

## Honesty & Safety Principles
- **Provenance Badges**: Every telemetry value is explicitly tagged `Simulated`, `Manual Entry`, `CV Calibrated`, `CV Uncalibrated`, or `CV Analyzed`.
- **No Fabricated Accuracy**: Uncalibrated video speed shows `px/s` rather than guessed `km/h`; missing health modules show `Insufficient Data`.
- **Mechanical Disclaimer**: DTC explanations, anomaly scores, and 2D damage boxes are educational decision support — never confirmed mechanical or structural diagnoses.
