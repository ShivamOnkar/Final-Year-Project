"""
Model Setup Script
Downloads and configures all required models for the traffic violation detection system.

Usage:
    cd ai-services
    pip install roboflow
    python setup_models.py

This script:
1. Downloads YOLO11s (general object detection - person, motorcycle, vehicle)
2. Downloads a helmet detection model from Roboflow
3. Validates all models are working
"""

import os
import sys
import pathlib

def setup_general_model():
    """Download YOLO11s for general object detection."""
    from ultralytics import YOLO

    model_path = "yolo11s.pt"
    if pathlib.Path(model_path).exists():
        print(f"[OK] General model already exists: {model_path}")
        model = YOLO(model_path)
    else:
        print(f"[DOWNLOADING] YOLO11s general model...")
        model = YOLO("yolo11s.pt")  # Auto-downloads from Ultralytics hub
        print(f"[OK] Downloaded: {model_path}")

    print(f"  Classes: {len(model.names)} COCO classes")
    print(f"  Key classes: person={model.names[0]}, motorcycle={model.names[3]}")
    return True


def setup_helmet_model():
    """Download helmet detection model from Roboflow."""
    os.makedirs("models", exist_ok=True)
    target_path = "models/helmet_detector.pt"

    if pathlib.Path(target_path).exists():
        print(f"[OK] Helmet model already exists: {target_path}")
        return True

    # Try Roboflow download
    try:
        from roboflow import Roboflow

        api_key = os.getenv("ROBOFLOW_API_KEY")
        if not api_key:
            print("[INFO] No ROBOFLOW_API_KEY set. Attempting alternative download...")
            return _setup_helmet_model_alternative()

        print("[DOWNLOADING] Helmet detection model from Roboflow...")
        rf = Roboflow(api_key=api_key)

        # This dataset has: "With Helmet", "Without Helmet", "licence plate"
        project = rf.workspace("gw-khadatkar-and-sv-wasule").project(
            "helmet-and-no-helmet-rider-detection"
        )
        version = project.version(1)

        # Download dataset and train locally for best results
        dataset = version.download("yolov8")
        print(f"[OK] Dataset downloaded to: {dataset.location}")
        print(f"[INFO] Now training a YOLO11s model on this dataset...")

        _train_on_dataset(dataset.location, target_path)
        return True

    except ImportError:
        print("[WARN] roboflow package not installed. Run: pip install roboflow")
        return _setup_helmet_model_alternative()
    except Exception as e:
        print(f"[WARN] Roboflow download failed: {e}")
        return _setup_helmet_model_alternative()


def _setup_helmet_model_alternative():
    """Alternative: train helmet model from a publicly available dataset."""
    target_path = "models/helmet_detector.pt"

    print("\n" + "=" * 60)
    print("MANUAL HELMET MODEL SETUP")
    print("=" * 60)
    print("""
To get the highest accuracy helmet detection:

OPTION 1: Roboflow (Recommended)
  1. Create free account at https://roboflow.com
  2. Go to: https://universe.roboflow.com/search?q=helmet+detection
  3. Pick a dataset (recommended: "Helmet and No Helmet Rider Detection")
  4. Click "Download Dataset" → Format: "YOLOv8" → Download ZIP
  5. Extract to: ai-services/datasets/helmet/
  6. Run: python train_helmet_model.py

OPTION 2: Kaggle
  1. Search "helmet detection yolo" on kaggle.com
  2. Download dataset in YOLO format
  3. Place in ai-services/datasets/helmet/ with data.yaml
  4. Run: python train_helmet_model.py

OPTION 3: Roboflow API (automated)
  1. Get API key from https://app.roboflow.com/settings/api
  2. Run: ROBOFLOW_API_KEY=your_key python setup_models.py
""")
    print("=" * 60)
    return False


def _train_on_dataset(dataset_path: str, output_path: str):
    """Train YOLO11s on downloaded helmet dataset."""
    from ultralytics import YOLO
    import shutil

    data_yaml = os.path.join(dataset_path, "data.yaml")
    if not os.path.exists(data_yaml):
        print(f"[ERROR] data.yaml not found in {dataset_path}")
        return False

    model = YOLO("yolo11s.pt")
    results = model.train(
        data=data_yaml,
        epochs=100,
        imgsz=640,
        batch=16,
        patience=15,
        project="models",
        name="helmet_training",
        hsv_h=0.015,
        hsv_s=0.7,
        hsv_v=0.4,
        degrees=10.0,
        translate=0.1,
        scale=0.5,
        fliplr=0.5,
        mosaic=1.0,
        mixup=0.1,
    )

    best_path = os.path.join("models", "helmet_training", "weights", "best.pt")
    if os.path.exists(best_path):
        shutil.copy2(best_path, output_path)
        print(f"[OK] Helmet model trained and saved to: {output_path}")

        # Validate
        trained = YOLO(output_path)
        print(f"  Classes: {trained.names}")
        return True
    else:
        print("[ERROR] Training failed - no best.pt produced")
        return False


def validate_models():
    """Validate all models are loadable and print their classes."""
    from ultralytics import YOLO
    import numpy as np

    print("\n" + "=" * 60)
    print("MODEL VALIDATION")
    print("=" * 60)

    # Test general model
    general_path = "yolo11s.pt"
    if pathlib.Path(general_path).exists():
        model = YOLO(general_path)
        # Run inference on a blank image to verify
        dummy = np.zeros((640, 640, 3), dtype=np.uint8)
        results = model(dummy, verbose=False)
        print(f"[OK] General model ({general_path}): {len(model.names)} classes, inference OK")
    else:
        print(f"[FAIL] General model not found: {general_path}")

    # Test helmet model
    helmet_path = "models/helmet_detector.pt"
    if pathlib.Path(helmet_path).exists():
        model = YOLO(helmet_path)
        dummy = np.zeros((640, 640, 3), dtype=np.uint8)
        results = model(dummy, verbose=False)
        print(f"[OK] Helmet model ({helmet_path}): classes={model.names}, inference OK")
    else:
        print(f"[WARN] Helmet model not found: {helmet_path}")
        print("       Helmet detection will use inaccurate fallback mode.")

    print("=" * 60)


def main():
    print("=" * 60)
    print("HYBRID TRAFFIC - MODEL SETUP")
    print("=" * 60)
    print()

    # Step 1: General model
    print("[1/3] Setting up general detection model (YOLO11s)...")
    setup_general_model()
    print()

    # Step 2: Helmet model
    print("[2/3] Setting up helmet detection model...")
    setup_helmet_model()
    print()

    # Step 3: Validate
    print("[3/3] Validating models...")
    validate_models()

    print("\nSetup complete. Update your .env if needed:")
    print('  YOLO_MODEL_PATH=yolo11s.pt')
    print('  HELMET_MODEL_PATH=models/helmet_detector.pt')


if __name__ == "__main__":
    main()
