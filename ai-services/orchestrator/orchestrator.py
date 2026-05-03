"""
Main Orchestrator Module
Coordinates detection services and sends violations to backend.

Supports two modes:
  - HTTP mode: calls microservices via REST API (default, for distributed deployment)
  - Direct mode: loads models in-process for maximum speed (single-machine deployment)
"""

import httpx
import sys
import os
from datetime import datetime, timedelta

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.contracts import ViolationEvent
from common.utils import (
    encode_image_base64, get_iso_timestamp,
    compute_iou, get_head_region, box_overlap,
)
from common.config import (
    HELMET_SERVICE_URL,
    TRIPLE_RIDE_SERVICE_URL,
    ANPR_SERVICE_URL,
    BACKEND_URL,
    AI_API_KEY,
    CONGESTION_UPDATE_INTERVAL,
    YOLO_MODEL_PATH,
    COCO_CLASSES,
    NMS_IOU_THRESHOLD,
    FRAME_RESIZE_WIDTH,
    TRIPLE_RIDE_CONFIDENCE_THRESHOLD,
    HELMET_CONFIDENCE_THRESHOLD,
    HELMET_HEAD_CONFIDENCE,
    PLATE_CONFIDENCE_THRESHOLD,
    RIDER_MOTO_EXPAND_X,
    RIDER_MOTO_EXPAND_Y,
    RIDER_HEAD_RATIO,
    HELMET_HEAD_IOU_THRESHOLD,
    HELMET_MODEL_PATH,
    PLATE_MODEL_PATH,
)

try:
    from orchestrator.rules import (
        DeduplicationManager,
        CongestionEstimator,
        SpeedCalculator,
        StopLineChecker
    )
except ImportError:
    from rules import (
        DeduplicationManager,
        CongestionEstimator,
        SpeedCalculator,
        StopLineChecker
    )

from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pathlib


class Orchestrator:
    """
    Main orchestrator for AI detection pipeline.

    For each frame:
    1. Detect riders (person + motorcycle) via COCO model
    2. Check helmet violations via trained helmet model
    3. Check triple ride violations (3+ persons on one motorcycle)
    4. If any violation, run ANPR for plate reading
    5. Apply deduplication
    6. Send to backend
    """

    def __init__(self, camera_id: Optional[str] = None, camera_config: Optional[dict] = None,
                 direct_mode: bool = True):
        """
        Args:
            camera_id: Camera identifier to fetch config for
            camera_config: Camera configuration from backend
            direct_mode: If True, load models in-process instead of calling HTTP services
        """
        self.camera_id = camera_id
        self.client = httpx.Client(timeout=30.0)
        self.direct_mode = direct_mode

        if camera_config:
            self.camera_config = camera_config
        elif camera_id:
            self.camera_config = self._fetch_camera_config(camera_id)
        else:
            self.camera_config = {}

        # Initialize rule engines
        self.dedup = DeduplicationManager()
        self.congestion = CongestionEstimator()
        self.speed_calc = SpeedCalculator(self.camera_config.get('calibration'))
        self.stop_line_checker = StopLineChecker(self.camera_config.get('stopLine'))

        # ── Load models for direct inference ──
        self._coco_model = None
        self._helmet_model = None
        self._plate_model = None
        self._tracker = None

        if direct_mode:
            self._load_models()
        else:
            self._init_tracker_only()

        self._track_history: Dict[str, List[Tuple[Tuple[float, float], datetime]]] = {}
        self._last_congestion_update = datetime.utcnow()

        self.stats = {
            "frames_processed": 0,
            "violations_detected": 0,
            "violations_sent": 0,
            "duplicates_skipped": 0,
            "red_light_violations": 0,
            "speed_violations": 0,
            "errors": 0
        }

    def _load_models(self):
        """Load all YOLO models for direct in-process inference."""
        import torch
        _orig = torch.load
        def _patch(*a, **kw):
            kw.setdefault('weights_only', False)
            return _orig(*a, **kw)
        torch.load = _patch

        from ultralytics import YOLO

        # COCO model for person/motorcycle detection
        print(f"[Direct Mode] Loading COCO model: {YOLO_MODEL_PATH}")
        self._coco_model = YOLO(YOLO_MODEL_PATH)
        print(f"  Classes: {len(self._coco_model.names)} COCO classes")

        # Trained helmet model
        if pathlib.Path(HELMET_MODEL_PATH).exists():
            print(f"[Direct Mode] Loading helmet model: {HELMET_MODEL_PATH}")
            self._helmet_model = YOLO(HELMET_MODEL_PATH)
            print(f"  Classes: {self._helmet_model.names}")
        else:
            print(f"[Direct Mode] WARNING: Helmet model not found at {HELMET_MODEL_PATH}")

        # Trained plate model
        if pathlib.Path(PLATE_MODEL_PATH).exists():
            print(f"[Direct Mode] Loading plate model: {PLATE_MODEL_PATH}")
            self._plate_model = YOLO(PLATE_MODEL_PATH)
            print(f"  Classes: {self._plate_model.names}")
        else:
            print(f"[Direct Mode] WARNING: Plate model not found at {PLATE_MODEL_PATH}")

        # Object tracker
        try:
            from common.tracker import ObjectTracker
            self._tracker = ObjectTracker(self._coco_model)
            print("[Direct Mode] Object tracker (BoT-SORT) initialized")
        except Exception as e:
            print(f"[Direct Mode] Tracker init failed (non-fatal): {e}")

    def _init_tracker_only(self):
        """Initialize tracker for HTTP mode."""
        try:
            import torch
            _orig = torch.load
            def _patch(*a, **kw):
                kw.setdefault('weights_only', False)
                return _orig(*a, **kw)
            torch.load = _patch
            from ultralytics import YOLO
            from common.tracker import ObjectTracker
            tracker_model = YOLO(YOLO_MODEL_PATH)
            self._tracker = ObjectTracker(tracker_model)
            print("Object tracker (BoT-SORT) initialized for HTTP mode")
        except Exception as e:
            print(f"Tracker init failed (non-fatal): {e}")

    def _fetch_camera_config(self, camera_id: str) -> dict:
        try:
            response = self.client.get(
                f"{BACKEND_URL}/api/cameras/{camera_id}",
                headers={"X-AI-KEY": AI_API_KEY}
            )
            if response.status_code == 200:
                data = response.json()
                config = data.get('camera', data.get('data', {}))
                print(f"Loaded camera config for {camera_id}")
                return config
            else:
                print(f"Failed to fetch camera config: {response.status_code}")
                return {}
        except Exception as e:
            print(f"Error fetching camera config: {e}")
            return {}

    def _send_congestion_update(self, camera_id: str):
        level, count = self.congestion.get_level(camera_id)
        now = datetime.utcnow()
        try:
            response = self.client.post(
                f"{BACKEND_URL}/api/congestion",
                json={
                    "cameraId": camera_id,
                    "level": level,
                    "vehicleCount": count,
                    "windowStart": (now - timedelta(seconds=60)).isoformat() + "Z",
                    "windowEnd": now.isoformat() + "Z"
                },
                headers={"X-AI-KEY": AI_API_KEY}
            )
            if response.status_code in [200, 201]:
                print(f"Congestion update sent: {camera_id} - {level} ({count} vehicles)")
        except Exception as e:
            print(f"Error sending congestion: {e}")

    def process_frame(self, frame_data: Dict[str, Any]) -> List[ViolationEvent]:
        """Process a single frame through all detection pipelines."""
        violations = []
        frame = frame_data['frame']
        original_frame = frame_data.get('originalFrame', frame)
        camera_id = frame_data['cameraId']
        timestamp = frame_data['timestamp']

        self.stats["frames_processed"] += 1

        # Periodic congestion update
        now = datetime.utcnow()
        if (now - self._last_congestion_update).total_seconds() >= CONGESTION_UPDATE_INTERVAL:
            self._send_congestion_update(camera_id)
            self._last_congestion_update = now

        # Run tracker for stable track IDs
        track_ids_in_frame = []
        if self._tracker:
            try:
                tracked = self._tracker.track(
                    frame,
                    conf=TRIPLE_RIDE_CONFIDENCE_THRESHOLD,
                    iou=NMS_IOU_THRESHOLD,
                    imgsz=FRAME_RESIZE_WIDTH,
                    classes=[COCO_CLASSES['person'], COCO_CLASSES['motorcycle']],
                )
                track_ids_in_frame = [str(d.track_id) for d in tracked if d.track_id >= 0]
                for d in tracked:
                    if d.class_id in (COCO_CLASSES['motorcycle'], COCO_CLASSES.get('car', 2),
                                       COCO_CLASSES.get('bus', 5), COCO_CLASSES.get('truck', 7)):
                        self.congestion.add_vehicle(camera_id, str(d.track_id))
            except Exception as e:
                print(f"Tracking error (non-fatal): {e}")

        if self.direct_mode and self._coco_model:
            return self._process_frame_direct(
                frame, original_frame, camera_id, timestamp, track_ids_in_frame
            )
        else:
            return self._process_frame_http(
                frame, original_frame, camera_id, timestamp, track_ids_in_frame
            )

    def _process_frame_direct(self, frame, original_frame, camera_id, timestamp,
                               track_ids_in_frame) -> List[ViolationEvent]:
        """Direct in-process inference — maximum speed and accuracy."""
        violations = []

        # ── Step 1: COCO model — find persons + motorcycles ──
        coco_results = self._coco_model(
            frame,
            conf=TRIPLE_RIDE_CONFIDENCE_THRESHOLD,
            iou=NMS_IOU_THRESHOLD,
            imgsz=FRAME_RESIZE_WIDTH,
            classes=[COCO_CLASSES['person'], COCO_CLASSES['motorcycle']],
            verbose=False,
        )

        persons = []
        motorcycles = []

        for result in coco_results:
            for box in result.boxes:
                cls = int(box.cls[0])
                conf = float(box.conf[0])
                xyxy = box.xyxy[0].cpu().numpy().tolist()
                if cls == COCO_CLASSES['person']:
                    persons.append((xyxy, conf))
                elif cls == COCO_CLASSES['motorcycle']:
                    motorcycles.append((xyxy, conf))

        # ── Step 2: Find riders ──
        riders = []
        used_persons = set()
        rider_to_moto = {}

        for moto_box, moto_conf in motorcycles:
            moto_riders = []
            for i, (person_box, person_conf) in enumerate(persons):
                if i in used_persons:
                    continue
                if self._person_on_motorcycle(person_box, moto_box):
                    moto_riders.append((person_box, person_conf, i))
                    used_persons.add(i)
                    riders.append((person_box, person_conf))

            rider_to_moto[id(moto_box)] = moto_riders

            # ── Triple ride check ──
            if len(moto_riders) >= 3:
                max_conf = max(r[1] for r in moto_riders)
                track_id = track_ids_in_frame[0] if track_ids_in_frame else None
                violation = self._create_violation_event(
                    camera_id=camera_id,
                    timestamp=timestamp,
                    violation_type='TRIPLE_RIDE',
                    confidence=max_conf,
                    meta={'riderCount': len(moto_riders)},
                    proof_image=encode_image_base64(original_frame),
                    track_id=track_id,
                )
                if violation:
                    violations.append(violation)
                    self.stats["violations_detected"] += 1

        # ── Step 3: Helmet check (two-model fusion) ──
        if riders and self._helmet_model:
            helmet_results = self._helmet_model(
                frame,
                conf=HELMET_HEAD_CONFIDENCE,
                iou=NMS_IOU_THRESHOLD,
                imgsz=FRAME_RESIZE_WIDTH,
                verbose=False,
            )

            helmet_heads = []
            for result in helmet_results:
                for box in result.boxes:
                    conf = float(box.conf[0])
                    xyxy = box.xyxy[0].cpu().numpy().tolist()
                    helmet_heads.append((xyxy, conf))

            # Check each rider for helmet
            for person_box, person_conf in riders:
                head_region = get_head_region(person_box, RIDER_HEAD_RATIO)
                has_helmet = False

                for h_box, h_conf in helmet_heads:
                    iou = compute_iou(head_region, h_box)
                    overlap = box_overlap(h_box, head_region, threshold=0.05)
                    if iou >= HELMET_HEAD_IOU_THRESHOLD or overlap:
                        has_helmet = True
                        break

                if not has_helmet:
                    track_id = track_ids_in_frame[0] if track_ids_in_frame else None
                    violation = self._create_violation_event(
                        camera_id=camera_id,
                        timestamp=timestamp,
                        violation_type='HELMET',
                        confidence=person_conf,
                        meta={'riderCount': len(riders)},
                        proof_image=encode_image_base64(original_frame),
                        track_id=track_id,
                    )
                    if violation:
                        violations.append(violation)
                        self.stats["violations_detected"] += 1
                    break  # One helmet violation per frame is enough

        # ── Step 4: ANPR if violations detected ──
        if violations and self._plate_model:
            plate_text, plate_crop = self._detect_plate_direct(frame)
            if plate_text:
                for v in violations:
                    v.plateText = plate_text
                    v.plateCropBase64 = plate_crop

        return violations

    def _detect_plate_direct(self, frame) -> Tuple[Optional[str], Optional[str]]:
        """Direct plate detection + OCR."""
        results = self._plate_model(
            frame,
            conf=PLATE_CONFIDENCE_THRESHOLD,
            iou=NMS_IOU_THRESHOLD,
            imgsz=FRAME_RESIZE_WIDTH,
            verbose=False,
        )

        best_box = None
        best_conf = 0.0

        for result in results:
            for box in result.boxes:
                conf = float(box.conf[0])
                if conf > best_conf:
                    best_conf = conf
                    best_box = box.xyxy[0].cpu().numpy().tolist()

        if best_box is None:
            return None, None

        x1, y1, x2, y2 = [int(v) for v in best_box]
        h, w = frame.shape[:2]
        pad_x = max(5, int((x2 - x1) * 0.08))
        pad_y = max(3, int((y2 - y1) * 0.12))
        x1 = max(0, x1 - pad_x)
        y1 = max(0, y1 - pad_y)
        x2 = min(w, x2 + pad_x)
        y2 = min(h, y2 + pad_y)

        plate_crop = frame[y1:y2, x1:x2]
        if plate_crop.size == 0:
            return None, None

        # Run OCR via ANPR service (HTTP call for OCR since EasyOCR is heavy)
        try:
            crop_b64 = encode_image_base64(plate_crop)
            response = self.client.post(
                f"{ANPR_SERVICE_URL}/detect/anpr",
                json={"image_base64": crop_b64}
            )
            response.raise_for_status()
            data = response.json()
            if data.get('plateDetected'):
                return data.get('plateText'), data.get('plateCropBase64')
        except Exception as e:
            print(f"OCR call failed: {e}")

        return None, encode_image_base64(plate_crop)

    def _person_on_motorcycle(self, person_box, moto_box):
        """Check if person is riding motorcycle."""
        expanded_moto = [
            moto_box[0] - RIDER_MOTO_EXPAND_X,
            moto_box[1] - RIDER_MOTO_EXPAND_Y,
            moto_box[2] + RIDER_MOTO_EXPAND_X,
            moto_box[3] + 30,
        ]

        px_center = (person_box[0] + person_box[2]) / 2
        py_center = (person_box[1] + person_box[3]) / 2

        in_area = (
            expanded_moto[0] <= px_center <= expanded_moto[2]
            and expanded_moto[1] <= py_center <= expanded_moto[3]
        )

        has_overlap = box_overlap(person_box, moto_box, threshold=0.1)
        return in_area or has_overlap

    def _process_frame_http(self, frame, original_frame, camera_id, timestamp,
                            track_ids_in_frame) -> List[ViolationEvent]:
        """HTTP microservice mode — calls each service via REST."""
        violations = []
        frame_b64 = encode_image_base64(frame)

        # Helmet detection
        helmet_result = self._call_service(
            f"{HELMET_SERVICE_URL}/detect/helmet",
            {"image_base64": frame_b64}
        )
        if helmet_result and helmet_result.get('helmetViolation'):
            track_id = track_ids_in_frame[0] if track_ids_in_frame else None
            violation = self._create_violation_event(
                camera_id=camera_id,
                timestamp=timestamp,
                violation_type='HELMET',
                confidence=helmet_result['confidence'],
                meta={'riderCount': helmet_result.get('riderCount', 1)},
                proof_image=helmet_result.get('annotatedFrameBase64') or encode_image_base64(original_frame),
                track_id=track_id,
            )
            if violation:
                violations.append(violation)
                self.stats["violations_detected"] += 1

        # Triple ride detection
        triple_result = self._call_service(
            f"{TRIPLE_RIDE_SERVICE_URL}/detect/triple",
            {"image_base64": frame_b64}
        )
        if triple_result and triple_result.get('tripleRideViolation'):
            track_id = track_ids_in_frame[0] if track_ids_in_frame else None
            violation = self._create_violation_event(
                camera_id=camera_id,
                timestamp=timestamp,
                violation_type='TRIPLE_RIDE',
                confidence=triple_result['confidence'],
                meta={'riderCount': triple_result.get('riderCount', 3)},
                proof_image=triple_result.get('annotatedFrameBase64') or encode_image_base64(original_frame),
                track_id=track_id,
            )
            if violation:
                violations.append(violation)
                self.stats["violations_detected"] += 1

        # ANPR (if violations detected)
        if violations:
            anpr_result = self._call_service(
                f"{ANPR_SERVICE_URL}/detect/anpr",
                {"image_base64": frame_b64}
            )
            if anpr_result and anpr_result.get('plateDetected'):
                for v in violations:
                    v.plateText = anpr_result.get('plateText')
                    v.plateCropBase64 = anpr_result.get('plateCropBase64')

        return violations

    def _call_service(self, url: str, payload: dict) -> Optional[dict]:
        """Call a detection service via HTTP."""
        try:
            response = self.client.post(url, json=payload)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Service call error ({url}): {e}")
            self.stats["errors"] += 1
            return None

    def _create_violation_event(self, camera_id, timestamp, violation_type,
                                 confidence, meta=None, proof_image=None,
                                 track_id=None) -> Optional[ViolationEvent]:
        if not self.dedup.should_process(camera_id, None, violation_type, track_id):
            print(f"Duplicate violation skipped: {violation_type}")
            self.stats["duplicates_skipped"] += 1
            return None

        return ViolationEvent(
            cameraId=camera_id,
            timestamp=timestamp,
            violationType=violation_type,
            confidence=confidence,
            meta=meta or {},
            proofImageBase64=proof_image,
            trackId=track_id,
        )

    def send_to_backend(self, violation: ViolationEvent) -> bool:
        try:
            response = self.client.post(
                f"{BACKEND_URL}/api/ai/violations",
                json=violation.model_dump(),
                headers={"X-AI-KEY": AI_API_KEY}
            )
            response.raise_for_status()
            result = response.json()
            print(f"Sent violation: {violation.violationType} "
                  f"(ID: {result.get('data', {}).get('violationId', 'N/A')})")
            self.stats["violations_sent"] += 1
            return True
        except Exception as e:
            print(f"Backend send error: {e}")
            self.stats["errors"] += 1
            return False

    def get_stats(self) -> Dict:
        return {
            **self.stats,
            "mode": "direct" if self.direct_mode else "http",
            "dedup_stats": self.dedup.get_stats()
        }

    def close(self):
        self.client.close()
        print("\nOrchestrator Statistics:")
        for key, value in self.stats.items():
            print(f"  {key}: {value}")
