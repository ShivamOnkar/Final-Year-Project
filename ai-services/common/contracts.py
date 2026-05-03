"""
Pydantic models for API contracts between services.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class BoundingBox(BaseModel):
    """Bounding box with confidence and class."""
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float = Field(ge=0, le=1)
    class_name: str


class Point(BaseModel):
    """2D point."""
    x: float
    y: float


# ============================================
# Helmet Detection Service Contracts
# ============================================

class HelmetDetectionRequest(BaseModel):
    """Request for helmet detection."""
    image_base64: str


class HelmetDetectionResponse(BaseModel):
    """Response from helmet detection."""
    helmetViolation: bool
    confidence: float = Field(ge=0, le=1)
    riderCount: int = 0
    boxes: List[BoundingBox] = []
    annotatedFrameBase64: Optional[str] = None


# ============================================
# Triple Ride Detection Service Contracts
# ============================================

class TripleRideDetectionRequest(BaseModel):
    """Request for triple ride detection."""
    image_base64: str


class TripleRideDetectionResponse(BaseModel):
    """Response from triple ride detection."""
    tripleRideViolation: bool
    riderCount: int = 0
    confidence: float = Field(ge=0, le=1)
    boxes: List[BoundingBox] = []
    annotatedFrameBase64: Optional[str] = None


# ============================================
# ANPR Service Contracts
# ============================================

class ANPRDetectionRequest(BaseModel):
    """Request for ANPR detection."""
    image_base64: str


class ANPRDetectionResponse(BaseModel):
    """Response from ANPR detection."""
    plateDetected: bool
    plateText: Optional[str] = None
    ocrConfidence: float = Field(ge=0, le=1, default=0)
    plateBox: Optional[BoundingBox] = None
    plateCropBase64: Optional[str] = None


# ============================================
# Orchestrator Contracts
# ============================================

class ViolationMeta(BaseModel):
    """Metadata for a violation event."""
    riderCount: Optional[int] = None
    speedKmph: Optional[float] = None
    speedLimitKmph: Optional[float] = None
    signalState: Optional[str] = None
    ocrConfidence: Optional[float] = None


class ViolationEvent(BaseModel):
    """Violation event to send to backend."""
    cameraId: str
    timestamp: str
    violationType: str
    plateText: Optional[str] = None
    confidence: float = Field(ge=0, le=1)
    meta: Dict[str, Any] = {}
    proofImageBase64: Optional[str] = None
    plateCropBase64: Optional[str] = None
    trackId: Optional[str] = None


class CongestionEvent(BaseModel):
    """Congestion event to send to backend."""
    cameraId: str
    windowStart: str
    windowEnd: str
    vehicleCount: int
    level: str  # LOW, MEDIUM, HIGH


# ============================================
# Frame Data Contracts
# ============================================

class FrameData(BaseModel):
    """Internal frame data structure."""
    frameId: str
    cameraId: str
    timestamp: str
    # Note: frame is numpy array, not included in Pydantic model


class CameraConfig(BaseModel):
    """Camera configuration from backend."""
    cameraId: str
    location: str
    sourceType: str = "MP4"
    sourcePath: Optional[str] = None
    stopLine: Optional[Dict[str, Point]] = None
    signalMode: str = "MANUAL"
    currentSignalState: str = "GREEN"
    calibration: Optional[Dict[str, Any]] = None
    speedLimitKmph: float = 50
    detectionROI: Optional[Dict[str, float]] = None


# ============================================
# Health Check
# ============================================

class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    service: str
    version: str = "1.0.0"
