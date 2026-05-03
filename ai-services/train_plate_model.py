"""
License Plate Detection Model Training Script

Downloads a license plate dataset from Roboflow and trains YOLO11s on it.

Usage:
    cd ai-services
    python train_plate_model.py
"""

from ultralytics import YOLO
from roboflow import Roboflow
import os
import shutil

# ── Configuration ──
ROBOFLOW_API_KEY = os.getenv("ROBOFLOW_API_KEY")
BASE_MODEL = "yolo11s.pt"
OUTPUT_DIR = "models"
DATASET_DIR = "datasets/plates"
EPOCHS = 100
IMAGE_SIZE = 640
BATCH_SIZE = 16
PATIENCE = 15


def download_dataset():
    """Download license plate dataset from Roboflow."""
    if os.path.exists(os.path.join(DATASET_DIR, "data.yaml")):
        print(f"[OK] Dataset already exists at {DATASET_DIR}")
        return DATASET_DIR

    if not ROBOFLOW_API_KEY:
        print("ERROR: Set ROBOFLOW_API_KEY in your .env file")
        print("  Get yours at: https://app.roboflow.com/settings/api")
        return None

    print("[DOWNLOADING] License plate detection dataset from Roboflow...")
    rf = Roboflow(api_key=ROBOFLOW_API_KEY)

    # "Automatic Number Plate Recognition" — small, well-labeled (~1.5K images)
    project = rf.workspace("augmented-startups").project(
        "vehicle-registration-plates-trudk"
    )
    version = project.version(2)
    dataset = version.download("yolov8", location=DATASET_DIR)

    print(f"[OK] Dataset downloaded to: {dataset.location}")
    return dataset.location


def train():
    """Train YOLO11s on the plate detection dataset."""
    dataset_path = download_dataset()
    if not dataset_path:
        return

    data_yaml = os.path.join(dataset_path, "data.yaml")
    if not os.path.exists(data_yaml):
        print(f"ERROR: data.yaml not found at {data_yaml}")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print(f"\n[TRAINING] YOLO11s on license plate dataset...")
    print(f"  Epochs: {EPOCHS} (early stopping patience: {PATIENCE})")
    print(f"  Image size: {IMAGE_SIZE}")
    print(f"  Batch size: {BATCH_SIZE}")

    model = YOLO(BASE_MODEL)

    results = model.train(
        data=data_yaml,
        epochs=EPOCHS,
        imgsz=IMAGE_SIZE,
        batch=BATCH_SIZE,
        patience=PATIENCE,
        save=True,
        project=OUTPUT_DIR,
        name="plate_training",
        # Augmentation
        hsv_h=0.015,
        hsv_s=0.5,
        hsv_v=0.3,
        degrees=5.0,
        translate=0.1,
        scale=0.4,
        fliplr=0.0,       # Don't flip plates — text becomes unreadable
        mosaic=1.0,
        mixup=0.05,
    )

    # Copy best model to expected path
    best_path = os.path.join(OUTPUT_DIR, "plate_training", "weights", "best.pt")
    target_path = os.path.join(OUTPUT_DIR, "plate_detector.pt")

    if os.path.exists(best_path):
        shutil.copy2(best_path, target_path)
        print(f"\n[OK] Plate model saved to: {target_path}")

        # Validate
        trained = YOLO(target_path)
        print(f"  Classes: {trained.names}")
        metrics = trained.val(data=data_yaml)
        print(f"  mAP50: {metrics.box.map50:.4f}")
        print(f"  mAP50-95: {metrics.box.map:.4f}")
    else:
        print(f"[ERROR] Best model not found at {best_path}")


if __name__ == "__main__":
    train()
