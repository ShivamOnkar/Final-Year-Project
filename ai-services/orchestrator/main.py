"""
Orchestrator CLI Entry Point
Main entry point for running the AI detection pipeline.
"""

import argparse
import signal
import sys
import os
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import modules - handle both package and direct execution
try:
    from orchestrator.stream_reader import StreamReader
    from orchestrator.orchestrator import Orchestrator
except ImportError:
    from stream_reader import StreamReader
    from orchestrator import Orchestrator

from common.config import FRAME_SAMPLE_FPS

# Global flag for graceful shutdown
running = True


def signal_handler(sig, frame):
    """Handle shutdown signals."""
    global running
    print("\n⚠ Shutdown signal received...")
    running = False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Traffic Violation Detection Orchestrator',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process video file
  python main.py --source demo.mp4 --camera-id CAM01

  # Use webcam
  python main.py --source 0 --camera-id CAM01

  # RTSP stream
  python main.py --source rtsp://192.168.1.100:554/stream --camera-id CAM01
        """
    )

    parser.add_argument(
        '--source',
        required=True,
        help='Video source (file path, webcam index, or RTSP URL)'
    )
    parser.add_argument(
        '--camera-id',
        required=True,
        help='Camera identifier (e.g., CAM01)'
    )
    parser.add_argument(
        '--fps',
        type=int,
        default=FRAME_SAMPLE_FPS,
        help=f'Frame sample rate (default: {FRAME_SAMPLE_FPS})'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Run detection without sending to backend'
    )
    parser.add_argument(
        '--show',
        action='store_true',
        help='Display processed frames (requires GUI)'
    )
    parser.add_argument(
        '--no-loop',
        action='store_true',
        help='Exit when video ends instead of looping (for batch processing)'
    )
    parser.add_argument(
        '--direct',
        action='store_true',
        default=True,
        help='Use direct in-process inference (default, fastest)'
    )
    parser.add_argument(
        '--http',
        action='store_true',
        help='Use HTTP microservice mode instead of direct inference'
    )

    args = parser.parse_args()

    # Setup signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    print("=" * 60)
    print("Traffic Violation Detection Orchestrator")
    print("=" * 60)
    print(f"Camera ID:    {args.camera_id}")
    print(f"Source:       {args.source}")
    print(f"Sample FPS:   {args.fps}")
    direct_mode = not args.http
    print(f"Dry Run:      {args.dry_run}")
    print(f"Loop Mode:    {not args.no_loop}")
    print(f"Inference:    {'Direct (in-process)' if direct_mode else 'HTTP (microservices)'}")
    print("=" * 60)
    print()

    # Initialize orchestrator with camera ID to fetch config
    orchestrator = Orchestrator(camera_id=args.camera_id, direct_mode=direct_mode)

    # Process frames
    frame_count = 0
    violation_count = 0
    start_time = time.time()

    try:
        with StreamReader(args.source, args.camera_id, args.fps, loop=not args.no_loop) as reader:
            print("Starting frame processing...")
            print("Press Ctrl+C to stop\n")

            for frame_data in reader.read_frames():
                if not running:
                    break

                frame_count += 1

                # Process frame
                violations = orchestrator.process_frame(frame_data)

                # Send violations to backend (unless dry run)
                for violation in violations:
                    violation_count += 1
                    if not args.dry_run:
                        orchestrator.send_to_backend(violation)
                    else:
                        print(f"[DRY RUN] Would send: {violation.violationType} "
                              f"from {violation.cameraId}")

                # Show frame if requested
                if args.show:
                    import cv2
                    cv2.imshow('Orchestrator', frame_data['frame'])
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break

                # Status update every 100 frames
                if frame_count % 100 == 0:
                    elapsed = time.time() - start_time
                    fps_actual = frame_count / elapsed if elapsed > 0 else 0
                    print(f"Progress: {frame_count} frames, "
                          f"{violation_count} violations, "
                          f"{fps_actual:.1f} fps")

    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Cleanup
        orchestrator.close()

        if args.show:
            import cv2
            cv2.destroyAllWindows()

        # Final statistics
        elapsed = time.time() - start_time
        print("\n" + "=" * 60)
        print("Processing Complete")
        print("=" * 60)
        print(f"Total Frames:     {frame_count}")
        print(f"Total Violations: {violation_count}")
        print(f"Total Time:       {elapsed:.1f}s")
        print(f"Avg FPS:          {frame_count / elapsed:.1f}" if elapsed > 0 else "N/A")
        print("=" * 60)


if __name__ == "__main__":
    main()
