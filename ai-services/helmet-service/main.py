"""
Helmet Detection Service
FastAPI microservice using two-model fusion:
  1. COCO model → detect persons + motorcycles → find riders
  2. Trained helmet model → detect helmeted heads
  3. Spatial matching → riders without helmet head overlap = VIOLATION
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.contracts import (
    HelmetDetectionRequest,
    HelmetDetectionResponse,
    BoundingBox,
    HealthResponse
)
from common.utils import (
    decode_base64_image, encode_image_base64,
    compute_iou, get_head_region, box_overlap
)
from common.drawing import draw_box, draw_violation_overlay, COLORS
from common.config import (
    HELMET_CONFIDENCE_THRESHOLD,
    HELMET_HEAD_CONFIDENCE,
    YOLO_MODEL_PATH,
    COCO_CLASSES,
    HELMET_MODEL_PATH,
    NMS_IOU_THRESHOLD,
    FRAME_RESIZE_WIDTH,
    RIDER_MOTO_EXPAND_X,
    RIDER_MOTO_EXPAND_Y,
    RIDER_HEAD_RATIO,
    HELMET_HEAD_IOU_THRESHOLD,
)

import torch
import numpy as np

# Patch torch.load for PyTorch 2.6+ compatibility
_original_torch_load = torch.load
def _patched_torch_load(*args, **kwargs):
    kwargs.setdefault('weights_only', False)
    return _original_torch_load(*args, **kwargs)
torch.load = _patched_torch_load

from ultralytics import YOLO

app = FastAPI(
    title="Helmet Detection Service",
    description="Two-model fusion: COCO (riders) + trained helmet model (helmeted heads)",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Load Models ──
print(f"Loading COCO model from: {YOLO_MODEL_PATH}")
coco_model = YOLO(YOLO_MODEL_PATH)
print(f"COCO model loaded — {len(coco_model.names)} classes")

helmet_model = None
try:
    import pathlib
    if pathlib.Path(HELMET_MODEL_PATH).exists():
        print(f"Loading trained helmet model from: {HELMET_MODEL_PATH}")
        helmet_model = YOLO(HELMET_MODEL_PATH)
        print(f"Helmet model loaded — classes: {helmet_model.names}")
    else:
        print(f"WARNING: Helmet model not found at {HELMET_MODEL_PATH}")
        print("WARNING: Helmet violations CANNOT be detected without the trained model.")
except Exception as e:
    print(f"WARNING: Failed to load helmet model: {e}")


@app.get("/health", response_model=HealthResponse)
def health_check():
    return HealthResponse(
        status="healthy" if helmet_model else "degraded",
        service="helmet-detection",
        version="2.0.0"
    )


@app.post("/detect/helmet", response_model=HelmetDetectionResponse)
def detect_helmet(request: HelmetDetectionRequest):
    """
    Two-model fusion helmet detection:
    1. COCO model → persons + motorcycles → identify riders
    2. Helmet model → helmeted head detections on full image
    3. For each rider: check if a helmeted head overlaps their head region
    4. No overlap → NO HELMET → violation
    """
    try:
        image = decode_base64_image(request.image_base64)
        annotated = image.copy()
        boxes_output = []

        if helmet_model is None:
            return _detect_fallback_coco(image, annotated, boxes_output)

        # ── Step 1: COCO model — find persons and motorcycles ──
        coco_results = coco_model(
            image,
            conf=HELMET_CONFIDENCE_THRESHOLD,
            iou=NMS_IOU_THRESHOLD,
            imgsz=FRAME_RESIZE_WIDTH,
            classes=[COCO_CLASSES['person'], COCO_CLASSES['motorcycle']],
            verbose=False,
        )

        persons = []     # [(xyxy, conf)]
        motorcycles = []  # [(xyxy, conf)]

        for result in coco_results:
            for box in result.boxes:
                cls = int(box.cls[0])
                conf = float(box.conf[0])
                xyxy = box.xyxy[0].cpu().numpy().tolist()

                if cls == COCO_CLASSES['person']:
                    persons.append((xyxy, conf))
                elif cls == COCO_CLASSES['motorcycle']:
                    motorcycles.append((xyxy, conf))
                    draw_box(annotated, xyxy, f"Motorcycle {conf:.2f}", COLORS['motorcycle'])
                    boxes_output.append(BoundingBox(
                        x1=xyxy[0], y1=xyxy[1], x2=xyxy[2], y2=xyxy[3],
                        confidence=conf, class_name="motorcycle",
                    ))

        # ── Step 2: Find riders (persons near motorcycles) ──
        riders = []  # [(person_xyxy, person_conf, moto_xyxy)]
        used_persons = set()

        for moto_box, moto_conf in motorcycles:
            for i, (person_box, person_conf) in enumerate(persons):
                if i in used_persons:
                    continue
                if _person_on_motorcycle(person_box, moto_box):
                    riders.append((person_box, person_conf, moto_box))
                    used_persons.add(i)

        if not riders:
            # No riders found — no helmet violation possible
            return HelmetDetectionResponse(
                helmetViolation=False,
                confidence=0.0,
                riderCount=0,
                boxes=boxes_output,
                annotatedFrameBase64=encode_image_base64(annotated),
            )

        # ── Step 3: Helmet model — detect helmeted heads on full image ──
        helmet_results = helmet_model(
            image,
            conf=HELMET_HEAD_CONFIDENCE,
            iou=NMS_IOU_THRESHOLD,
            imgsz=FRAME_RESIZE_WIDTH,
            verbose=False,
        )

        helmet_heads = []  # [(xyxy, conf)]
        for result in helmet_results:
            for box in result.boxes:
                conf = float(box.conf[0])
                xyxy = box.xyxy[0].cpu().numpy().tolist()
                helmet_heads.append((xyxy, conf))
                draw_box(annotated, xyxy, f"Helmet {conf:.2f}", COLORS['helmet'])
                boxes_output.append(BoundingBox(
                    x1=xyxy[0], y1=xyxy[1], x2=xyxy[2], y2=xyxy[3],
                    confidence=conf, class_name="helmet_head",
                ))

        # ── Step 4: Match riders to helmet detections ──
        helmet_violation = False
        max_violation_conf = 0.0
        rider_count = len(riders)
        helmeted_count = 0
        unhelmeted_count = 0

        for person_box, person_conf, moto_box in riders:
            head_region = get_head_region(person_box, RIDER_HEAD_RATIO)

            # Check if any helmet head detection overlaps this rider's head
            has_helmet = False
            best_helmet_iou = 0.0

            for h_box, h_conf in helmet_heads:
                iou = compute_iou(head_region, h_box)
                # Also check simple overlap — helmet box inside head region or vice versa
                overlap = box_overlap(h_box, head_region, threshold=0.05)

                if iou >= HELMET_HEAD_IOU_THRESHOLD or overlap:
                    has_helmet = True
                    best_helmet_iou = max(best_helmet_iou, iou)
                    break

            if has_helmet:
                helmeted_count += 1
                draw_box(annotated, person_box, f"Rider (helmet) {person_conf:.2f}", COLORS['helmet'])
                boxes_output.append(BoundingBox(
                    x1=person_box[0], y1=person_box[1],
                    x2=person_box[2], y2=person_box[3],
                    confidence=person_conf, class_name="rider_with_helmet",
                ))
            else:
                unhelmeted_count += 1
                helmet_violation = True
                max_violation_conf = max(max_violation_conf, person_conf)
                draw_box(annotated, person_box, f"NO HELMET! {person_conf:.2f}", COLORS['no_helmet'], 3)
                # Also highlight the head region
                draw_box(annotated, head_region, "Head (no helmet)", COLORS['violation'], 2)
                boxes_output.append(BoundingBox(
                    x1=person_box[0], y1=person_box[1],
                    x2=person_box[2], y2=person_box[3],
                    confidence=person_conf, class_name="rider_no_helmet",
                ))

        if helmet_violation:
            annotated = draw_violation_overlay(
                annotated,
                f"HELMET ({unhelmeted_count} without helmet)",
                max_violation_conf,
            )

        return HelmetDetectionResponse(
            helmetViolation=helmet_violation,
            confidence=max_violation_conf,
            riderCount=rider_count,
            boxes=boxes_output,
            annotatedFrameBase64=encode_image_base64(annotated),
        )

    except Exception as e:
        print(f"Helmet detection error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


def _detect_fallback_coco(image, annotated, boxes_output):
    """Fallback when helmet model is unavailable — can only find riders, not helmets."""
    print("WARNING: Using COCO fallback — helmet violations CANNOT be detected")
    results = coco_model(
        image,
        conf=HELMET_CONFIDENCE_THRESHOLD,
        iou=NMS_IOU_THRESHOLD,
        imgsz=FRAME_RESIZE_WIDTH,
        classes=[COCO_CLASSES['person'], COCO_CLASSES['motorcycle']],
        verbose=False,
    )

    persons = []
    motorcycles = []

    for result in results:
        for box in result.boxes:
            cls = int(box.cls[0])
            conf = float(box.conf[0])
            xyxy = box.xyxy[0].cpu().numpy().tolist()

            class_name = coco_model.names[cls]
            boxes_output.append(BoundingBox(
                x1=xyxy[0], y1=xyxy[1], x2=xyxy[2], y2=xyxy[3],
                confidence=conf, class_name=class_name,
            ))

            if cls == COCO_CLASSES['person']:
                persons.append((xyxy, conf))
                draw_box(annotated, xyxy, f"Person {conf:.2f}", COLORS['person'])
            elif cls == COCO_CLASSES['motorcycle']:
                motorcycles.append((xyxy, conf))
                draw_box(annotated, xyxy, f"Motorcycle {conf:.2f}", COLORS['motorcycle'])

    rider_count = 0
    for person_box, _ in persons:
        for moto_box, _ in motorcycles:
            if _person_on_motorcycle(person_box, moto_box):
                rider_count += 1
                draw_box(annotated, person_box, "RIDER (helmet unknown)", COLORS['person'], 2)
                break

    return HelmetDetectionResponse(
        helmetViolation=False,
        confidence=0.0,
        riderCount=rider_count,
        boxes=boxes_output,
        annotatedFrameBase64=encode_image_base64(annotated),
    )


def _person_on_motorcycle(person_box, moto_box):
    """Check if person is riding a motorcycle using expanded spatial matching."""
    expanded_moto = [
        moto_box[0] - RIDER_MOTO_EXPAND_X,
        moto_box[1] - RIDER_MOTO_EXPAND_Y,  # Riders sit above motorcycle
        moto_box[2] + RIDER_MOTO_EXPAND_X,
        moto_box[3] + 20,
    ]

    # Person center must be within expanded motorcycle area
    px_center = (person_box[0] + person_box[2]) / 2
    py_center = (person_box[1] + person_box[3]) / 2

    in_area = (
        expanded_moto[0] <= px_center <= expanded_moto[2]
        and expanded_moto[1] <= py_center <= expanded_moto[3]
    )

    # Also accept if person box significantly overlaps motorcycle box
    has_overlap = box_overlap(person_box, moto_box, threshold=0.1)

    return in_area or has_overlap


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
