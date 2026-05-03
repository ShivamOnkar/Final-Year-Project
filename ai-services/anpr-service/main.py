"""
ANPR (Automatic Number Plate Recognition) Service
FastAPI microservice using trained YOLO plate detector + multi-pass EasyOCR.

Pipeline:
  1. Trained YOLO model localizes license plate with high precision
  2. Plate crop is preprocessed with multiple strategies
  3. EasyOCR runs on each preprocessed variant
  4. Best result selected by Indian plate format confidence scoring
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.contracts import (
    ANPRDetectionRequest,
    ANPRDetectionResponse,
    BoundingBox,
    HealthResponse
)
from common.utils import decode_base64_image, encode_image_base64
from common.drawing import draw_box, draw_plate_text, COLORS
from common.config import (
    PLATE_CONFIDENCE_THRESHOLD,
    OCR_CONFIDENCE_THRESHOLD,
    PLATE_MODEL_PATH,
    NMS_IOU_THRESHOLD,
    FRAME_RESIZE_WIDTH,
    OCR_RESIZE_SCALE,
    OCR_MAX_CANDIDATES,
)

import cv2
import numpy as np
import easyocr
import re
import pathlib

app = FastAPI(
    title="ANPR Detection Service",
    description="Trained YOLO plate detector + multi-pass OCR for maximum accuracy",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Load EasyOCR ──
print("Loading EasyOCR reader...")
reader = easyocr.Reader(['en'], gpu=False)
print("EasyOCR loaded successfully")

# ── Load trained YOLO plate detector ──
plate_model = None
try:
    if pathlib.Path(PLATE_MODEL_PATH).exists():
        import torch
        _orig = torch.load
        def _patch(*a, **kw):
            kw.setdefault('weights_only', False)
            return _orig(*a, **kw)
        torch.load = _patch
        from ultralytics import YOLO
        plate_model = YOLO(PLATE_MODEL_PATH)
        print(f"Trained plate model loaded — classes: {plate_model.names}")
    else:
        print(f"WARNING: Plate model not found at {PLATE_MODEL_PATH}")
        print("WARNING: Falling back to contour-based detection (much less accurate)")
except Exception as e:
    print(f"Plate model load failed: {e}")


@app.get("/health", response_model=HealthResponse)
def health_check():
    return HealthResponse(
        status="healthy" if plate_model else "degraded",
        service="anpr-detection",
        version="2.0.0"
    )


@app.post("/detect/anpr", response_model=ANPRDetectionResponse)
def detect_plate(request: ANPRDetectionRequest):
    """
    Detect and read license plate:
    1. YOLO model localizes plate region (or contour fallback)
    2. Multi-pass preprocessing for robust OCR
    3. Format-aware scoring picks best reading
    """
    try:
        image = decode_base64_image(request.image_base64)

        # Step 1: Localize plate
        if plate_model is not None:
            plate_crops, plate_boxes = _find_plates_yolo(image)
        else:
            crop, box = _find_plate_contour(image)
            plate_crops = [crop] if crop is not None else []
            plate_boxes = [box] if box is not None else []

        if not plate_crops:
            return ANPRDetectionResponse(
                plateDetected=False,
                plateText=None,
                ocrConfidence=0.0,
                plateBox=None,
                plateCropBase64=None,
            )

        # Step 2 & 3: Multi-pass OCR on best plate crop
        best_text = None
        best_conf = 0.0
        best_crop = plate_crops[0]
        best_box = plate_boxes[0]

        for crop, box in zip(plate_crops, plate_boxes):
            text, conf = _multi_pass_ocr(crop)
            if conf > best_conf:
                best_text = text
                best_conf = conf
                best_crop = crop
                best_box = box

        if best_conf < OCR_CONFIDENCE_THRESHOLD:
            best_text = "UNKNOWN"

        bbox_output = None
        if best_box:
            bbox_output = BoundingBox(
                x1=best_box[0], y1=best_box[1],
                x2=best_box[2], y2=best_box[3],
                confidence=best_conf, class_name="plate",
            )

        return ANPRDetectionResponse(
            plateDetected=True,
            plateText=best_text,
            ocrConfidence=best_conf,
            plateBox=bbox_output,
            plateCropBase64=encode_image_base64(best_crop),
        )

    except Exception as e:
        print(f"ANPR detection error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


def _find_plates_yolo(image):
    """Find all license plates using trained YOLO model. Returns top candidates."""
    results = plate_model(
        image,
        conf=PLATE_CONFIDENCE_THRESHOLD,
        iou=NMS_IOU_THRESHOLD,
        imgsz=FRAME_RESIZE_WIDTH,
        verbose=False,
    )

    detections = []
    for result in results:
        for box in result.boxes:
            conf = float(box.conf[0])
            xyxy = box.xyxy[0].cpu().numpy().tolist()
            detections.append((xyxy, conf))

    # Sort by confidence descending
    detections.sort(key=lambda x: x[1], reverse=True)

    crops = []
    boxes = []
    h, w = image.shape[:2]

    for xyxy, conf in detections[:3]:  # Top 3 plate candidates
        x1, y1, x2, y2 = [int(v) for v in xyxy]
        # Add padding for better OCR
        pad_x = max(5, int((x2 - x1) * 0.08))
        pad_y = max(3, int((y2 - y1) * 0.12))
        x1 = max(0, x1 - pad_x)
        y1 = max(0, y1 - pad_y)
        x2 = min(w, x2 + pad_x)
        y2 = min(h, y2 + pad_y)

        crop = image[y1:y2, x1:x2]
        if crop.size > 0:
            crops.append(crop)
            boxes.append([x1, y1, x2, y2])

    return crops, boxes


def _find_plate_contour(image):
    """Fallback: find plate using contour detection (less accurate)."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 100, 200)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    edges = cv2.dilate(edges, kernel, iterations=1)
    contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:30]:
        x, y, w, h = cv2.boundingRect(contour)
        aspect_ratio = w / h if h > 0 else 0

        if 1.5 <= aspect_ratio <= 6.0 and w > 60 and h > 15:
            if w < image.shape[1] * 0.8 and h < image.shape[0] * 0.5:
                pad = 5
                x1 = max(0, x - pad)
                y1 = max(0, y - pad)
                x2 = min(image.shape[1], x + w + pad)
                y2 = min(image.shape[0], y + h + pad)
                return image[y1:y2, x1:x2], [x1, y1, x2, y2]

    return None, None


def _multi_pass_ocr(plate_img):
    """
    Run OCR with multiple preprocessing strategies and pick the best result.
    Each strategy handles different lighting/contrast conditions.
    """
    preprocessed_variants = _preprocess_multi(plate_img)

    best_text = "UNKNOWN"
    best_score = 0.0

    for variant in preprocessed_variants:
        try:
            ocr_results = reader.readtext(variant, paragraph=False)
        except Exception:
            continue

        # Combine all text fragments from this variant
        fragments = []
        total_conf = 0.0
        count = 0

        for (bbox, text, conf) in ocr_results:
            if conf > 0.1 and len(text.strip()) > 0:
                fragments.append(text.strip())
                total_conf += conf
                count += 1

        if not fragments:
            continue

        combined = ''.join(fragments)
        cleaned = _clean_plate_text(combined)
        avg_conf = total_conf / count if count > 0 else 0

        # Score = OCR confidence * format bonus
        format_score = _indian_plate_format_score(cleaned)
        final_score = avg_conf * (1.0 + format_score)

        if final_score > best_score and len(cleaned) >= 4:
            best_score = final_score
            best_text = cleaned

    # Normalize best_score back to 0-1 range
    normalized_conf = min(1.0, best_score / 2.0) if best_score > 0 else 0.0
    return best_text, normalized_conf


def _preprocess_multi(plate_img):
    """Generate multiple preprocessed versions for OCR robustness."""
    scale = OCR_RESIZE_SCALE
    resized = cv2.resize(plate_img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

    variants = []

    # 1. Adaptive threshold (handles uneven lighting)
    adaptive = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
    )
    variants.append(cv2.fastNlMeansDenoising(adaptive, h=10))

    # 2. OTSU threshold (good for bimodal histograms)
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants.append(otsu)

    # 3. Morphological close + threshold (fills gaps in characters)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    morph = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    _, morph_thresh = cv2.threshold(morph, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants.append(morph_thresh)

    # 4. CLAHE (Contrast Limited Adaptive Histogram Equalization)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    equalized = clahe.apply(gray)
    _, clahe_thresh = cv2.threshold(equalized, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants.append(clahe_thresh)

    # 5. Inverted (for dark plates with light text)
    variants.append(cv2.bitwise_not(adaptive))

    # 6. Raw grayscale (sometimes works best)
    variants.append(gray)

    return variants


def _clean_plate_text(text):
    """Clean and normalize plate text for Indian plates (XX00XX0000)."""
    cleaned = re.sub(r'[^A-Za-z0-9]', '', text).upper()

    if not cleaned:
        return "UNKNOWN"

    # Context-aware OCR corrections for Indian plates
    if len(cleaned) >= 9:
        chars = list(cleaned)
        letter_to_digit = {'O': '0', 'I': '1', 'S': '5', 'B': '8', 'G': '6', 'Z': '2', 'D': '0'}
        digit_to_letter = {'0': 'O', '1': 'I', '5': 'S', '8': 'B'}

        # Positions 0-1: letters (state code)
        for i in range(min(2, len(chars))):
            if chars[i] in digit_to_letter:
                chars[i] = digit_to_letter[chars[i]]

        # Positions 2-3: digits (district code)
        for i in range(2, min(4, len(chars))):
            if chars[i] in letter_to_digit:
                chars[i] = letter_to_digit[chars[i]]

        # Middle positions (4-5 or 4-6): letters (series code)
        digit_suffix_start = len(chars) - 4
        for i in range(4, min(digit_suffix_start, len(chars))):
            if chars[i] in digit_to_letter:
                chars[i] = digit_to_letter[chars[i]]

        # Last 4: digits (registration number)
        for i in range(max(digit_suffix_start, 4), len(chars)):
            if chars[i] in letter_to_digit:
                chars[i] = letter_to_digit[chars[i]]

        cleaned = ''.join(chars)

    return cleaned


def _indian_plate_format_score(text):
    """
    Score how well text matches Indian license plate format.
    Format: XX00XX0000 (e.g., MH01AB1234)
    Returns 0.0 to 1.0 bonus score.
    """
    if not text or len(text) < 6:
        return 0.0

    score = 0.0

    # Check length (9-11 chars is typical)
    if 9 <= len(text) <= 11:
        score += 0.3
    elif 7 <= len(text) <= 12:
        score += 0.1

    # Check state code (first 2 = letters)
    if len(text) >= 2 and text[0].isalpha() and text[1].isalpha():
        score += 0.2
        # Known Indian state codes
        state_codes = {
            'MH', 'DL', 'KA', 'TN', 'AP', 'TS', 'UP', 'RJ', 'GJ', 'MP',
            'WB', 'KL', 'PB', 'HR', 'BR', 'OR', 'JH', 'CG', 'UK', 'HP',
            'JK', 'GA', 'AS', 'NL', 'MN', 'ML', 'MZ', 'TR', 'SK', 'AR',
            'CH', 'DN', 'DD', 'AN', 'LD', 'PY',
        }
        if text[:2] in state_codes:
            score += 0.2

    # Check district code (positions 2-3 = digits)
    if len(text) >= 4 and text[2].isdigit() and text[3].isdigit():
        score += 0.15

    # Check ending digits (last 4 = digits)
    if len(text) >= 8 and text[-4:].isdigit():
        score += 0.15

    return score


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
