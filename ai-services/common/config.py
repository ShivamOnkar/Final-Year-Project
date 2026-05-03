"""
Configuration module for AI services.
Loads settings from environment variables.
"""

import os
from dotenv import load_dotenv

# ── Resolve ai-services root directory (works from any subdirectory) ──
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))         # common/
AI_SERVICES_ROOT = os.path.dirname(_THIS_DIR)                  # ai-services/

# Load .env from ai-services root
load_dotenv(os.path.join(AI_SERVICES_ROOT, ".env"))

# Service URLs
HELMET_SERVICE_URL = os.getenv("HELMET_SERVICE_URL", "http://localhost:8001")
TRIPLE_RIDE_SERVICE_URL = os.getenv("TRIPLE_RIDE_SERVICE_URL", "http://localhost:8002")
ANPR_SERVICE_URL = os.getenv("ANPR_SERVICE_URL", "http://localhost:8003")

# Backend configuration
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:5001")
AI_API_KEY = os.getenv("AI_API_KEY", "hybrid_traffic_ai_key_2024_secure")

# Model paths — always resolved relative to ai-services/ root
def _model_path(env_key: str, default_relative: str) -> str:
    """Resolve model path: if env is set and absolute, use it; otherwise resolve relative to ai-services/."""
    raw = os.getenv(env_key, default_relative)
    if os.path.isabs(raw):
        return raw
    return os.path.join(AI_SERVICES_ROOT, raw)

YOLO_MODEL_PATH = _model_path("YOLO_MODEL_PATH", "yolo11s.pt")
HELMET_MODEL_PATH = _model_path("HELMET_MODEL_PATH", "models/helmet_detector.pt")
PLATE_MODEL_PATH = _model_path("PLATE_MODEL_PATH", "models/plate_detector.pt")

# Detection thresholds — tuned for high accuracy with trained models
HELMET_CONFIDENCE_THRESHOLD = float(os.getenv("HELMET_CONFIDENCE_THRESHOLD", "0.45"))
HELMET_HEAD_CONFIDENCE = float(os.getenv("HELMET_HEAD_CONFIDENCE", "0.35"))
TRIPLE_RIDE_CONFIDENCE_THRESHOLD = float(os.getenv("TRIPLE_RIDE_CONFIDENCE_THRESHOLD", "0.5"))
PLATE_CONFIDENCE_THRESHOLD = float(os.getenv("PLATE_CONFIDENCE_THRESHOLD", "0.4"))
OCR_CONFIDENCE_THRESHOLD = float(os.getenv("OCR_CONFIDENCE_THRESHOLD", "0.3"))

# Frame processing (higher resolution for better small-object detection)
FRAME_SAMPLE_FPS = int(os.getenv("FRAME_SAMPLE_FPS", "3"))
FRAME_RESIZE_WIDTH = int(os.getenv("FRAME_RESIZE_WIDTH", "1280"))

# Deduplication
DEDUP_WINDOW_SECONDS = int(os.getenv("DEDUP_WINDOW_SECONDS", "30"))

# COCO class IDs (used by general YOLO model)
COCO_CLASSES = {
    'person': 0,
    'bicycle': 1,
    'car': 2,
    'motorcycle': 3,
    'bus': 5,
    'truck': 7,
}

# Trained helmet model classes (from datasets/helmet/data.yaml)
# This model detects helmeted heads — class 0 = "head" (with helmet visible)
# Strategy: riders WITHOUT a "head" detection overlapping them = no helmet = violation
HELMET_MODEL_CLASSES = {
    'head': 0,  # Helmeted head detection
}

# Trained plate model classes (from datasets/plate/data.yaml)
PLATE_MODEL_CLASSES = {
    'License_Plate': 0,
}

# NMS IoU threshold for suppressing overlapping detections
NMS_IOU_THRESHOLD = float(os.getenv("NMS_IOU_THRESHOLD", "0.45"))

# Rider-motorcycle association thresholds
RIDER_MOTO_EXPAND_X = 50    # Horizontal expansion of motorcycle box to catch riders
RIDER_MOTO_EXPAND_Y = 120   # Vertical expansion (riders sit above motorcycle)
RIDER_HEAD_RATIO = 0.3      # Top 30% of person box = head region
HELMET_HEAD_IOU_THRESHOLD = 0.15  # Minimum overlap between helmet detection and head region

# Speed calculation tolerance
SPEED_TOLERANCE_KMPH = 5  # Allow 5 km/h tolerance before triggering violation

# Congestion update interval
CONGESTION_UPDATE_INTERVAL = int(os.getenv("CONGESTION_UPDATE_INTERVAL", "60"))  # seconds

# OCR preprocessing — multiple strategies for best plate reading
OCR_RESIZE_SCALE = 3        # Upscale plate crop before OCR
OCR_MAX_CANDIDATES = 5      # Max OCR candidates to consider
