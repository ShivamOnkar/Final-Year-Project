"""
Triple Ride Detection Service
FastAPI microservice for detecting triple ride violations (3+ persons on one motorcycle).

Uses COCO-pretrained YOLO for person + motorcycle detection with improved
spatial reasoning for accurate rider-motorcycle assignment.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.contracts import (
    TripleRideDetectionRequest,
    TripleRideDetectionResponse,
    BoundingBox,
    HealthResponse
)
from common.utils import decode_base64_image, encode_image_base64, box_overlap, compute_iou
from common.drawing import draw_box, draw_violation_overlay, draw_rider_count, COLORS
from common.config import (
    TRIPLE_RIDE_CONFIDENCE_THRESHOLD,
    YOLO_MODEL_PATH,
    COCO_CLASSES,
    NMS_IOU_THRESHOLD,
    FRAME_RESIZE_WIDTH,
    RIDER_MOTO_EXPAND_X,
    RIDER_MOTO_EXPAND_Y,
)

import torch
import numpy as np

_original_torch_load = torch.load
def _patched_torch_load(*args, **kwargs):
    kwargs.setdefault('weights_only', False)
    return _original_torch_load(*args, **kwargs)
torch.load = _patched_torch_load

from ultralytics import YOLO

app = FastAPI(
    title="Triple Ride Detection Service",
    description="Accurate triple ride detection with greedy rider assignment",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

print(f"Loading YOLO model from: {YOLO_MODEL_PATH}")
model = YOLO(YOLO_MODEL_PATH)
print("Model loaded successfully")


@app.get("/health", response_model=HealthResponse)
def health_check():
    return HealthResponse(
        status="healthy",
        service="triple-ride-detection",
        version="2.0.0"
    )


@app.post("/detect/triple", response_model=TripleRideDetectionResponse)
def detect_triple_ride(request: TripleRideDetectionRequest):
    """
    Detect triple ride violations with improved spatial reasoning:
    1. Detect persons and motorcycles
    2. Score each person-motorcycle pair by spatial proximity
    3. Greedy assignment: each person goes to best motorcycle (no double-counting)
    4. Count riders per motorcycle — if >= 3, violation
    """
    try:
        image = decode_base64_image(request.image_base64)
        annotated = image.copy()

        results = model(
            image,
            conf=TRIPLE_RIDE_CONFIDENCE_THRESHOLD,
            iou=NMS_IOU_THRESHOLD,
            imgsz=FRAME_RESIZE_WIDTH,
            classes=[COCO_CLASSES['person'], COCO_CLASSES['motorcycle']],
            verbose=False,
        )

        persons = []      # [(xyxy, conf, idx)]
        motorcycles = []   # [(xyxy, conf, idx)]
        boxes_output = []
        idx = 0

        for result in results:
            for box in result.boxes:
                cls = int(box.cls[0])
                conf = float(box.conf[0])
                xyxy = box.xyxy[0].cpu().numpy().tolist()

                class_name = model.names[cls]
                boxes_output.append(BoundingBox(
                    x1=xyxy[0], y1=xyxy[1], x2=xyxy[2], y2=xyxy[3],
                    confidence=conf, class_name=class_name,
                ))

                if cls == COCO_CLASSES['person']:
                    persons.append((xyxy, conf, idx))
                elif cls == COCO_CLASSES['motorcycle']:
                    # Filter out tiny motorcycle detections (likely false positives)
                    moto_w = xyxy[2] - xyxy[0]
                    moto_h = xyxy[3] - xyxy[1]
                    if moto_w > 30 and moto_h > 20:
                        motorcycles.append((xyxy, conf, idx))
                idx += 1

        # ── Greedy rider assignment ──
        # Score every (person, motorcycle) pair, then greedily assign
        # each person to the best-scoring motorcycle
        assignments = _assign_riders_to_motorcycles(persons, motorcycles)

        # Count riders per motorcycle and determine violations
        triple_violation = False
        max_riders = 0
        max_conf = 0.0

        for moto_box, moto_conf, moto_idx in motorcycles:
            riders_on_this = assignments.get(moto_idx, [])
            rider_count = len(riders_on_this)

            draw_box(annotated, moto_box, f"Motorcycle {moto_conf:.2f}", COLORS['motorcycle'])

            for person_box, person_conf, person_idx in riders_on_this:
                color = COLORS['violation'] if rider_count >= 3 else COLORS['person']
                label = f"Rider {rider_count}" if rider_count >= 3 else f"Rider"
                draw_box(annotated, person_box, f"{label} {person_conf:.2f}", color)
                max_conf = max(max_conf, person_conf)

            if rider_count >= 3:
                triple_violation = True
                max_riders = max(max_riders, rider_count)
                draw_rider_count(annotated, rider_count, moto_box, is_violation=True)
            elif rider_count > 0:
                draw_rider_count(annotated, rider_count, moto_box, is_violation=False)

        if triple_violation:
            annotated = draw_violation_overlay(
                annotated,
                f"TRIPLE RIDE ({max_riders} riders)",
                max_conf,
            )

        return TripleRideDetectionResponse(
            tripleRideViolation=triple_violation,
            riderCount=max_riders,
            confidence=max_conf,
            boxes=boxes_output,
            annotatedFrameBase64=encode_image_base64(annotated),
        )

    except Exception as e:
        print(f"Triple ride detection error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


def _assign_riders_to_motorcycles(persons, motorcycles):
    """
    Greedy assignment of persons to motorcycles.
    Each person is assigned to at most one motorcycle.
    Returns: {moto_idx: [(person_box, person_conf, person_idx), ...]}
    """
    if not persons or not motorcycles:
        return {}

    # Score all pairs
    pairs = []  # [(score, person_tuple, moto_tuple)]
    for person_box, person_conf, person_idx in persons:
        for moto_box, moto_conf, moto_idx in motorcycles:
            score = _rider_score(person_box, moto_box)
            if score > 0:
                pairs.append((score, (person_box, person_conf, person_idx),
                              (moto_box, moto_conf, moto_idx)))

    # Sort by score descending — best matches first
    pairs.sort(key=lambda x: x[0], reverse=True)

    # Greedily assign each person to at most one motorcycle
    assigned_persons = set()
    assignments = {}  # moto_idx -> [person_tuples]

    for score, person_tuple, moto_tuple in pairs:
        person_idx = person_tuple[2]
        moto_idx = moto_tuple[2]

        if person_idx in assigned_persons:
            continue

        assigned_persons.add(person_idx)
        if moto_idx not in assignments:
            assignments[moto_idx] = []
        assignments[moto_idx].append(person_tuple)

    return assignments


def _rider_score(person_box, moto_box):
    """
    Score how likely a person is riding a motorcycle (0 = not riding, higher = more likely).

    Checks:
    1. Person center must be within expanded motorcycle area
    2. Person must be vertically positioned above/on motorcycle (not below)
    3. Horizontal alignment bonus
    """
    px1, py1, px2, py2 = person_box
    mx1, my1, mx2, my2 = moto_box

    px_center = (px1 + px2) / 2
    py_center = (py1 + py2) / 2
    py_bottom = py2

    # Expanded motorcycle area
    expanded = [
        mx1 - RIDER_MOTO_EXPAND_X,
        my1 - RIDER_MOTO_EXPAND_Y,
        mx2 + RIDER_MOTO_EXPAND_X,
        my2 + 30,
    ]

    # Person center must be in expanded area
    in_area = (
        expanded[0] <= px_center <= expanded[2]
        and expanded[1] <= py_center <= expanded[3]
    )

    if not in_area:
        # Also accept if boxes significantly overlap
        if not box_overlap(person_box, moto_box, threshold=0.15):
            return 0.0

    score = 1.0

    # Vertical position: rider's bottom should be near motorcycle's vertical midpoint
    moto_mid_y = (my1 + my2) / 2
    # Person bottom should be between motorcycle top and motorcycle bottom + some margin
    if py_bottom < my1 - RIDER_MOTO_EXPAND_Y:
        return 0.0  # Person is way above motorcycle — not riding
    if py1 > my2 + 30:
        return 0.0  # Person is below motorcycle — not riding

    # Bonus: person's bottom is near motorcycle's seat area (middle to bottom third)
    seat_y = my1 + (my2 - my1) * 0.6
    vert_dist = abs(py_bottom - seat_y)
    moto_height = max(1, my2 - my1)
    vert_score = max(0, 1.0 - (vert_dist / (moto_height * 2)))
    score += vert_score * 0.5

    # Bonus: horizontal center alignment
    mx_center = (mx1 + mx2) / 2
    moto_width = max(1, mx2 - mx1)
    horiz_dist = abs(px_center - mx_center)
    horiz_score = max(0, 1.0 - (horiz_dist / (moto_width * 1.5)))
    score += horiz_score * 0.3

    # Bonus: IoU overlap
    iou = compute_iou(person_box, moto_box)
    score += iou * 0.5

    return score


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
