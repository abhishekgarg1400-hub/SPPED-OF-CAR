"""
Genuine OpenCV + Optional YOLOv8 Vehicle Detection, Tracking & Calibrated Speed Estimation.

Key engineering principles:
- Uses YOLOv8 (ultralytics) for car/motorbike/bus/truck detection whenever installed.
- Gracefully falls back to OpenCV MOG2 background subtraction + morphological filtering
  when YOLOv8 weights are unavailable, and ALWAYS reports the exact active detector.
- Uses a deterministic IoU + Centroid multi-object tracker assigning persistent unique IDs.
- Converts pixel displacement into km/h ONLY when camera calibration (reference distance
  in meters + reference pixel span) is supplied; otherwise flags estimates as UNCALIBRATED.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from app.core.config import ANNOTATED_DIR, settings

COCO_VEHICLE_CLASSES = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

CLASS_COLORS = {
    "car": (0, 212, 255),
    "motorcycle": (168, 85, 247),
    "bus": (245, 158, 11),
    "truck": (59, 130, 246),
    "vehicle": (0, 212, 255),
}


@dataclass
class TrackState:
    track_id: int
    label: str
    centroid: tuple[float, float]
    bbox: tuple[int, int, int, int]  # x1, y1, x2, y2
    history: list[tuple[int, float, float]] = field(default_factory=list)  # (frame_idx, cx, cy)
    speeds_kmh: list[float] = field(default_factory=list)
    px_per_sec_samples: list[float] = field(default_factory=list)
    disappeared: int = 0
    overspeed: bool = False
    max_speed_kmh: float = 0.0
    last_confidence: float = 0.0


class CentroidIoUTracker:
    """Lightweight persistent multi-object tracker combining centroid distance and bbox IoU."""

    def __init__(self, max_disappeared: int = 18, max_distance_px: float = 110.0):
        self.next_id = 1
        self.tracks: dict[int, TrackState] = {}
        self.max_disappeared = max_disappeared
        self.max_distance_px = max_distance_px

    @staticmethod
    def _iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
        ax1, ay1, ax2, ay2 = a
        bx1, by1, bx2, by2 = b
        ix1, iy1 = max(ax1, bx1), max(ay1, by1)
        ix2, iy2 = min(ax2, bx2), min(ay2, by2)
        iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
        inter = iw * ih
        if inter == 0:
            return 0.0
        area_a = max(1, (ax2 - ax1) * (ay2 - ay1))
        area_b = max(1, (bx2 - bx1) * (by2 - by1))
        return inter / float(area_a + area_b - inter)

    def update(
        self,
        detections: list[tuple[tuple[int, int, int, int], str, float]],
        frame_idx: int,
    ) -> list[TrackState]:
        if not detections:
            for tid in list(self.tracks.keys()):
                self.tracks[tid].disappeared += 1
                if self.tracks[tid].disappeared > self.max_disappeared:
                    del self.tracks[tid]
            return []

        if not self.tracks:
            for bbox, label, conf in detections:
                cx = (bbox[0] + bbox[2]) / 2.0
                cy = (bbox[1] + bbox[3]) / 2.0
                self.tracks[self.next_id] = TrackState(
                    track_id=self.next_id,
                    label=label,
                    centroid=(cx, cy),
                    bbox=bbox,
                    history=[(frame_idx, cx, cy)],
                    last_confidence=conf,
                )
                self.next_id += 1
            return list(self.tracks.values())

        track_ids = list(self.tracks.keys())
        matched_tracks: set[int] = set()
        matched_dets: set[int] = set()

        # Score candidate pairs: higher IoU + smaller centroid distance wins
        candidates: list[tuple[float, int, int]] = []
        for tid in track_ids:
            tr = self.tracks[tid]
            for di, (bbox, _, _) in enumerate(detections):
                cx = (bbox[0] + bbox[2]) / 2.0
                cy = (bbox[1] + bbox[3]) / 2.0
                dist = math.hypot(tr.centroid[0] - cx, tr.centroid[1] - cy)
                iou = self._iou(tr.bbox, bbox)
                if dist <= self.max_distance_px or iou >= 0.15:
                    score = iou * 2.0 + max(0.0, 1.0 - dist / self.max_distance_px)
                    candidates.append((score, tid, di))

        candidates.sort(key=lambda item: item[0], reverse=True)
        for _, tid, di in candidates:
            if tid in matched_tracks or di in matched_dets:
                continue
            bbox, label, conf = detections[di]
            cx = (bbox[0] + bbox[2]) / 2.0
            cy = (bbox[1] + bbox[3]) / 2.0
            tr = self.tracks[tid]
            tr.bbox = bbox
            tr.centroid = (cx, cy)
            tr.label = label
            tr.disappeared = 0
            tr.last_confidence = conf
            tr.history.append((frame_idx, cx, cy))
            if len(tr.history) > 45:
                tr.history = tr.history[-45:]
            matched_tracks.add(tid)
            matched_dets.add(di)

        for tid in track_ids:
            if tid not in matched_tracks:
                self.tracks[tid].disappeared += 1
                if self.tracks[tid].disappeared > self.max_disappeared:
                    del self.tracks[tid]

        for di, (bbox, label, conf) in enumerate(detections):
            if di not in matched_dets:
                cx = (bbox[0] + bbox[2]) / 2.0
                cy = (bbox[1] + bbox[3]) / 2.0
                self.tracks[self.next_id] = TrackState(
                    track_id=self.next_id,
                    label=label,
                    centroid=(cx, cy),
                    bbox=bbox,
                    history=[(frame_idx, cx, cy)],
                    last_confidence=conf,
                )
                self.next_id += 1

        return [tr for tr in self.tracks.values() if tr.disappeared == 0]


class VehicleSpeedDetector:
    """Detects vehicles, tracks unique IDs, and computes calibrated speed estimates."""

    def __init__(self) -> None:
        self._yolo = None
        self._yolo_load_attempted = False
        self.model_name = "OpenCV MOG2 Motion Detector + Centroid/IoU Tracker (Fallback)"

    def _ensure_yolo(self) -> None:
        if self._yolo_load_attempted:
            return
        self._yolo_load_attempted = True
        try:
            from ultralytics import YOLO  # type: ignore

            model_path = settings.YOLO_MODEL_PATH
            self._yolo = YOLO(model_path)
            self.model_name = f"YOLOv8 ({Path(model_path).name}) + Centroid/IoU Tracker"
        except Exception:
            self._yolo = None
            self.model_name = (
                "OpenCV MOG2 Motion Detector + Centroid/IoU Tracker "
                "(Install backend/requirements-yolo.txt for YOLOv8 neural detection)"
            )

    def get_status(self) -> dict:
        self._ensure_yolo()
        return {
            "yolo_active": self._yolo is not None,
            "model_used": self.model_name,
            "supported_classes": list(COCO_VEHICLE_CLASSES.values()),
            "fallback_available": True,
        }

    def _detect_with_yolo(self, frame: np.ndarray) -> list[tuple[tuple[int, int, int, int], str, float]]:
        results = self._yolo.predict(frame, verbose=False, conf=0.35, classes=[2, 3, 5, 7])
        detections: list[tuple[tuple[int, int, int, int], str, float]] = []
        if not results:
            return detections
        boxes = results[0].boxes
        if boxes is None:
            return detections
        for box in boxes:
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
            label = COCO_VEHICLE_CLASSES.get(cls_id, "vehicle")
            detections.append(((x1, y1, x2, y2), label, round(conf, 2)))
        return detections

    @staticmethod
    def _classify_contour(w: int, h: int, area: float) -> str:
        aspect = w / float(max(1, h))
        if area > 14000 and aspect >= 1.7:
            return "bus"
        if area > 11000:
            return "truck"
        if area < 2600 and aspect < 1.1:
            return "motorcycle"
        return "car"

    def _detect_with_mog2(
        self, frame: np.ndarray, bg_subtractor: cv2.BackgroundSubtractorMOG2
    ) -> list[tuple[tuple[int, int, int, int], str, float]]:
        fg = bg_subtractor.apply(frame)
        _, thresh = cv2.threshold(fg, 210, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        cleaned = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel, iterations=2)
        cleaned = cv2.dilate(cleaned, kernel, iterations=2)

        contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections: list[tuple[tuple[int, int, int, int], str, float]] = []
        frame_area = frame.shape[0] * frame.shape[1]
        min_area = max(950.0, frame_area * 0.0022)
        max_area = frame_area * 0.35
        for c in contours:
            area = cv2.contourArea(c)
            if area < min_area or area > max_area:
                continue
            x, y, w, h = cv2.boundingRect(c)
            if w < 30 or h < 22:
                continue
            aspect = w / float(max(1, h))
            if aspect > 5.0 or aspect < 0.25:
                continue
            label = self._classify_contour(w, h, area)
            # Heuristic foreground solidity score (not a neural network probability)
            solidity = round(min(0.95, max(0.35, area / float(max(1, w * h)))), 2)
            detections.append(((x, y, x + w, y + h), label, solidity))
        return detections

    def extract_preview_frame(self, video_path: Path) -> dict:
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError("Unable to open uploaded video file.")
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        # Grab frame slightly after start so camera exposure/fade-in settles
        target_frame = min(max(0, total_frames // 6), 15) if total_frames > 0 else 0
        if target_frame > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
        ok, frame = cap.read()
        if not ok:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            raise ValueError("Could not decode a preview frame from the video.")

        preview_name = f"speed_preview_{uuid.uuid4().hex[:10]}.jpg"
        preview_path = ANNOTATED_DIR / preview_name
        cv2.imwrite(str(preview_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 88])
        return {
            "preview_url": f"/media/annotated/{preview_name}",
            "width": width,
            "height": height,
            "fps": round(fps, 2),
            "total_frames": total_frames,
            "duration_s": round(total_frames / fps, 2) if fps > 0 else 0.0,
        }

    def process_video(
        self,
        video_path: Path,
        speed_limit_kmh: float = 80.0,
        reference_distance_m: Optional[float] = None,
        reference_pixels: Optional[float] = None,
        calibration_line: Optional[tuple[int, int, int, int]] = None,
        max_frames: int = 360,
    ) -> dict:
        self._ensure_yolo()
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError("Unable to open video file for processing.")

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
        if fps <= 1.0 or math.isnan(fps):
            fps = 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 720)

        # Resize very large frames for smooth laptop CPU speed
        scale = 1.0
        if width > 960:
            scale = 960.0 / width
        proc_w = int(width * scale)
        proc_h = int(height * scale)

        is_calibrated = False
        pixels_per_meter: Optional[float] = None
        if reference_distance_m and reference_distance_m > 0 and reference_pixels and reference_pixels > 0:
            pixels_per_meter = (reference_pixels * scale) / reference_distance_m
            is_calibrated = True

        tracker = CentroidIoUTracker(max_disappeared=15, max_distance_px=95.0 * max(0.75, scale))
        bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=180, varThreshold=42, detectShadows=True
        )

        # Output annotated preview image & MP4 video
        session_tag = uuid.uuid4().hex[:10]
        out_video_name = f"speed_annotated_{session_tag}.mp4"
        out_video_path = ANNOTATED_DIR / out_video_name
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(out_video_path), fourcc, min(fps, 30.0), (proc_w, proc_h))

        best_frame: Optional[np.ndarray] = None
        best_frame_score = -1
        frame_idx = 0
        all_tracks: dict[int, TrackState] = {}
        class_counts: dict[str, int] = {}

        while frame_idx < max_frames:
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            if scale != 1.0:
                frame = cv2.resize(frame, (proc_w, proc_h), interpolation=cv2.INTER_AREA)

            if self._yolo is not None:
                detections = self._detect_with_yolo(frame)
            else:
                detections = self._detect_with_mog2(frame, bg_subtractor)
                # Warm up background model for first 4 frames to avoid noise bursts
                if frame_idx < 4:
                    detections = []

            active_tracks = tracker.update(detections, frame_idx)
            annotated = frame.copy()

            # Draw calibration reference line if provided
            if calibration_line is not None:
                lx1, ly1, lx2, ly2 = [int(v * scale) for v in calibration_line]
                cv2.line(annotated, (lx1, ly1), (lx2, ly2), (250, 204, 21), 2, cv2.LINE_AA)
                cv2.circle(annotated, (lx1, ly1), 5, (250, 204, 21), -1)
                cv2.circle(annotated, (lx2, ly2), 5, (250, 204, 21), -1)
                ref_lbl = f"REF: {reference_distance_m:.1f} m" if reference_distance_m else "REF LINE"
                cv2.putText(
                    annotated,
                    ref_lbl,
                    (min(lx1, lx2), max(18, min(ly1, ly2) - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.52,
                    (250, 204, 21),
                    2,
                    cv2.LINE_AA,
                )

            for tr in active_tracks:
                all_tracks[tr.track_id] = tr
                # Compute smoothed speed over last ~6 frames
                est_speed_kmh: Optional[float] = None
                est_px_sec: Optional[float] = None
                if len(tr.history) >= 5:
                    f0, x0, y0 = tr.history[-5]
                    f1, x1, y1 = tr.history[-1]
                    df = max(1, f1 - f0)
                    dt = df / fps
                    px_dist = math.hypot(x1 - x0, y1 - y0)
                    est_px_sec = px_dist / dt
                    tr.px_per_sec_samples.append(est_px_sec)
                    if is_calibrated and pixels_per_meter and pixels_per_meter > 0:
                        meters = px_dist / pixels_per_meter
                        speed_kmh = (meters / dt) * 3.6
                        # Reject extreme tracking jumps
                        if 0.5 <= speed_kmh <= 240.0:
                            tr.speeds_kmh.append(speed_kmh)
                            est_speed_kmh = float(np.median(tr.speeds_kmh[-8:]))
                            tr.max_speed_kmh = max(tr.max_speed_kmh, est_speed_kmh)
                            if est_speed_kmh > speed_limit_kmh:
                                tr.overspeed = True

                x1, y1, x2, y2 = tr.bbox
                base_color = (68, 68, 239) if tr.overspeed else CLASS_COLORS.get(tr.label, (0, 212, 255))
                cv2.rectangle(annotated, (x1, y1), (x2, y2), base_color, 2)

                if est_speed_kmh is not None:
                    tag = f"ID #{tr.track_id} {tr.label.upper()} | {est_speed_kmh:.1f} km/h"
                    if tr.overspeed:
                        tag += " OVERSPEED"
                elif est_px_sec is not None:
                    tag = f"ID #{tr.track_id} {tr.label.upper()} | {est_px_sec:.0f} px/s (UNCAL)"
                else:
                    tag = f"ID #{tr.track_id} {tr.label.upper()}"

                (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
                ly = max(th + 8, y1 - 6)
                cv2.rectangle(annotated, (x1, ly - th - 6), (x1 + tw + 8, ly + 3), base_color, -1)
                cv2.putText(
                    annotated,
                    tag,
                    (x1 + 4, ly - 2),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.48,
                    (10, 14, 24),
                    2,
                    cv2.LINE_AA,
                )

                # Motion trail
                pts = [(int(px), int(py)) for _, px, py in tr.history[-10:]]
                for idx in range(1, len(pts)):
                    cv2.line(annotated, pts[idx - 1], pts[idx], base_color, 2, cv2.LINE_AA)

            # HUD Overlay
            status_text = (
                f"CALIBRATED ({reference_distance_m:.1f}m) | Limit: {speed_limit_kmh:.0f} km/h"
                if is_calibrated
                else f"UNCALIBRATED (Set reference distance for km/h) | Frame {frame_idx + 1}"
            )
            cv2.rectangle(annotated, (0, 0), (proc_w, 34), (7, 11, 20), -1)
            cv2.putText(
                annotated,
                f"AutoGuard AI | {status_text}",
                (12, 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (16, 185, 129) if is_calibrated else (245, 158, 11),
                2,
                cv2.LINE_AA,
            )

            writer.write(annotated)

            frame_score = len(active_tracks) * 10 + (15 if any(t.speeds_kmh for t in active_tracks) else 0)
            if frame_score > best_frame_score:
                best_frame_score = frame_score
                best_frame = annotated.copy()

            frame_idx += 1

        cap.release()
        writer.release()

        # Save best annotated snapshot as JPEG for reliable browser rendering
        preview_name = f"speed_best_{session_tag}.jpg"
        preview_path = ANNOTATED_DIR / preview_name
        if best_frame is not None:
            cv2.imwrite(str(preview_path), best_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])

        # Summarize unique tracked vehicles with sufficient presence (>= 4 frames)
        valid_tracks = [tr for tr in all_tracks.values() if len(tr.history) >= 4]
        if not valid_tracks and all_tracks:
            valid_tracks = list(all_tracks.values())

        vehicle_summaries: list[dict] = []
        measured_speeds: list[float] = []
        overspeed_count = 0

        for tr in sorted(valid_tracks, key=lambda t: t.track_id):
            class_counts[tr.label] = class_counts.get(tr.label, 0) + 1
            avg_spd = round(float(np.mean(tr.speeds_kmh)), 1) if tr.speeds_kmh else None
            max_spd = round(float(tr.max_speed_kmh), 1) if tr.speeds_kmh else None
            avg_px = round(float(np.mean(tr.px_per_sec_samples)), 1) if tr.px_per_sec_samples else None
            if max_spd is not None:
                measured_speeds.append(max_spd)
            if tr.overspeed:
                overspeed_count += 1
            vehicle_summaries.append(
                {
                    "track_id": tr.track_id,
                    "vehicle_class": tr.label,
                    "frames_tracked": len(tr.history),
                    "estimated_avg_speed_kmh": avg_spd,
                    "estimated_max_speed_kmh": max_spd,
                    "avg_pixel_rate_px_s": avg_px,
                    "is_calibrated": is_calibrated,
                    "overspeed": tr.overspeed,
                    "confidence_or_solidity": tr.last_confidence,
                }
            )

        return {
            "source_type": "video_calibrated" if is_calibrated else "video_uncalibrated",
            "is_calibrated": is_calibrated,
            "reference_distance_m": reference_distance_m if is_calibrated else None,
            "pixels_per_meter": round(pixels_per_meter, 3) if pixels_per_meter else None,
            "speed_limit_kmh": speed_limit_kmh,
            "frames_processed": frame_idx,
            "fps": round(fps, 2),
            "vehicles_detected": len(vehicle_summaries),
            "class_counts": class_counts,
            "overspeed_count": overspeed_count,
            "max_speed_kmh": round(max(measured_speeds), 1) if measured_speeds else None,
            "avg_speed_kmh": round(float(np.mean(measured_speeds)), 1) if measured_speeds else None,
            "model_used": self.model_name,
            "preview_image_url": f"/media/annotated/{preview_name}" if best_frame is not None else None,
            "annotated_video_url": f"/media/annotated/{out_video_name}",
            "detections": vehicle_summaries,
            "accuracy_note": (
                "Approximate 2D video-based speed estimate derived from user-supplied reference distance. "
                "Perspective distortion and camera angle affect precision; compare against GPS for ground truth."
                if is_calibrated
                else "Uncalibrated mode: no reference distance was provided, so only pixel displacement rates (px/s) "
                "are reported. Configure a reference line and distance in meters to estimate km/h."
            ),
        }

    def generate_demo_traffic_video(self, output_path: Path) -> Path:
        """
        Generates a clean synthetic traffic clip with moving cars, a bus, and a truck
        so users can test calibration + detection + tracking immediately even without
        having a local MP4 traffic video handy. Clearly labeled as synthetic demo video.
        """
        w, h, fps, n_frames = 800, 450, 25, 110
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(output_path), fourcc, fps, (w, h))

        vehicles = [
            {"x": -60.0, "y": 155, "w": 86, "h": 42, "v": 6.8, "color": (235, 165, 50), "label": "CAR"},
            {"x": 820.0, "y": 245, "w": 118, "h": 54, "v": -4.6, "color": (85, 195, 95), "label": "BUS"},
            {"x": -190.0, "y": 155, "w": 92, "h": 44, "v": 10.6, "color": (80, 90, 240), "label": "FAST"},
            {"x": 1020.0, "y": 245, "w": 78, "h": 38, "v": -5.8, "color": (245, 220, 90), "label": "CAR"},
        ]

        for i in range(n_frames):
            frame = np.full((h, w, 3), (34, 38, 44), dtype=np.uint8)
            # Asphalt road deck
            cv2.rectangle(frame, (0, 115), (w, 335), (52, 56, 62), -1)
            cv2.line(frame, (0, 115), (w, 115), (220, 220, 220), 3)
            cv2.line(frame, (0, 335), (w, 335), (220, 220, 220), 3)
            # Dashed lane dividers (each dash ~30px, gap 30px -> reference markers!)
            for dx in range(0, w, 60):
                cv2.rectangle(frame, (dx, 222), (dx + 32, 228), (240, 210, 75), -1)

            # Sidewalk calibration markers spaced 200px apart (represents 10 meters)
            cv2.line(frame, (200, 95), (200, 115), (0, 212, 255), 3)
            cv2.line(frame, (400, 95), (400, 115), (0, 212, 255), 3)
            cv2.putText(frame, "10m REF", (272, 102), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 212, 255), 1)
            cv2.putText(
                frame,
                "SYNTHETIC DEMO TRAFFIC CLIP (20 px = 1 m)",
                (16, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (190, 200, 215),
                1,
            )

            for v in vehicles:
                vx = int(v["x"] + v["v"] * i)
                vy = int(v["y"])
                vw, vh = v["w"], v["h"]
                if -vw < vx < w + vw:
                    # Car body + windshield
                    cv2.rectangle(frame, (vx, vy), (vx + vw, vy + vh), v["color"], -1)
                    cv2.rectangle(frame, (vx + 14, vy + 7), (vx + vw - 16, vy + vh - 7), (25, 32, 42), -1)
                    cv2.rectangle(frame, (vx, vy), (vx + vw, vy + vh), (235, 235, 235), 1)
            writer.write(frame)

        writer.release()
        return output_path


speed_detector = VehicleSpeedDetector()
