# AI/ML Models & Computer Vision Pipeline Documentation

This document explains how **AutoGuard AI** implements genuine, zero-cost, locally runnable AI/ML components without fabricating predictions, accuracy metrics, or deep-learning outputs.

## 1. Vehicle Detection, Tracking & Calibrated Speed Estimation (`backend/app/ai/speed_detector.py`)

### Primary & Fallback Detectors
- **Optional Neural Detector (YOLOv8)**: When `ultralytics` is installed via `backend/requirements-yolo.txt`, AutoGuard AI loads `yolov8n.pt` (pretrained on COCO) and detects classes `2=car`, `3=motorcycle`, `5=bus`, and `7=truck`.
- **Zero-Cost Default Fallback**: When PyTorch/YOLOv8 is not installed, the pipeline automatically uses **OpenCV MOG2 background subtraction** with elliptical morphological filtering and contour aspect/area classification.
- Every API response and UI badge explicitly states the exact active detector (`model_used`).

### Multi-Object Tracking (`CentroidIoUTracker`)
- Matches frame-to-frame detections using a combined score of bounding-box Intersection-over-Union (`IoU`) and normalized centroid Euclidean distance.
- Assigns persistent unique track IDs (`#1`, `#2`, ...) and maintains a sliding motion trail of `(frame_idx, cx, cy)` samples.

### Calibration-Based Speed Formula
```text
pixels_per_meter = reference_line_length_px / reference_distance_m
distance_m       = displacement_px / pixels_per_meter
delta_t_s        = (frame_1 - frame_0) / video_fps
speed_kmh        = (distance_m / delta_t_s) * 3.6
```
- **Uncalibrated Safeguard**: If no reference line and distance in meters are supplied, the system refuses to report km/h and instead outputs pixel displacement rates (`px/s`) labeled `UNCAL`.
- **Limitations**: 2D single-line calibration assumes objects travel roughly parallel to the reference segment and on a flat road plane. Camera tilt, lens distortion, and depth perspective cause estimation error; GPS/radar remains ground truth.

### Public Datasets for Optional Fine-Tuning
- **UA-DETRAC** (multi-object highway traffic tracking)
- **COCO 2017** (standard vehicle classes)
- **KITTI Vision Benchmark** (automotive road scenes)

---

## 2. Exterior Vehicle Damage Inspection (`backend/app/ai/damage_detector.py`)

### Architecture
- **Optional Custom YOLOv8 Mode**: If you train custom weights on a public damage dataset (e.g., **CarDD** — Car Damage Detection dataset) and set `DAMAGE_MODEL_PATH`, AutoGuard AI runs neural bounding-box detection directly.
- **Zero-Cost Default Engine (OpenCV Multi-Feature Surface Anomaly Analyzer)**:
  1. **Scratch / Crack Extraction**: Gaussian smoothing, interior margin mask, Canny edge detection, directional morphological closing, and Laplacian texture variance scoring.
  2. **Scuff / Discoloration / Dent Extraction**: Converts BGR frames to CIE `LAB` color space, computes local color-difference (`ΔE`) against a smoothed neighborhood baseline, and separates smooth shading depressions (`dent` candidates) from sharp surface discontinuities (`scuff_discoloration` candidates).
  3. **Non-Maximum Suppression (NMS)**: Removes duplicate overlapping regions and caps output to the strongest candidates.

### Honest Limitations
- Only **visible surface anomalies** can be highlighted. Reflections, mud, glare, water droplets, and shadows can produce false positives.
- Hidden structural, chassis, frame, airbag, or mechanical damage **cannot** be confirmed from a 2D photograph.
- This engine does **not** report fabricated deep-learning accuracy percentages.

---

## 3. Engine Telemetry Anomaly Detection (`backend/app/ai/anomaly_detector.py`)

- **Model**: `scikit-learn` `IsolationForest` (`n_estimators=120`, `contamination=0.05`, `random_state=42`) with `StandardScaler`.
- **Features**: `[rpm, coolant_temp_c, vehicle_speed_kmh, engine_load_pct, battery_voltage]`.
- **Training Envelope**: Deterministically fitted at startup on realistic passenger-car operating regimes (idle, city cruise, highway cruise, acceleration) — zero paid APIs and zero external downloads.
- **Hybrid Safety Layer**: Pairs the normalized ML risk index (`0–100`) with deterministic physical thresholds (e.g., coolant ≥ 108 °C, battery < 12.1 V, RPM ≥ 5500) so critical safety warnings are never missed.

---

## 4. Transparent Health Scoring (`backend/app/ai/health_scorer.py`)

- Default configurable weights: Engine `28%`, Tyre `22%`, Oil `18%`, Exterior `17%`, Maintenance `15%`.
- **No Fabricated Scores**: Modules without readings are flagged `Insufficient Data` and excluded. Weights are dynamically re-normalized over available modules only when at least 2 modules contain data.
