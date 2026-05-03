"""
Utility functions for AI services.
"""

import base64
import cv2
import numpy as np
from datetime import datetime
from typing import Optional, Tuple, List


def encode_image_base64(image: np.ndarray, quality: int = 85) -> str:
    """
    Encode numpy image array to base64 JPEG string.

    Args:
        image: BGR numpy array
        quality: JPEG quality (0-100)

    Returns:
        Base64 encoded string
    """
    encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
    _, buffer = cv2.imencode('.jpg', image, encode_param)
    return base64.b64encode(buffer).decode('utf-8')


def decode_base64_image(base64_str: str) -> np.ndarray:
    """
    Decode base64 string to numpy image array.

    Args:
        base64_str: Base64 encoded image string

    Returns:
        BGR numpy array
    """
    # Remove data URL prefix if present
    if ',' in base64_str:
        base64_str = base64_str.split(',')[1]

    img_data = base64.b64decode(base64_str)
    nparr = np.frombuffer(img_data, np.uint8)
    return cv2.imdecode(nparr, cv2.IMREAD_COLOR)


def get_iso_timestamp() -> str:
    """Get current timestamp in ISO format."""
    return datetime.utcnow().isoformat() + "Z"


def resize_frame(frame: np.ndarray, target_width: int = 640) -> np.ndarray:
    """
    Resize frame maintaining aspect ratio.

    Args:
        frame: Input BGR image
        target_width: Target width in pixels

    Returns:
        Resized image
    """
    h, w = frame.shape[:2]
    if w == target_width:
        return frame

    aspect = h / w
    new_h = int(target_width * aspect)
    return cv2.resize(frame, (target_width, new_h))


def compute_iou(box1: List[float], box2: List[float]) -> float:
    """
    Compute Intersection over Union of two bounding boxes.

    Args:
        box1: [x1, y1, x2, y2]
        box2: [x1, y1, x2, y2]

    Returns:
        IoU value (0-1)
    """
    x1_1, y1_1, x2_1, y2_1 = box1
    x1_2, y1_2, x2_2, y2_2 = box2

    xi1 = max(x1_1, x1_2)
    yi1 = max(y1_1, y1_2)
    xi2 = min(x2_1, x2_2)
    yi2 = min(y2_1, y2_2)

    inter_area = max(0, xi2 - xi1) * max(0, yi2 - yi1)
    box1_area = (x2_1 - x1_1) * (y2_1 - y1_1)
    box2_area = (x2_2 - x1_2) * (y2_2 - y1_2)
    union_area = box1_area + box2_area - inter_area

    return inter_area / union_area if union_area > 0 else 0


def box_overlap(box1: List[float], box2: List[float], threshold: float = 0.1) -> bool:
    """
    Check if two boxes have significant overlap.

    Args:
        box1: [x1, y1, x2, y2]
        box2: [x1, y1, x2, y2]
        threshold: Minimum overlap ratio

    Returns:
        True if boxes overlap significantly
    """
    x1_1, y1_1, x2_1, y2_1 = box1
    x1_2, y1_2, x2_2, y2_2 = box2

    xi1 = max(x1_1, x1_2)
    yi1 = max(y1_1, y1_2)
    xi2 = min(x2_1, x2_2)
    yi2 = min(y2_1, y2_2)

    if xi2 <= xi1 or yi2 <= yi1:
        return False

    inter_area = (xi2 - xi1) * (yi2 - yi1)
    box1_area = (x2_1 - x1_1) * (y2_1 - y1_1)

    return (inter_area / box1_area) > threshold if box1_area > 0 else False


def get_box_center(box: List[float]) -> Tuple[float, float]:
    """
    Get center point of a bounding box.

    Args:
        box: [x1, y1, x2, y2]

    Returns:
        (center_x, center_y)
    """
    x1, y1, x2, y2 = box
    return ((x1 + x2) / 2, (y1 + y2) / 2)


def point_in_box(point: Tuple[float, float], box: List[float]) -> bool:
    """
    Check if a point is inside a bounding box.

    Args:
        point: (x, y)
        box: [x1, y1, x2, y2]

    Returns:
        True if point is inside box
    """
    x, y = point
    x1, y1, x2, y2 = box
    return x1 <= x <= x2 and y1 <= y <= y2


def point_below_line(point: Tuple[float, float], line_p1: Tuple[float, float], line_p2: Tuple[float, float]) -> bool:
    """
    Check if a point is below a line (for stop line detection).

    Args:
        point: (x, y)
        line_p1: First point of line (x, y)
        line_p2: Second point of line (x, y)

    Returns:
        True if point is below the line
    """
    x, y = point
    x1, y1 = line_p1
    x2, y2 = line_p2
    return (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1) > 0


def calculate_distance(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    """
    Calculate Euclidean distance between two points.

    Args:
        p1: First point (x, y)
        p2: Second point (x, y)

    Returns:
        Distance in pixels
    """
    return ((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)**0.5


def expand_box(box: List[float], expand_x: int = 20, expand_y: int = 50) -> List[float]:
    """
    Expand a bounding box by given amounts.

    Args:
        box: [x1, y1, x2, y2]
        expand_x: Pixels to expand horizontally
        expand_y: Pixels to expand vertically

    Returns:
        Expanded box [x1, y1, x2, y2]
    """
    x1, y1, x2, y2 = box
    return [
        max(0, x1 - expand_x),
        max(0, y1 - expand_y),
        x2 + expand_x,
        y2 + expand_y
    ]


def get_head_region(person_box: List[float], head_ratio: float = 0.3) -> List[float]:
    """
    Get the head region of a person bounding box.

    Args:
        person_box: [x1, y1, x2, y2]
        head_ratio: Ratio of person height for head region (default 30%)

    Returns:
        Head region box [x1, y1, x2, y2]
    """
    x1, y1, x2, y2 = person_box
    height = y2 - y1
    head_height = height * head_ratio
    return [x1, y1, x2, y1 + head_height]
