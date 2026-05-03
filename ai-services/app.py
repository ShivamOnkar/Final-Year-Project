"""
Unified AI Services — Single FastAPI app with trained models.
Accurate detection with annotated evidence frames.

Run:
    cd ai-services
    KMP_DUPLICATE_LIB_OK=TRUE python3 -m uvicorn app:app --host 0.0.0.0 --port 8010
"""

import os
import sys
import pathlib
import traceback
import uuid
import time
import re
from typing import Optional, Dict, List, Tuple
from datetime import datetime

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import torch
_orig_load = torch.load
def _patched_load(*a, **kw):
    kw.setdefault("weights_only", False)
    return _orig_load(*a, **kw)
torch.load = _patched_load

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import numpy as np
import cv2
import httpx

from common.config import (
    YOLO_MODEL_PATH, HELMET_MODEL_PATH, PLATE_MODEL_PATH,
    HELMET_CONFIDENCE_THRESHOLD, HELMET_HEAD_CONFIDENCE,
    TRIPLE_RIDE_CONFIDENCE_THRESHOLD, PLATE_CONFIDENCE_THRESHOLD,
    NMS_IOU_THRESHOLD, FRAME_RESIZE_WIDTH, FRAME_SAMPLE_FPS,
    COCO_CLASSES, BACKEND_URL, AI_API_KEY,
    RIDER_MOTO_EXPAND_X, RIDER_MOTO_EXPAND_Y,
    RIDER_HEAD_RATIO, HELMET_HEAD_IOU_THRESHOLD,
    OCR_CONFIDENCE_THRESHOLD,
)
from common.utils import (
    encode_image_base64, decode_base64_image, resize_frame,
    compute_iou, get_head_region, box_overlap,
)

from ultralytics import YOLO

# Real-ESRGAN for plate super-resolution
_esrgan_upsampler = None
def get_esrgan():
    global _esrgan_upsampler
    if _esrgan_upsampler is None:
        try:
            from realesrgan import RealESRGANer
            from basicsr.archs.rrdbnet_arch import RRDBNet

            model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
            _esrgan_upsampler = RealESRGANer(
                scale=4, model_path=None, model=model,
                tile=0, tile_pad=10, pre_pad=0, half=False,
                device=torch.device("mps" if torch.backends.mps.is_available() else "cpu"),
            )
            # Download pretrained weights (auto-downloads on first enhance call)
            print("[ESRGAN] RealESRGANer initialized")
        except Exception as e:
            print(f"[ESRGAN] Init failed: {e} — using OpenCV fallback")
    return _esrgan_upsampler

# ═══════════════════════════════════════════════
# FastAPI App
# ═══════════════════════════════════════════════

app = FastAPI(title="Hybrid Traffic AI Services", version="3.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

# ═══════════════════════════════════════════════
# Load Models
# ═══════════════════════════════════════════════

print("=" * 60)
print("LOADING AI MODELS")
print("=" * 60)

coco_model = YOLO(YOLO_MODEL_PATH)
print(f"[1/3] COCO model: {len(coco_model.names)} classes")

helmet_model = None
if pathlib.Path(HELMET_MODEL_PATH).exists():
    helmet_model = YOLO(HELMET_MODEL_PATH)
    print(f"[2/3] Helmet model: classes={helmet_model.names}")
else:
    print(f"[2/3] Helmet model: NOT FOUND")

plate_model = None
if pathlib.Path(PLATE_MODEL_PATH).exists():
    plate_model = YOLO(PLATE_MODEL_PATH)
    print(f"[3/3] Plate model: classes={plate_model.names}")
else:
    print(f"[3/3] Plate model: NOT FOUND")

ocr_reader = None
def get_ocr():
    global ocr_reader
    if ocr_reader is None:
        import easyocr
        ocr_reader = easyocr.Reader(["en"], gpu=False)
        print("[OCR] EasyOCR loaded")
    return ocr_reader

print("=" * 60)
print("AI SERVICE READY")
print("=" * 60)

# ═══════════════════════════════════════════════
# Drawing / Annotation
# ═══════════════════════════════════════════════

COLORS = {
    "helmet": (0, 200, 0),
    "no_helmet": (0, 0, 255),
    "motorcycle": (255, 165, 0),
    "person": (255, 255, 0),
    "rider": (0, 200, 255),
    "plate": (0, 255, 255),
    "violation": (0, 0, 255),
    "head": (180, 0, 255),
}


def draw_box(img, xyxy, label, color, thickness=2):
    x1, y1, x2, y2 = [int(c) for c in xyxy]
    cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
    cv2.rectangle(img, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1)
    cv2.putText(img, label, (x1 + 2, y1 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)


def draw_violation_banner(img, text, conf):
    h, w = img.shape[:2]
    overlay = img.copy()
    cv2.rectangle(overlay, (0, 0), (w, 55), (0, 0, 200), -1)
    cv2.addWeighted(overlay, 0.7, img, 0.3, 0, img)
    label = f"VIOLATION: {text} ({conf:.0%})"
    cv2.putText(img, label, (10, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    return img


def draw_plate_label(img, xyxy, plate_text, conf):
    x1, y1, x2, y2 = [int(c) for c in xyxy]
    draw_box(img, xyxy, f"PLATE", COLORS["plate"], 2)
    label = f"{plate_text} ({conf:.0%})"
    cv2.putText(img, label, (x1, y2 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLORS["plate"], 2)


# ═══════════════════════════════════════════════
# Core Detection — returns annotated image + results
# ═══════════════════════════════════════════════

def _enhance_frame(image: np.ndarray) -> np.ndarray:
    """
    Global frame enhancement — applied BEFORE any detection.
    Improves clarity for helmet visibility, rider counting, and plate reading.
    Pipeline: denoise → sharpen → contrast boost
    """
    # Step 1: Bilateral filter — edge-preserving denoise (removes compression artifacts)
    denoised = cv2.bilateralFilter(image, d=7, sigmaColor=50, sigmaSpace=50)

    # Step 2: Unsharp mask — sharpens edges (makes helmets, plates, people crisper)
    gaussian = cv2.GaussianBlur(denoised, (0, 0), 2.0)
    sharpened = cv2.addWeighted(denoised, 1.4, gaussian, -0.4, 0)

    # Step 3: Contrast boost via CLAHE on LAB color space (preserves color, boosts detail)
    lab = cv2.cvtColor(sharpened, cv2.COLOR_BGR2LAB)
    l_channel, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_channel)
    enhanced_lab = cv2.merge([l_enhanced, a, b])
    enhanced = cv2.cvtColor(enhanced_lab, cv2.COLOR_LAB2BGR)

    return enhanced


def _is_auto_rickshaw(moto_box: list) -> bool:
    """
    Filter out auto-rickshaws misdetected as motorcycles.
    Auto-rickshaws are significantly wider and taller than two-wheelers.
    """
    x1, y1, x2, y2 = moto_box
    w = x2 - x1
    h = y2 - y1
    aspect_ratio = w / h if h > 0 else 0
    area = w * h

    # Auto-rickshaws are wider than motorcycles (aspect ratio > 1.0)
    # and have a large bounding box area.
    # Two-wheelers: typically tall and narrow (aspect ratio 0.3-1.0)
    # Auto-rickshaws: wide and tall (aspect ratio 0.8-2.0, large area)
    if aspect_ratio > 1.15 and area > 15000:
        return True
    # Very large box — almost certainly an auto or car, not a bike
    if area > 40000:
        return True
    # Very wide relative to height — auto/car shape
    if w > 200 and aspect_ratio > 0.95:
        return True
    return False


def _find_plate_for_motorcycle(image, moto_box, annotated) -> dict:
    """
    Find and read the license plate specifically associated with a motorcycle.
    Looks for plates spatially near/below the motorcycle bounding box.
    """
    if plate_model is None:
        return {"detected": False, "text": None, "confidence": 0.0, "cropBase64": None}

    results = plate_model(
        image, conf=0.25, iou=NMS_IOU_THRESHOLD,
        imgsz=FRAME_RESIZE_WIDTH, verbose=False,
    )

    mx1, my1, mx2, my2 = moto_box
    moto_cx = (mx1 + mx2) / 2
    moto_cy = (my1 + my2) / 2
    moto_w = mx2 - mx1
    moto_h = my2 - my1

    best_plate = None
    best_dist = float("inf")

    for r in results:
        for box in r.boxes:
            conf = float(box.conf[0])
            xyxy = box.xyxy[0].cpu().numpy().tolist()
            px1, py1, px2, py2 = xyxy
            plate_cx = (px1 + px2) / 2
            plate_cy = (py1 + py2) / 2

            # Plate must be horizontally near the motorcycle (within 1.5x moto width)
            horiz_dist = abs(plate_cx - moto_cx)
            if horiz_dist > moto_w * 1.5:
                continue

            # Plate should be near the bottom of motorcycle or below it
            # (plates are at the back/bottom of the bike)
            if plate_cy < my1 - moto_h * 0.3:
                continue  # Plate is way above the motorcycle — wrong vehicle

            dist = ((plate_cx - moto_cx) ** 2 + (plate_cy - moto_cy) ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best_plate = (xyxy, conf)

    if best_plate is None:
        return {"detected": False, "text": None, "confidence": 0.0, "cropBase64": None}

    xyxy, det_conf = best_plate
    x1, y1, x2, y2 = [int(v) for v in xyxy]
    h, w = image.shape[:2]
    pad_x = max(10, int((x2 - x1) * 0.15))
    pad_y = max(8, int((y2 - y1) * 0.20))
    cx1, cy1 = max(0, x1 - pad_x), max(0, y1 - pad_y)
    cx2, cy2 = min(w, x2 + pad_x), min(h, y2 + pad_y)
    crop = image[cy1:cy2, cx1:cx2]

    if crop.size == 0 or crop.shape[0] < 5 or crop.shape[1] < 10:
        return {"detected": True, "text": "UNKNOWN", "confidence": det_conf, "cropBase64": None}

    enhanced = _enhance_plate_image(crop)
    text, ocr_conf = _multi_pass_ocr(enhanced)

    # Draw on annotated image
    draw_plate_label(annotated, xyxy, text, ocr_conf)

    return {
        "detected": True,
        "text": text,
        "confidence": ocr_conf,
        "cropBase64": encode_image_base64(crop),
    }


def detect_all_in_frame(image: np.ndarray) -> dict:
    """
    Run all detections on a single frame.
    1. Enhance frame globally
    2. Detect persons + motorcycles (filter out auto-rickshaws)
    3. Match riders to motorcycles
    4. Check helmets (annotate HELMET / NO HELMET clearly)
    5. Check triple ride
    6. For each violating motorcycle, find ITS plate (not random nearby plates)
    """
    image = _enhance_frame(image)
    annotated = image.copy()
    violations = []

    # ── Step 1: COCO — persons + motorcycles ──
    coco_results = coco_model(
        image, conf=0.4, iou=NMS_IOU_THRESHOLD,
        imgsz=FRAME_RESIZE_WIDTH, verbose=False,
        classes=[COCO_CLASSES["person"], COCO_CLASSES["motorcycle"]],
    )

    persons = []
    motorcycles = []
    for r in coco_results:
        for box in r.boxes:
            cls = int(box.cls[0])
            conf = float(box.conf[0])
            xyxy = box.xyxy[0].cpu().numpy().tolist()
            if cls == COCO_CLASSES["person"]:
                persons.append((xyxy, conf))
            elif cls == COCO_CLASSES["motorcycle"]:
                motorcycles.append((xyxy, conf))
                draw_box(annotated, xyxy, f"Motorcycle {conf:.0%}", COLORS["motorcycle"])

    # ── Step 2: Find riders (match persons to motorcycles) ──
    riders = []
    used_persons = set()
    moto_rider_count = {}  # moto_idx -> count
    moto_riders_list = {}  # moto_idx -> [(person_box, conf, has_helmet)]

    for mi, (moto_box, moto_conf) in enumerate(motorcycles):
        moto_rider_count[mi] = 0
        moto_riders_list[mi] = []
        for pi, (person_box, person_conf) in enumerate(persons):
            if pi in used_persons:
                continue
            if _person_on_motorcycle(person_box, moto_box):
                riders.append((person_box, person_conf, moto_box, mi))
                used_persons.add(pi)
                moto_rider_count[mi] += 1

    # ── Step 3: Helmet detection (two-model fusion) ──
    helmet_heads = []
    if helmet_model is not None and riders:
        h_results = helmet_model(
            image, conf=0.3, iou=NMS_IOU_THRESHOLD,
            imgsz=FRAME_RESIZE_WIDTH, verbose=False,
        )
        for r in h_results:
            for box in r.boxes:
                xyxy = box.xyxy[0].cpu().numpy().tolist()
                conf = float(box.conf[0])
                helmet_heads.append((xyxy, conf))

    # ── Step 4: Check each rider for helmet — clear annotations ──
    moto_has_violation = {}  # moto_idx -> bool (any rider without helmet)
    riders_without_helmet_total = 0

    for person_box, person_conf, moto_box, mi in riders:
        head_region = get_head_region(person_box, RIDER_HEAD_RATIO)
        has_helmet = False

        for hb, hc in helmet_heads:
            iou = compute_iou(head_region, hb)
            overlap = box_overlap(hb, head_region, threshold=0.05)
            if iou >= HELMET_HEAD_IOU_THRESHOLD or overlap:
                has_helmet = True
                break

        if has_helmet:
            # Clear GREEN annotation: HELMET
            draw_box(annotated, person_box, "HELMET", COLORS["helmet"], 2)
            # Small green checkmark area on head
            hx1, hy1 = int(head_region[0]), int(head_region[1])
            cv2.putText(annotated, "OK", (hx1 + 2, hy1 + 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, COLORS["helmet"], 1)
        else:
            # Clear RED annotation: NO HELMET
            draw_box(annotated, person_box, "NO HELMET", COLORS["no_helmet"], 3)
            draw_box(annotated, head_region, "EXPOSED", COLORS["head"], 2)
            riders_without_helmet_total += 1
            moto_has_violation[mi] = True

        moto_riders_list[mi].append((person_box, person_conf, has_helmet))

    # ── Step 5: Build violation records per motorcycle ──
    violating_motos = set()  # indices of motorcycles with violations

    # Helmet violations — group by motorcycle
    for mi in moto_has_violation:
        if not moto_has_violation.get(mi):
            continue
        moto_box = motorcycles[mi][0]
        unhelmeted = sum(1 for _, _, h in moto_riders_list[mi] if not h)
        total = len(moto_riders_list[mi])
        max_conf = max((c for _, c, _ in moto_riders_list[mi]), default=0.5)
        violations.append({
            "type": "HELMET",
            "confidence": max_conf,
            "moto_idx": mi,
            "meta": {
                "riderCount": total,
                "ridersWithoutHelmet": unhelmeted,
            },
        })
        violating_motos.add(mi)

    # Triple ride violations
    for mi, count in moto_rider_count.items():
        if count >= 3:
            moto_box = motorcycles[mi][0]
            max_conf = max(
                (pc for pb, pc, mb, m in riders if m == mi), default=0.5
            )
            draw_box(annotated, moto_box, f"TRIPLE RIDE ({count} riders)", COLORS["violation"], 3)
            violations.append({
                "type": "TRIPLE_RIDE",
                "confidence": max_conf,
                "moto_idx": mi,
                "meta": {"riderCount": count},
            })
            violating_motos.add(mi)

    # ── Step 6: For each violating motorcycle, find ITS plate ──
    plate_info = {"detected": False, "text": None, "confidence": 0.0, "cropBase64": None}
    if violating_motos:
        best_plate_text = None
        best_plate_conf = 0.0
        best_plate_crop = None

        for mi in violating_motos:
            moto_box = motorcycles[mi][0]
            plate_result = _find_plate_for_motorcycle(image, moto_box, annotated)

            if plate_result["detected"] and plate_result.get("text") and plate_result["text"] != "UNKNOWN":
                if plate_result["confidence"] > best_plate_conf:
                    best_plate_text = plate_result["text"]
                    best_plate_conf = plate_result["confidence"]
                    best_plate_crop = plate_result.get("cropBase64")
                    plate_info = plate_result

            # Attach plate to violations from this motorcycle
            for v in violations:
                if v.get("moto_idx") == mi and plate_result["detected"]:
                    v["plateText"] = plate_result.get("text")

        # If no plate found for violating motos, try general plate detection
        if not best_plate_text:
            plate_info = _detect_and_read_plate(image, annotated)

    # Draw violation banner
    if violations:
        violation_types = list(set(v["type"] for v in violations))
        max_conf = max(v["confidence"] for v in violations)
        banner_text = " + ".join(violation_types)
        if riders_without_helmet_total > 0:
            banner_text += f" ({riders_without_helmet_total} without helmet)"
        annotated = draw_violation_banner(annotated, banner_text, max_conf)

    # Clean up internal fields from violations before returning
    for v in violations:
        v.pop("moto_idx", None)

    return {
        "violations": violations,
        "annotated": annotated,
        "plate": plate_info,
        "riderCount": len(riders),
        "motorcycleCount": len(motorcycles),
        "personCount": len(persons),
    }


def _person_on_motorcycle(person_box, moto_box):
    """
    Determine if a person is RIDING a motorcycle (not just standing near it).

    A real rider:
      - Their lower body (waist-down) overlaps the motorcycle horizontally
      - Their center-x is within the motorcycle's horizontal span
      - They sit ABOVE the motorcycle (person top is above moto top)
      - There is actual bounding box overlap (not just proximity)

    A pedestrian nearby:
      - Stands beside the motorcycle with little/no horizontal overlap
      - Their center may be near but their body doesn't overlap the bike
    """
    px1, py1, px2, py2 = person_box
    mx1, my1, mx2, my2 = moto_box

    person_w = px2 - px1
    person_h = py2 - py1
    moto_w = mx2 - mx1
    moto_h = my2 - my1

    # Person center
    px_center = (px1 + px2) / 2
    py_center = (py1 + py2) / 2
    # Person lower body (bottom 50%)
    person_lower_y = py1 + person_h * 0.5

    # ── Check 1: Horizontal alignment ──
    # Person's center-x must be within motorcycle's horizontal span (small tolerance)
    horiz_tolerance = moto_w * 0.3
    if px_center < mx1 - horiz_tolerance or px_center > mx2 + horiz_tolerance:
        return False

    # ── Check 2: Vertical position ──
    # Rider sits above/on motorcycle: person's bottom should be near motorcycle area
    # Person bottom (py2) should be within motorcycle's vertical range
    if py2 < my1 - moto_h * 0.3:
        return False  # Person is way above motorcycle
    if py1 > my2 + moto_h * 0.2:
        return False  # Person is below motorcycle

    # ── Check 3: Actual overlap ──
    # Compute how much the person's lower body overlaps the motorcycle horizontally
    overlap_x1 = max(px1, mx1)
    overlap_x2 = min(px2, mx2)
    horiz_overlap = max(0, overlap_x2 - overlap_x1)

    # At least 30% of the person's width must overlap the motorcycle horizontally
    if person_w > 0 and horiz_overlap / person_w < 0.25:
        return False

    # ── Check 4: IoU-based confirmation ──
    iou = compute_iou(person_box, moto_box)
    if iou >= 0.05:
        return True  # Clear overlap — definitely a rider

    # ── Check 5: Person's lower body overlaps motorcycle's upper half ──
    # This catches riders sitting on the motorcycle seat
    moto_upper_half = [mx1, my1, mx2, my1 + moto_h * 0.6]
    person_lower_half = [px1, person_lower_y, px2, py2]
    lower_iou = compute_iou(person_lower_half, moto_upper_half)
    if lower_iou >= 0.03:
        return True

    return False


def _detect_and_read_plate(image, annotated) -> dict:
    """Detect plate, enhance image, run OCR, draw on annotated image."""
    if plate_model is None:
        return {"detected": False, "text": None, "confidence": 0.0, "cropBase64": None}

    results = plate_model(
        image, conf=0.25, iou=NMS_IOU_THRESHOLD,
        imgsz=FRAME_RESIZE_WIDTH, verbose=False,
    )

    # Collect ALL plate detections (not just best — read them all)
    plate_detections = []
    for r in results:
        for box in r.boxes:
            conf = float(box.conf[0])
            xyxy = box.xyxy[0].cpu().numpy().tolist()
            plate_detections.append((xyxy, conf))

    plate_detections.sort(key=lambda x: x[1], reverse=True)

    if not plate_detections:
        return {"detected": False, "text": None, "confidence": 0.0, "cropBase64": None}

    # Try reading each plate detection, pick the one with best OCR result
    best_text = "UNKNOWN"
    best_conf = 0.0
    best_crop = None
    best_box = None

    for xyxy, det_conf in plate_detections[:3]:  # Top 3 plate candidates
        x1, y1, x2, y2 = [int(v) for v in xyxy]
        h, w = image.shape[:2]
        # Generous padding
        pad_x = max(10, int((x2 - x1) * 0.15))
        pad_y = max(8, int((y2 - y1) * 0.20))
        cx1, cy1 = max(0, x1 - pad_x), max(0, y1 - pad_y)
        cx2, cy2 = min(w, x2 + pad_x), min(h, y2 + pad_y)
        crop = image[cy1:cy2, cx1:cx2]

        if crop.size == 0 or crop.shape[0] < 5 or crop.shape[1] < 10:
            continue

        # ENHANCE the crop before OCR
        enhanced = _enhance_plate_image(crop)

        # Multi-pass OCR on enhanced image
        text, conf = _multi_pass_ocr(enhanced)

        if conf > best_conf and text != "UNKNOWN":
            best_text = text
            best_conf = conf
            best_crop = crop
            best_box = xyxy
        elif best_crop is None:
            best_crop = crop
            best_box = xyxy

    # Draw on annotated image
    if best_box is not None:
        draw_plate_label(annotated, best_box, best_text, best_conf)

    return {
        "detected": True,
        "text": best_text,
        "confidence": best_conf,
        "cropBase64": encode_image_base64(best_crop) if best_crop is not None else None,
    }


def _enhance_plate_image(crop: np.ndarray) -> np.ndarray:
    """
    Enhance a plate crop for maximum OCR accuracy.
    Uses Real-ESRGAN neural super-resolution if available, else OpenCV pipeline.
    """
    h, w = crop.shape[:2]

    # Step 1: Neural super-resolution (Real-ESRGAN 4x)
    esrgan = get_esrgan()
    if esrgan is not None:
        try:
            sr_output, _ = esrgan.enhance(crop, outscale=4)
            upscaled = sr_output
            print(f"[ESRGAN] Plate enhanced: {w}x{h} → {upscaled.shape[1]}x{upscaled.shape[0]}")
        except Exception as e:
            print(f"[ESRGAN] Enhance failed ({e}), using OpenCV fallback")
            scale = max(4, 300 / w)
            upscaled = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_LANCZOS4)
    else:
        # OpenCV fallback: Lanczos upscale
        scale = max(4, 300 / w)
        upscaled = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_LANCZOS4)

    # Step 2: Bilateral filter — removes noise but KEEPS edges
    denoised = cv2.bilateralFilter(upscaled, d=9, sigmaColor=75, sigmaSpace=75)

    # Step 3: Unsharp mask sharpening — makes character edges crisp
    gaussian = cv2.GaussianBlur(denoised, (0, 0), 3)
    sharpened = cv2.addWeighted(denoised, 1.5, gaussian, -0.5, 0)

    # Step 4: Convert to grayscale
    gray = cv2.cvtColor(sharpened, cv2.COLOR_BGR2GRAY)

    # Step 5: CLAHE — adaptive contrast enhancement
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    # Step 6: Deskew — correct tilt angle
    enhanced = _deskew_plate(enhanced)

    return enhanced


def _deskew_plate(gray: np.ndarray) -> np.ndarray:
    """Correct plate tilt using Hough line angle detection."""
    try:
        edges = cv2.Canny(gray, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=30,
                                minLineLength=gray.shape[1] // 4, maxLineGap=10)
        if lines is None or len(lines) == 0:
            return gray

        angles = []
        for line in lines:
            x1, y1, x2, y2 = line[0]
            angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
            if abs(angle) < 30:  # Only consider near-horizontal lines
                angles.append(angle)

        if not angles:
            return gray

        median_angle = np.median(angles)
        if abs(median_angle) < 0.5:  # Already straight enough
            return gray

        h, w = gray.shape
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
        rotated = cv2.warpAffine(gray, M, (w, h),
                                  flags=cv2.INTER_CUBIC,
                                  borderMode=cv2.BORDER_REPLICATE)
        return rotated
    except Exception:
        return gray


def _multi_pass_ocr(enhanced_gray: np.ndarray) -> Tuple[str, float]:
    """
    Run OCR with multiple thresholding strategies on an already-enhanced image.
    Pick the result with the best Indian plate format match.
    """
    reader = get_ocr()

    # Generate multiple binary variants from the enhanced grayscale
    variants = []

    # 1. OTSU threshold
    blur = cv2.GaussianBlur(enhanced_gray, (3, 3), 0)
    _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants.append(("otsu", otsu))

    # 2. Adaptive threshold (handles uneven lighting)
    adaptive = cv2.adaptiveThreshold(
        enhanced_gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 15, 4
    )
    variants.append(("adaptive", adaptive))

    # 3. Adaptive with smaller block (catches smaller characters)
    adaptive2 = cv2.adaptiveThreshold(
        enhanced_gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY, 9, 5
    )
    variants.append(("adaptive_small", adaptive2))

    # 4. Morphological close then OTSU (fills gaps in characters)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
    morph = cv2.morphologyEx(enhanced_gray, cv2.MORPH_CLOSE, kernel)
    _, morph_thresh = cv2.threshold(morph, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants.append(("morph", morph_thresh))

    # 5. Inverted OTSU (dark text on light background vs light on dark)
    variants.append(("inverted", cv2.bitwise_not(otsu)))

    # 6. Raw enhanced grayscale (EasyOCR sometimes works better on raw)
    variants.append(("raw", enhanced_gray))

    # 7. High-contrast stretched
    p2, p98 = np.percentile(enhanced_gray, (2, 98))
    if p98 > p2:
        stretched = np.clip((enhanced_gray.astype(float) - p2) / (p98 - p2) * 255, 0, 255).astype(np.uint8)
        variants.append(("stretched", stretched))

    # 8. Denoised then threshold
    denoised = cv2.fastNlMeansDenoising(enhanced_gray, h=15)
    _, dn_thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants.append(("denoised", dn_thresh))

    all_readings = []  # [(text, confidence, variant_name)]

    for name, variant in variants:
        try:
            results = reader.readtext(variant, paragraph=False, detail=1)
        except Exception:
            continue

        fragments = []
        total_conf = 0.0
        count = 0
        for bbox, text, conf in results:
            if conf > 0.05 and len(text.strip()) > 0:
                fragments.append(text.strip())
                total_conf += conf
                count += 1

        if not fragments:
            continue

        combined = "".join(fragments)
        cleaned = _clean_plate(combined)
        avg_conf = total_conf / count if count > 0 else 0

        if len(cleaned) >= 3 and cleaned != "UNKNOWN":
            format_score = _plate_format_score(cleaned)
            final_score = avg_conf * (1.0 + format_score)
            all_readings.append((cleaned, final_score, name))

    if not all_readings:
        return "UNKNOWN", 0.0

    # Sort by score
    all_readings.sort(key=lambda x: x[1], reverse=True)

    # If we have multiple readings, use consensus voting
    if len(all_readings) >= 3:
        consensus = _plate_consensus(all_readings)
        if consensus:
            return consensus

    best = all_readings[0]
    final_conf = min(1.0, best[1] / 2.0)
    return best[0], final_conf


def _plate_consensus(readings: List[Tuple[str, float, str]]) -> Optional[Tuple[str, float]]:
    """
    Multi-reading consensus — if multiple OCR variants agree on the same text,
    that reading is almost certainly correct.
    """
    from collections import Counter

    # Count how many variants produced the same reading
    text_counts = Counter(r[0] for r in readings)
    most_common = text_counts.most_common(1)[0]
    text, count = most_common

    if count >= 2:
        # Multiple variants agree — high confidence
        avg_score = sum(r[1] for r in readings if r[0] == text) / count
        conf = min(1.0, avg_score / 1.5)
        return text, max(conf, 0.6)  # At least 60% if multiple variants agree

    # Check if readings are similar (differ by 1-2 characters — likely same plate)
    texts = [r[0] for r in readings[:5]]
    for i in range(len(texts)):
        similar_count = 0
        for j in range(len(texts)):
            if i == j:
                continue
            if _levenshtein_distance(texts[i], texts[j]) <= 2:
                similar_count += 1
        if similar_count >= 2:
            return texts[i], min(1.0, readings[i][1] / 1.5)

    return None


def _levenshtein_distance(s1: str, s2: str) -> int:
    """Compute edit distance between two strings."""
    if len(s1) < len(s2):
        return _levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    prev = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        curr = [i + 1]
        for j, c2 in enumerate(s2):
            curr.append(min(curr[j] + 1, prev[j + 1] + 1, prev[j] + (c1 != c2)))
        prev = curr
    return prev[-1]


def _clean_plate(text):
    cleaned = re.sub(r"[^A-Za-z0-9]", "", text).upper()
    if not cleaned or len(cleaned) < 3:
        return "UNKNOWN"

    if len(cleaned) >= 9:
        chars = list(cleaned)
        l2d = {"O": "0", "I": "1", "S": "5", "B": "8", "G": "6", "Z": "2", "D": "0"}
        d2l = {"0": "O", "1": "I", "5": "S", "8": "B"}

        for i in range(min(2, len(chars))):
            if chars[i] in d2l:
                chars[i] = d2l[chars[i]]
        for i in range(2, min(4, len(chars))):
            if chars[i] in l2d:
                chars[i] = l2d[chars[i]]
        suffix_start = len(chars) - 4
        for i in range(max(suffix_start, 4), len(chars)):
            if chars[i] in l2d:
                chars[i] = l2d[chars[i]]
        cleaned = "".join(chars)

    return cleaned


def _plate_format_score(text):
    if not text or len(text) < 6:
        return 0.0
    score = 0.0
    if 9 <= len(text) <= 11:
        score += 0.3
    if len(text) >= 2 and text[0].isalpha() and text[1].isalpha():
        score += 0.2
        states = {"MH","DL","KA","TN","AP","TS","UP","RJ","GJ","MP","WB","KL","PB","HR","BR","OR","JH","CG","UK","HP","JK","GA","AS","CH","PY"}
        if text[:2] in states:
            score += 0.2
    if len(text) >= 4 and text[2].isdigit() and text[3].isdigit():
        score += 0.15
    if len(text) >= 8 and text[-4:].isdigit():
        score += 0.15
    return score


# ═══════════════════════════════════════════════
# Job Tracking
# ═══════════════════════════════════════════════

jobs: Dict[str, dict] = {}


class ProcessVideoRequest(BaseModel):
    source: str
    cameraId: str = "CAM01"
    noLoop: bool = True


class JobStatus(BaseModel):
    jobId: str
    status: str
    framesProcessed: int = 0
    violationsFound: int = 0
    error: Optional[str] = None


# ═══════════════════════════════════════════════
# Endpoints
# ═══════════════════════════════════════════════

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "models": {"coco": True, "helmet": helmet_model is not None, "plate": plate_model is not None},
    }


@app.post("/api/process-video", response_model=JobStatus)
def process_video(req: ProcessVideoRequest, bg: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "jobId": job_id, "status": "processing",
        "framesProcessed": 0, "violationsFound": 0, "error": None,
        "startTime": time.time(),
    }
    bg.add_task(_process_video_task, job_id, req.source, req.cameraId, req.noLoop)
    return JobStatus(jobId=job_id, status="processing")


@app.get("/api/job/{job_id}", response_model=JobStatus)
def get_job(job_id: str):
    j = jobs.get(job_id)
    if not j:
        raise HTTPException(404, "Job not found")
    return JobStatus(**{k: j[k] for k in ["jobId", "status", "framesProcessed", "violationsFound", "error"]})


@app.get("/api/jobs")
def list_jobs():
    return [{k: j[k] for k in ["jobId", "status", "framesProcessed", "violationsFound", "error"]} for j in jobs.values()]


# ═══════════════════════════════════════════════
# Video Processing Task
# ═══════════════════════════════════════════════

def _process_video_task(job_id: str, source: str, camera_id: str, no_loop: bool):
    job = jobs[job_id]
    client = httpx.Client(timeout=30.0)
    callback_url = f"{BACKEND_URL}/api/ai/violations"

    # Cooldown per violation type — avoids flooding backend with the same violation
    last_sent: Dict[str, float] = {}
    COOLDOWN = 5.0  # seconds between sending same violation type

    # Multi-frame plate consensus — collect all plate readings across frames,
    # then update violations with the most confident reading
    from collections import Counter
    all_plate_readings: List[Tuple[str, float]] = []  # (text, confidence)

    try:
        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            job["status"] = "failed"
            job["error"] = f"Cannot open: {source}"
            return

        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        # Process more frames — every 5th frame instead of fps-based skip
        frame_skip = max(1, int(fps / 5))
        print(f"[Job {job_id[:8]}] {source} — {total} frames, fps={fps:.0f}, skip={frame_skip}")

        frame_num = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_num += 1
            if frame_num % frame_skip != 0:
                continue

            job["framesProcessed"] += 1
            resized = resize_frame(frame, FRAME_RESIZE_WIDTH)

            try:
                result = detect_all_in_frame(resized)

                if not result["violations"]:
                    continue

                now = time.time()

                for v in result["violations"]:
                    vtype = v["type"]
                    # Cooldown check — send at most 1 per type per COOLDOWN seconds
                    if vtype in last_sent and (now - last_sent[vtype]) < COOLDOWN:
                        continue

                    last_sent[vtype] = now

                    # Build annotated proof image
                    proof_b64 = encode_image_base64(result["annotated"])

                    plate = result["plate"]
                    plate_text = plate.get("text") if plate.get("detected") else None
                    plate_crop = plate.get("cropBase64")

                    # Collect reading for multi-frame consensus
                    if plate_text and plate_text != "UNKNOWN":
                        all_plate_readings.append((plate_text, plate.get("confidence", 0)))

                    # If this frame's plate is UNKNOWN but we have consensus from prior frames, use it
                    if (not plate_text or plate_text == "UNKNOWN") and all_plate_readings:
                        consensus_text = _get_plate_consensus(all_plate_readings)
                        if consensus_text:
                            plate_text = consensus_text

                    payload = {
                        "cameraId": camera_id,
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                        "violationType": vtype,
                        "confidence": v["confidence"],
                        "meta": v.get("meta", {}),
                        "proofImageBase64": proof_b64,
                        "plateText": plate_text,
                        "plateCropBase64": plate_crop,
                    }

                    try:
                        resp = client.post(
                            callback_url, json=payload,
                            headers={"X-AI-KEY": AI_API_KEY},
                        )
                        if resp.status_code in [200, 201]:
                            job["violationsFound"] += 1
                            print(f"[Job {job_id[:8]}] SENT {vtype} "
                                  f"conf={v['confidence']:.0%} plate={plate_text or 'N/A'}")
                        else:
                            print(f"[Job {job_id[:8]}] Backend rejected: {resp.status_code} {resp.text[:200]}")
                    except Exception as e:
                        print(f"[Job {job_id[:8]}] Send error: {e}")

            except Exception as e:
                print(f"[Job {job_id[:8]}] Frame {frame_num} error: {e}")
                traceback.print_exc()

            if job["framesProcessed"] % 30 == 0:
                print(f"[Job {job_id[:8]}] Progress: {job['framesProcessed']} frames, "
                      f"{job['violationsFound']} violations")

        cap.release()
        client.close()
        job["status"] = "completed"
        elapsed = time.time() - job["startTime"]
        print(f"[Job {job_id[:8]}] DONE — {job['framesProcessed']} frames, "
              f"{job['violationsFound']} violations, {elapsed:.1f}s")

    except Exception as e:
        job["status"] = "failed"
        job["error"] = str(e)
        print(f"[Job {job_id[:8]}] FAILED: {e}")
        traceback.print_exc()


def _get_plate_consensus(readings: List[Tuple[str, float]]) -> Optional[str]:
    """Get most frequent plate reading from multi-frame collection."""
    from collections import Counter
    texts = [r[0] for r in readings if r[0] and r[0] != "UNKNOWN"]
    if not texts:
        return None
    # Count exact matches
    counter = Counter(texts)
    most_common_text, count = counter.most_common(1)[0]
    if count >= 2:
        return most_common_text
    # Check similar readings (edit distance <= 2)
    for text in texts:
        similar = sum(1 for t in texts if _levenshtein_distance(text, t) <= 2)
        if similar >= 2:
            return text
    # Return highest confidence reading
    best = max(readings, key=lambda r: r[1])
    return best[0] if best[1] > 0.3 else None


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
