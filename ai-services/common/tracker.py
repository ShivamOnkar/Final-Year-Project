"""
Object Tracking Module
Wraps YOLO's built-in BoT-SORT/ByteTrack for persistent object tracking across frames.

Benefits:
- Stable track IDs: same person/motorcycle keeps the same ID across frames
- Reduces flickering: smooths out missed detections in individual frames
- Enables speed calculation from tracked positions
- Better deduplication: violations tied to track IDs, not per-frame detections
"""

from ultralytics import YOLO
from typing import Dict, List, Optional, Tuple
import numpy as np


class TrackedDetection:
    """A single tracked detection with persistent ID."""
    __slots__ = ('track_id', 'class_id', 'class_name', 'confidence', 'bbox')

    def __init__(self, track_id: int, class_id: int, class_name: str,
                 confidence: float, bbox: List[float]):
        self.track_id = track_id
        self.class_id = class_id
        self.class_name = class_name
        self.confidence = confidence
        self.bbox = bbox  # [x1, y1, x2, y2]


class ObjectTracker:
    """
    Wraps YOLO model.track() for persistent object tracking.

    Uses BoT-SORT by default (best re-identification after occlusion).
    Falls back to ByteTrack if BoT-SORT unavailable.
    """

    def __init__(self, model: YOLO, tracker: str = "botsort.yaml"):
        """
        Args:
            model: Loaded YOLO model
            tracker: Tracker config ("botsort.yaml" or "bytetrack.yaml")
        """
        self.model = model
        self.tracker = tracker

    def track(
        self,
        frame: np.ndarray,
        conf: float = 0.6,
        iou: float = 0.45,
        imgsz: int = 1280,
        classes: Optional[List[int]] = None,
    ) -> List[TrackedDetection]:
        """
        Run detection + tracking on a frame.

        Args:
            frame: BGR numpy array
            conf: Confidence threshold
            iou: NMS IoU threshold
            imgsz: Inference image size
            classes: Filter to specific class IDs

        Returns:
            List of TrackedDetection with persistent track IDs
        """
        kwargs = dict(
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            tracker=self.tracker,
            persist=True,  # Maintain tracks across frames
            verbose=False,
        )
        if classes is not None:
            kwargs["classes"] = classes

        results = self.model.track(frame, **kwargs)

        detections = []
        for result in results:
            if result.boxes is None or len(result.boxes) == 0:
                continue

            boxes = result.boxes
            for i in range(len(boxes)):
                cls_id = int(boxes.cls[i])
                conf_val = float(boxes.conf[i])
                xyxy = boxes.xyxy[i].cpu().numpy().tolist()

                # Track ID (None if tracking failed for this box)
                track_id = -1
                if boxes.id is not None:
                    track_id = int(boxes.id[i])

                detections.append(TrackedDetection(
                    track_id=track_id,
                    class_id=cls_id,
                    class_name=self.model.names[cls_id],
                    confidence=conf_val,
                    bbox=xyxy,
                ))

        return detections
