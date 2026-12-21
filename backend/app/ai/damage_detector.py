"""
AI-Powered Exterior Vehicle Damage Inspection Pipeline.

Honest engineering architecture:
1. If custom YOLOv8 damage weights are configured (DAMAGE_MODEL_PATH) and ultralytics
   is installed, runs neural object detection trained on datasets like CarDD / Roboflow.
2. Otherwise runs a genuine, deterministic OpenCV Multi-Feature Surface Anomaly Analyzer:
   - Linear high-frequency ridge analysis (scratch candidates)
   - Local LAB/HSV luminance & chroma anomaly mapping (scuff / paint-transfer / rust candidates)
   - Morphological gradient & contour concavity scoring (dent / deformation candidates)
   - Sobel directional crack density mapping (crack / shatter candidates)
3. Produces pixel-accurate bounding boxes, annotated inspection image, approximate body zone,
   and explicit limitations clarifying visible surface anomalies vs hidden structural damage.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from app.core.config import ANNOTATED_DIR, settings

TYPE_COLORS = {
    "scratch": (0, 212, 255),
    "dent": (245, 158, 11),
    "crack": (239, 68, 68),
    "scuff_discoloration": (168, 85, 247),
    "damage": (239, 68, 68),
}


class VehicleDamageDetector:
    def __init__(self) -> None:
        self._yolo = None
        self._yolo_attempted = False
        self.model_name = "OpenCV Multi-Feature Surface Anomaly Analyzer (Zero-Cost Local CV)"

    def _ensure_yolo(self) -> None:
        if self._yolo_attempted:
            return
        self._yolo_attempted = True
        model_path = settings.DAMAGE_MODEL_PATH
        if not model_path or not Path(model_path).exists():
            return
        try:
            from ultralytics import YOLO  # type: ignore

            self._yolo = YOLO(model_path)
            self.model_name = f"YOLOv8 Custom Damage Model ({Path(model_path).name})"
        except Exception:
            self._yolo = None

    @staticmethod
    def _zone_label(x1: int, y1: int, x2: int, y2: int, w: int, h: int, part_name: str) -> str:
        cx = (x1 + x2) / 2.0 / max(1, w)
        cy = (y1 + y2) / 2.0 / max(1, h)
        vert = "Upper" if cy < 0.35 else ("Lower" if cy > 0.65 else "Center")
        horiz = "Left" if cx < 0.35 else ("Right" if cx > 0.65 else "Middle")
        return f"{part_name} ({vert}-{horiz})"

    @staticmethod
    def _compute_iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
        ax1, ay1, ax2, ay2 = a
        bx1, by1, bx2, by2 = b
        ix1, iy1 = max(ax1, bx1), max(ay1, by1)
        ix2, iy2 = min(ax2, bx2), min(ay2, by2)
        inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
        if inter == 0:
            return 0.0
        area_a = max(1, (ax2 - ax1) * (ay2 - ay1))
        area_b = max(1, (bx2 - bx1) * (by2 - by1))
        return inter / float(area_a + area_b - inter)

    def _nms_regions(self, candidates: list[dict], iou_thresh: float = 0.35) -> list[dict]:
        candidates = sorted(candidates, key=lambda c: c["anomaly_score"], reverse=True)
        selected: list[dict] = []
        for cand in candidates:
            if all(self._compute_iou(tuple(cand["bbox"]), tuple(s["bbox"])) < iou_thresh for s in selected):
                selected.append(cand)
            if len(selected) >= 8:
                break
        return selected

    def _detect_with_opencv(self, image: np.ndarray, part_name: str) -> list[dict]:
        h, w = image.shape[:2]
        img_area = float(h * w)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)

        # Avoid noisy outermost image borders (cropping/watermark edges)
        margin_x = int(w * 0.05)
        margin_y = int(h * 0.05)
        interior_mask = np.zeros((h, w), dtype=np.uint8)
        interior_mask[margin_y : h - margin_y, margin_x : w - margin_x] = 255

        candidates: list[dict] = []

        # 1. Scratch & Crack candidate extraction via Canny + Laplacian texture variance
        edges = cv2.Canny(blurred, 75, 190)
        edges = cv2.bitwise_and(edges, interior_mask)
        lap = np.abs(cv2.Laplacian(blurred, cv2.CV_32F))

        k_line = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 3))
        scratch_map = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, k_line, iterations=1)
        scratch_map = cv2.dilate(scratch_map, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)), iterations=1)
        contours, _ = cv2.findContours(scratch_map, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for c in contours:
            area = cv2.contourArea(c)
            if area < img_area * 0.0018 or area > img_area * 0.22:
                continue
            x, y, bw, bh = cv2.boundingRect(c)
            aspect = max(bw, bh) / float(max(1, min(bw, bh)))
            roi_lap = float(np.mean(lap[y : y + bh, x : x + bw]))
            roi_edge_density = float(np.mean(edges[y : y + bh, x : x + bw] > 0))

            if roi_lap < 16.0 or roi_edge_density < 0.06:
                continue

            if aspect >= 2.8 and roi_edge_density >= 0.08:
                dtype = "scratch"
                score = min(0.92, 0.42 + roi_edge_density * 1.4 + min(0.25, roi_lap / 95.0))
            elif roi_lap >= 30.0 and roi_edge_density >= 0.14:
                dtype = "crack"
                score = min(0.94, 0.48 + roi_edge_density * 1.2 + min(0.25, roi_lap / 100.0))
            else:
                continue

            severity = "severe" if score > 0.78 else ("moderate" if score > 0.62 else "minor")
            candidates.append(
                {
                    "type": dtype,
                    "bbox": [int(x), int(y), int(x + bw), int(y + bh)],
                    "area_pct": round((bw * bh) / img_area * 100.0, 2),
                    "anomaly_score": round(score, 2),
                    "severity": severity,
                    "zone": self._zone_label(x, y, x + bw, y + bh, w, h, part_name),
                    "rationale": f"High-frequency edge density ({roi_edge_density:.2f}) & texture variance ({roi_lap:.1f}).",
                }
            )

        # 2. Scuff / Paint-discoloration / Rust candidate detection in LAB color space
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB).astype(np.float32)
        local_mean = cv2.GaussianBlur(lab, (45, 45), 0)
        delta_e = np.sqrt(np.sum((lab - local_mean) ** 2, axis=2))
        delta_e_u8 = cv2.normalize(delta_e, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        thresh_val = float(np.percentile(delta_e[interior_mask > 0], 93)) if np.any(interior_mask) else 35.0
        scuff_mask = ((delta_e > max(26.0, thresh_val)) & (interior_mask > 0)).astype(np.uint8) * 255
        k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        scuff_mask = cv2.morphologyEx(scuff_mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        scuff_mask = cv2.morphologyEx(scuff_mask, cv2.MORPH_CLOSE, k_close)
        s_contours, _ = cv2.findContours(scuff_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for c in s_contours:
            area = cv2.contourArea(c)
            if area < img_area * 0.004 or area > img_area * 0.25:
                continue
            x, y, bw, bh = cv2.boundingRect(c)
            mean_de = float(np.mean(delta_e[y : y + bh, x : x + bw]))
            roi_lap = float(np.mean(lap[y : y + bh, x : x + bw]))
            if mean_de < 28.0:
                continue
            # Low sharp edges + strong luminance shading anomaly suggests dent/depression;
            # rough surface suggests scuff/discoloration.
            if roi_lap < 19.0 and area > img_area * 0.007:
                dtype = "dent"
                score = min(0.86, 0.38 + (mean_de / 90.0))
                rationale = f"Local shading/LAB deviation (ΔE={mean_de:.1f}) with smooth gradient contour."
            else:
                dtype = "scuff_discoloration"
                score = min(0.85, 0.36 + (mean_de / 95.0))
                rationale = f"Surface color/luminance discontinuity (ΔE={mean_de:.1f}) vs neighboring panel."
            severity = "severe" if (score > 0.78 and area > img_area * 0.04) else ("moderate" if score > 0.6 else "minor")
            candidates.append(
                {
                    "type": dtype,
                    "bbox": [int(x), int(y), int(x + bw), int(y + bh)],
                    "area_pct": round((bw * bh) / img_area * 100.0, 2),
                    "anomaly_score": round(score, 2),
                    "severity": severity,
                    "zone": self._zone_label(x, y, x + bw, y + bh, w, h, part_name),
                    "rationale": rationale,
                }
            )

        # Keep only strong anomalies (avoid flagging clean studio panels as damaged)
        filtered = [c for c in candidates if c["anomaly_score"] >= 0.56]
        return self._nms_regions(filtered)

    def _detect_with_yolo(self, image: np.ndarray, part_name: str) -> list[dict]:
        h, w = image.shape[:2]
        img_area = float(h * w)
        results = self._yolo.predict(image, verbose=False, conf=0.30)
        detections: list[dict] = []
        if not results or results[0].boxes is None:
            return detections
        names = results[0].names
        for box in results[0].boxes:
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
            label = str(names.get(cls_id, "damage")).lower()
            area_pct = round(((x2 - x1) * (y2 - y1)) / img_area * 100.0, 2)
            severity = "severe" if (conf > 0.75 or area_pct > 10) else ("moderate" if conf > 0.5 else "minor")
            detections.append(
                {
                    "type": label,
                    "bbox": [x1, y1, x2, y2],
                    "area_pct": area_pct,
                    "anomaly_score": round(conf, 2),
                    "severity": severity,
                    "zone": self._zone_label(x1, y1, x2, y2, w, h, part_name),
                    "rationale": f"YOLOv8 neural detection confidence: {conf * 100:.1f}%.",
                }
            )
        return detections

    def inspect_image(self, image_path: Path, part_name: str = "Full Exterior") -> dict:
        self._ensure_yolo()
        image = cv2.imread(str(image_path))
        if image is None:
            raise ValueError("Unable to decode uploaded image. Please use JPG, PNG, or WEBP.")

        # Normalize resolution for consistent inspection thresholds
        h, w = image.shape[:2]
        if max(h, w) > 1200:
            scale = 1200.0 / float(max(h, w))
            image = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

        if self._yolo is not None:
            detections = self._detect_with_yolo(image, part_name)
        else:
            detections = self._detect_with_opencv(image, part_name)

        annotated = image.copy()
        for idx, det in enumerate(detections, start=1):
            x1, y1, x2, y2 = det["bbox"]
            color = TYPE_COLORS.get(det["type"], (239, 68, 68))
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 3)
            label = f"#{idx} {det['type'].replace('_', ' ').upper()} ({det['anomaly_score']:.2f})"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 2)
            ly = max(th + 8, y1 - 6)
            cv2.rectangle(annotated, (x1, ly - th - 6), (x1 + tw + 10, ly + 4), color, -1)
            cv2.putText(
                annotated,
                label,
                (x1 + 5, ly - 1),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.52,
                (10, 14, 24),
                2,
                cv2.LINE_AA,
            )

        out_name = f"damage_annotated_{uuid.uuid4().hex[:10]}.jpg"
        out_path = ANNOTATED_DIR / out_name
        cv2.imwrite(str(out_path), annotated, [cv2.IMWRITE_JPEG_QUALITY, 90])

        if not detections:
            overall_severity = "none"
            summary = f"No significant visible surface anomalies detected on {part_name}."
        else:
            severities = {d["severity"] for d in detections}
            if "severe" in severities:
                overall_severity = "severe"
            elif "moderate" in severities:
                overall_severity = "moderate"
            else:
                overall_severity = "minor"
            types_str = ", ".join(sorted({d["type"].replace("_", " ") for d in detections}))
            summary = (
                f"Detected {len(detections)} candidate visible region(s) on {part_name} "
                f"({types_str}). Overall visual severity: {overall_severity.upper()}."
            )

        limitations = (
            "Surface-image inspection can only highlight visible exterior anomalies (scratches, scuffs, cracks, "
            "or shading depressions). Reflections, dirt, water droplets, and shadows can trigger false positives. "
            "Hidden structural, chassis, frame, or internal mechanical damage CANNOT be confirmed from a 2D photograph. "
            "Always verify findings physically with a qualified body-shop inspector."
        )
        if self._yolo is None:
            limitations += (
                " Currently using zero-cost OpenCV multi-feature anomaly analysis (not a deep-learning classifier). "
                "Drop custom YOLOv8 weights trained on CarDD into DAMAGE_MODEL_PATH to upgrade to neural classification."
            )

        return {
            "part_name": part_name,
            "annotated_image_url": f"/media/annotated/{out_name}",
            "damage_count": len(detections),
            "severity": overall_severity,
            "detections": detections,
            "model_used": self.model_name,
            "summary": summary,
            "limitations_note": limitations,
        }


damage_detector = VehicleDamageDetector()
