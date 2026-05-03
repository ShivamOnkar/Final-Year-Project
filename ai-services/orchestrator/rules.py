"""
Rules Engine Module
Handles deduplication, speed calculation, and stop line detection.
"""

from typing import Dict, Set, Optional, Tuple, List
from datetime import datetime, timedelta
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.config import DEDUP_WINDOW_SECONDS, SPEED_TOLERANCE_KMPH


class DeduplicationManager:
    """
    Manages deduplication of violation events.

    Prevents the same violation from being reported multiple times
    within a configurable time window.
    """

    def __init__(self, window_seconds: int = DEDUP_WINDOW_SECONDS):
        """
        Initialize deduplication manager.

        Args:
            window_seconds: Time window for deduplication (default 30s)
        """
        self.window_seconds = window_seconds
        self._seen: Dict[str, datetime] = {}

    def _generate_key(
        self,
        camera_id: str,
        plate_text: Optional[str],
        violation_type: str,
        track_id: Optional[str] = None
    ) -> str:
        """Generate deduplication key."""
        if plate_text and plate_text != 'UNKNOWN':
            # Use plate for dedup if known
            return f"{camera_id}:{plate_text}:{violation_type}"
        elif track_id:
            # Use track ID if plate unknown
            return f"{camera_id}:{track_id}:{violation_type}"
        else:
            # Fallback: unique key (no dedup)
            return f"{camera_id}:unknown:{violation_type}:{datetime.utcnow().isoformat()}"

    def should_process(
        self,
        camera_id: str,
        plate_text: Optional[str],
        violation_type: str,
        track_id: Optional[str] = None
    ) -> bool:
        """
        Check if this violation should be processed (not a duplicate).

        Args:
            camera_id: Camera identifier
            plate_text: License plate (if detected)
            violation_type: Type of violation
            track_id: Track ID from object tracking

        Returns:
            True if violation should be processed
        """
        key = self._generate_key(camera_id, plate_text, violation_type, track_id)
        now = datetime.utcnow()

        # Clean old entries
        self._cleanup(now)

        if key in self._seen:
            return False

        self._seen[key] = now
        return True

    def _cleanup(self, current_time: datetime):
        """Remove expired entries."""
        cutoff = current_time - timedelta(seconds=self.window_seconds)
        expired = [k for k, v in self._seen.items() if v < cutoff]
        for k in expired:
            del self._seen[k]

    def get_stats(self) -> Dict:
        """Get deduplication statistics."""
        return {
            "active_keys": len(self._seen),
            "window_seconds": self.window_seconds
        }


class SpeedCalculator:
    """
    Calculate vehicle speed from tracked positions.

    Uses calibration data to convert pixel distance to real-world distance.
    """

    def __init__(self, calibration: Optional[dict] = None):
        """
        Initialize speed calculator.

        Args:
            calibration: Dict with p1, p2 (pixel coords) and realDistanceMeters
        """
        self.calibration = calibration
        self.meters_per_pixel = None
        self._calculate_scale()

    def _calculate_scale(self):
        """Calculate meters per pixel from calibration data."""
        if not self.calibration:
            self.meters_per_pixel = None
            return

        p1 = self.calibration.get('p1', {})
        p2 = self.calibration.get('p2', {})
        real_dist = self.calibration.get('realDistanceMeters', 10)

        if not all([p1.get('x'), p1.get('y'), p2.get('x'), p2.get('y')]):
            self.meters_per_pixel = None
            return

        pixel_dist = ((p2['x'] - p1['x'])**2 + (p2['y'] - p1['y'])**2)**0.5
        self.meters_per_pixel = real_dist / pixel_dist if pixel_dist > 0 else None

        print(f"Speed calibration: {self.meters_per_pixel:.4f} m/pixel")

    def calculate_speed(
        self,
        positions: List[Tuple[float, float]],
        timestamps: List[datetime]
    ) -> Optional[float]:
        """
        Calculate speed from position history.

        Args:
            positions: List of (x, y) tuples
            timestamps: List of datetime objects

        Returns:
            Speed in km/h or None if cannot calculate
        """
        if not self.meters_per_pixel or len(positions) < 2:
            return None

        # Use first and last positions for speed calculation
        p1, p2 = positions[0], positions[-1]
        t1, t2 = timestamps[0], timestamps[-1]

        # Calculate pixel distance
        pixel_dist = ((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)**0.5

        # Convert to meters
        meters = pixel_dist * self.meters_per_pixel

        # Calculate time delta
        time_delta = (t2 - t1).total_seconds()
        if time_delta <= 0:
            return None

        # Calculate speed
        speed_mps = meters / time_delta  # meters per second
        speed_kmph = speed_mps * 3.6     # km per hour

        return round(speed_kmph, 1)

    def is_speeding(self, speed: float, limit: float) -> bool:
        """
        Check if speed exceeds limit (with tolerance).

        Args:
            speed: Current speed in km/h
            limit: Speed limit in km/h

        Returns:
            True if speeding
        """
        return speed > (limit + SPEED_TOLERANCE_KMPH)


class StopLineChecker:
    """
    Check if vehicle crossed stop line during red signal.
    """

    def __init__(self, stop_line: Optional[dict] = None):
        """
        Initialize stop line checker.

        Args:
            stop_line: Dict with p1 and p2 (pixel coords)
        """
        self.stop_line = stop_line
        self.enabled = self._validate_config()

    def _validate_config(self) -> bool:
        """Validate stop line configuration."""
        if not self.stop_line:
            return False

        p1 = self.stop_line.get('p1', {})
        p2 = self.stop_line.get('p2', {})

        return all([
            p1.get('x') is not None,
            p1.get('y') is not None,
            p2.get('x') is not None,
            p2.get('y') is not None
        ])

    def crossed_line(
        self,
        prev_pos: Tuple[float, float],
        curr_pos: Tuple[float, float]
    ) -> bool:
        """
        Check if movement crossed the stop line.

        Args:
            prev_pos: Previous position (x, y)
            curr_pos: Current position (x, y)

        Returns:
            True if crossed the line
        """
        if not self.enabled:
            return False

        p1 = self.stop_line.get('p1', {})
        p2 = self.stop_line.get('p2', {})

        line_p1 = (p1['x'], p1['y'])
        line_p2 = (p2['x'], p2['y'])

        # Check if positions are on different sides of line
        side_prev = self._point_side(prev_pos, line_p1, line_p2)
        side_curr = self._point_side(curr_pos, line_p1, line_p2)

        # Different signs = crossed the line
        return side_prev * side_curr < 0

    def _point_side(
        self,
        point: Tuple[float, float],
        line_p1: Tuple[float, float],
        line_p2: Tuple[float, float]
    ) -> float:
        """Determine which side of line the point is on."""
        return (
            (line_p2[0] - line_p1[0]) * (point[1] - line_p1[1]) -
            (line_p2[1] - line_p1[1]) * (point[0] - line_p1[0])
        )


class CongestionEstimator:
    """
    Estimate traffic congestion based on vehicle count.
    """

    def __init__(
        self,
        low_threshold: int = 10,
        high_threshold: int = 25,
        window_seconds: int = 60
    ):
        """
        Initialize congestion estimator.

        Args:
            low_threshold: Vehicles/min for LOW level
            high_threshold: Vehicles/min for HIGH level
            window_seconds: Time window for counting
        """
        self.low_threshold = low_threshold
        self.high_threshold = high_threshold
        self.window_seconds = window_seconds
        self._vehicle_times: Dict[str, List[datetime]] = {}

    def add_vehicle(self, camera_id: str, track_id: str):
        """Record a vehicle detection."""
        if camera_id not in self._vehicle_times:
            self._vehicle_times[camera_id] = []

        self._vehicle_times[camera_id].append(datetime.utcnow())
        self._cleanup(camera_id)

    def get_level(self, camera_id: str) -> Tuple[str, int]:
        """
        Get current congestion level for a camera.

        Returns:
            Tuple of (level: LOW/MEDIUM/HIGH, vehicle_count)
        """
        self._cleanup(camera_id)
        count = len(self._vehicle_times.get(camera_id, []))

        if count >= self.high_threshold:
            level = "HIGH"
        elif count >= self.low_threshold:
            level = "MEDIUM"
        else:
            level = "LOW"

        return level, count

    def _cleanup(self, camera_id: str):
        """Remove old vehicle entries."""
        if camera_id not in self._vehicle_times:
            return

        cutoff = datetime.utcnow() - timedelta(seconds=self.window_seconds)
        self._vehicle_times[camera_id] = [
            t for t in self._vehicle_times[camera_id] if t > cutoff
        ]
