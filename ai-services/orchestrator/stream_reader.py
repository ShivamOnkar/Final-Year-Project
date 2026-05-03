"""
Stream Reader Module
Handles video input from various sources (MP4, webcam, RTSP).
"""

import cv2
import time
import uuid
from datetime import datetime
from typing import Generator, Dict, Any, Optional
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.config import FRAME_SAMPLE_FPS, FRAME_RESIZE_WIDTH
from common.utils import resize_frame


class StreamReader:
    """
    Video stream reader with frame sampling.

    Supports:
    - MP4 files
    - Webcam (by index)
    - RTSP streams
    """

    def __init__(self, source: str, camera_id: str, sample_fps: int = FRAME_SAMPLE_FPS, loop: bool = True):
        """
        Initialize stream reader.

        Args:
            source: Video file path, RTSP URL, or webcam index (as string)
            camera_id: Unique identifier for this camera
            sample_fps: Target frames per second to sample
            loop: Whether to loop video files (default True for live monitoring, False for batch processing)
        """
        self.camera_id = camera_id
        self.sample_fps = sample_fps
        self.frame_interval = 1.0 / sample_fps
        self.loop = loop

        # Handle different source types
        if source.isdigit():
            self.source = int(source)  # Webcam index
            self.source_type = "WEBCAM"
        elif source.startswith("rtsp://"):
            self.source = source
            self.source_type = "RTSP"
        else:
            self.source = source  # File path
            self.source_type = "MP4"

        self.cap = None
        self.last_frame_time = 0
        self.frame_count = 0
        self.fps = 30
        self.width = 0
        self.height = 0
        self.frame_skip = 1  # How many frames to skip between samples

    def open(self) -> bool:
        """Open the video source."""
        self.cap = cv2.VideoCapture(self.source)

        if not self.cap.isOpened():
            print(f"Failed to open source: {self.source}")
            return False

        # Get source properties
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        # Calculate frame skip for video file batch processing
        # For example: 30fps video sampled at 3fps -> skip every 10 frames
        if self.source_type == "MP4" and not self.loop:
            self.frame_skip = max(1, int(self.fps / self.sample_fps))
            total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
            estimated_samples = total_frames // self.frame_skip
            print(f"Opened {self.source_type} source: {self.source}")
            print(f"Resolution: {self.width}x{self.height} @ {self.fps:.1f} fps")
            print(f"Total frames: {total_frames}, sampling every {self.frame_skip} frames")
            print(f"Estimated frames to process: ~{estimated_samples}")
        else:
            print(f"Opened {self.source_type} source: {self.source}")
            print(f"Resolution: {self.width}x{self.height} @ {self.fps:.1f} fps")
            print(f"Sampling at: {self.sample_fps} fps (real-time)")

        return True

    def close(self):
        """Release the video source."""
        if self.cap:
            self.cap.release()
            self.cap = None
            print(f"Closed source: {self.source}")

    def read_frames(self) -> Generator[Dict[str, Any], None, None]:
        """
        Generator that yields sampled frames.

        Yields:
            Dict containing:
                - frameId: UUID for this frame
                - cameraId: Camera identifier
                - timestamp: ISO timestamp
                - frame: numpy array (BGR, resized)
                - originalFrame: numpy array (BGR, original size)
        """
        if not self.cap or not self.cap.isOpened():
            if not self.open():
                return

        # Track raw frame number for frame-based sampling
        raw_frame_number = 0

        while True:
            # For batch video processing (MP4, non-loop), use frame-based sampling
            if self.source_type == "MP4" and not self.loop:
                # Skip frames based on frame_skip value
                ret, frame = self.cap.read()
                raw_frame_number += 1

                if not ret:
                    print("End of video, processing complete.")
                    break

                # Only process every Nth frame
                if raw_frame_number % self.frame_skip != 0:
                    continue
            else:
                # For real-time sources (webcam, RTSP, looping video), use time-based sampling
                current_time = time.time()

                # Check if enough time has passed for next sample
                if current_time - self.last_frame_time < self.frame_interval:
                    # Skip frames until interval reached
                    self.cap.grab()
                    continue

                ret, frame = self.cap.read()

            if not ret:
                # End of video or error (only reached for real-time mode)
                if self.source_type == "MP4":
                    if self.loop:
                        # For video files in loop mode, restart from beginning
                        print("End of video, looping...")
                        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    else:
                        # Non-loop mode: exit when video ends
                        print("End of video, processing complete.")
                        break
                else:
                    # For streams, try to reconnect
                    print("Stream error, attempting reconnect...")
                    time.sleep(1)
                    self.close()
                    if not self.open():
                        break
                    continue

            # Update last_frame_time for real-time mode
            if self.source_type != "MP4" or self.loop:
                self.last_frame_time = current_time

            self.frame_count += 1

            # Resize frame for processing
            resized = resize_frame(frame, FRAME_RESIZE_WIDTH)

            yield {
                'frameId': str(uuid.uuid4()),
                'cameraId': self.camera_id,
                'timestamp': datetime.utcnow().isoformat() + 'Z',
                'frame': resized,
                'originalFrame': frame,
                'frameNumber': self.frame_count
            }

    def get_frame_count(self) -> int:
        """Get total frame count for video files."""
        if self.cap and self.source_type == "MP4":
            return int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        return -1

    def get_current_position(self) -> float:
        """Get current position in seconds for video files."""
        if self.cap and self.source_type == "MP4":
            return self.cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        return -1

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def test_stream_reader():
    """Test function for stream reader."""
    import argparse

    parser = argparse.ArgumentParser(description='Test Stream Reader')
    parser.add_argument('--source', required=True, help='Video source')
    parser.add_argument('--camera-id', default='TEST01', help='Camera ID')
    parser.add_argument('--fps', type=int, default=3, help='Sample FPS')
    args = parser.parse_args()

    print(f"Testing stream reader with source: {args.source}")

    with StreamReader(args.source, args.camera_id, args.fps) as reader:
        for i, frame_data in enumerate(reader.read_frames()):
            print(f"Frame {i}: {frame_data['frameId'][:8]}... "
                  f"Size: {frame_data['frame'].shape}")

            # Show frame (press 'q' to quit)
            cv2.imshow('Stream', frame_data['frame'])
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

            if i >= 100:  # Limit for testing
                break

    cv2.destroyAllWindows()


if __name__ == "__main__":
    test_stream_reader()
