"""
Drawing utilities for annotation and visualization.
"""

import cv2
import numpy as np
from typing import List, Tuple, Optional

# Color palette (BGR format)
COLORS = {
    'helmet': (0, 255, 0),       # Green
    'no_helmet': (0, 0, 255),    # Red
    'motorcycle': (255, 165, 0),  # Orange
    'person': (255, 255, 0),     # Cyan
    'plate': (0, 255, 255),      # Yellow
    'violation': (0, 0, 255),    # Red
    'vehicle': (255, 128, 0),    # Blue-ish
    'stop_line': (0, 0, 255),    # Red
    'green': (0, 255, 0),
    'red': (0, 0, 255),
    'yellow': (0, 255, 255),
}


def draw_box(
    image: np.ndarray,
    box: List[float],
    label: str,
    color: Tuple[int, int, int] = (0, 255, 0),
    thickness: int = 2
) -> np.ndarray:
    """
    Draw a bounding box with label on image.

    Args:
        image: BGR numpy array
        box: [x1, y1, x2, y2]
        label: Text label
        color: BGR color tuple
        thickness: Line thickness

    Returns:
        Annotated image
    """
    x1, y1, x2, y2 = [int(c) for c in box]

    # Draw rectangle
    cv2.rectangle(image, (x1, y1), (x2, y2), color, thickness)

    # Draw label background
    (text_w, text_h), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
    cv2.rectangle(image, (x1, y1 - text_h - 10), (x1 + text_w + 4, y1), color, -1)

    # Draw label text
    cv2.putText(image, label, (x1 + 2, y1 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

    return image


def draw_violation_overlay(
    image: np.ndarray,
    violation_type: str,
    confidence: float
) -> np.ndarray:
    """
    Draw violation overlay banner on top of image.

    Args:
        image: BGR numpy array
        violation_type: Type of violation
        confidence: Detection confidence (0-1)

    Returns:
        Annotated image
    """
    overlay = image.copy()
    h, w = image.shape[:2]

    # Red banner at top
    cv2.rectangle(overlay, (0, 0), (w, 50), (0, 0, 200), -1)

    # Blend overlay
    cv2.addWeighted(overlay, 0.7, image, 0.3, 0, image)

    # Text
    text = f"VIOLATION: {violation_type} ({confidence:.0%})"
    cv2.putText(image, text, (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

    return image


def draw_stop_line(
    image: np.ndarray,
    p1: Tuple[int, int],
    p2: Tuple[int, int],
    color: Tuple[int, int, int] = (0, 0, 255),
    thickness: int = 3
) -> np.ndarray:
    """
    Draw stop line on image.

    Args:
        image: BGR numpy array
        p1: First point (x, y)
        p2: Second point (x, y)
        color: BGR color tuple
        thickness: Line thickness

    Returns:
        Annotated image
    """
    cv2.line(image, p1, p2, color, thickness)
    return image


def draw_track_path(
    image: np.ndarray,
    points: List[Tuple[int, int]],
    color: Tuple[int, int, int] = (255, 0, 255),
    thickness: int = 2
) -> np.ndarray:
    """
    Draw tracking path on image.

    Args:
        image: BGR numpy array
        points: List of (x, y) points
        color: BGR color tuple
        thickness: Line thickness

    Returns:
        Annotated image
    """
    if len(points) < 2:
        return image

    for i in range(1, len(points)):
        pt1 = (int(points[i-1][0]), int(points[i-1][1]))
        pt2 = (int(points[i][0]), int(points[i][1]))
        cv2.line(image, pt1, pt2, color, thickness)

    return image


def draw_speed_indicator(
    image: np.ndarray,
    speed: float,
    limit: float,
    position: Tuple[int, int] = (10, 80)
) -> np.ndarray:
    """
    Draw speed indicator on image.

    Args:
        image: BGR numpy array
        speed: Current speed in km/h
        limit: Speed limit in km/h
        position: Position for text (x, y)

    Returns:
        Annotated image
    """
    is_violation = speed > limit
    color = COLORS['red'] if is_violation else COLORS['green']

    text = f"Speed: {speed:.1f} km/h (Limit: {limit})"
    cv2.putText(image, text, position, cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

    return image


def draw_rider_count(
    image: np.ndarray,
    count: int,
    box: List[float],
    is_violation: bool = False
) -> np.ndarray:
    """
    Draw rider count indicator near motorcycle.

    Args:
        image: BGR numpy array
        count: Number of riders
        box: Motorcycle bounding box [x1, y1, x2, y2]
        is_violation: Whether this is a triple ride violation

    Returns:
        Annotated image
    """
    x1, y1, x2, y2 = [int(c) for c in box]
    color = COLORS['violation'] if is_violation else COLORS['green']

    text = f"Riders: {count}"
    cv2.putText(image, text, (x1, y2 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    return image


def draw_plate_text(
    image: np.ndarray,
    text: str,
    box: List[float],
    confidence: float
) -> np.ndarray:
    """
    Draw plate text near plate box.

    Args:
        image: BGR numpy array
        text: Plate text
        box: Plate bounding box [x1, y1, x2, y2]
        confidence: OCR confidence

    Returns:
        Annotated image
    """
    x1, y1, x2, y2 = [int(c) for c in box]

    label = f"{text} ({confidence:.0%})"
    cv2.putText(image, label, (x1, y2 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLORS['plate'], 2)

    return image


def draw_signal_state(
    image: np.ndarray,
    state: str,
    position: Tuple[int, int] = (10, 30)
) -> np.ndarray:
    """
    Draw traffic signal state indicator.

    Args:
        image: BGR numpy array
        state: Signal state (RED/GREEN/YELLOW)
        position: Position for indicator

    Returns:
        Annotated image
    """
    color_map = {
        'RED': COLORS['red'],
        'GREEN': COLORS['green'],
        'YELLOW': COLORS['yellow']
    }
    color = color_map.get(state, (128, 128, 128))

    # Draw circle indicator
    cv2.circle(image, position, 20, color, -1)
    cv2.circle(image, position, 20, (255, 255, 255), 2)

    # Draw text
    cv2.putText(image, state, (position[0] + 30, position[1] + 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    return image


def create_evidence_frame(
    frame: np.ndarray,
    violation_type: str,
    details: dict
) -> np.ndarray:
    """
    Create a complete evidence frame with all annotations.

    Args:
        frame: Original BGR frame
        violation_type: Type of violation
        details: Dictionary with violation details

    Returns:
        Annotated evidence frame
    """
    annotated = frame.copy()
    h, w = annotated.shape[:2]

    # Add violation banner
    confidence = details.get('confidence', 0)
    annotated = draw_violation_overlay(annotated, violation_type, confidence)

    # Add timestamp
    timestamp = details.get('timestamp', '')
    cv2.putText(annotated, timestamp, (w - 200, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    # Add camera ID
    camera_id = details.get('cameraId', '')
    cv2.putText(annotated, f"Camera: {camera_id}", (10, h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    return annotated
