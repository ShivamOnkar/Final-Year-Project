"""
Helmet Detection Model Training Script

Train a YOLOv8 model on helmet/no-helmet detection data.

SETUP:
1. Get a helmet dataset from Roboflow:
   - Search "helmet detection" on https://universe.roboflow.com
   - Recommended: "Safety Helmet Detection" or "Helmet Detection" datasets
   - Export in YOLOv8 format → download to ai-services/datasets/helmet/

   The dataset folder should look like:
   datasets/helmet/
   ├── data.yaml          (class names + paths)
   ├── train/
   │   ├── images/
   │   └── labels/
   ├── valid/
   │   ├── images/
   │   └── labels/
   └── test/  (optional)

2. Run this script:
   cd ai-services
   python train_helmet_model.py

3. The trained model will be saved to models/helmet_detector.pt
"""

from ultralytics import YOLO
import os

# ── Configuration ──
DATASET_YAML = "datasets/helmet/data.yaml"
BASE_MODEL = "yolo11s.pt"       # YOLO11 small — much better accuracy than YOLOv8 nano
OUTPUT_DIR = "models"
EPOCHS = 100                     # More epochs = better accuracy (early stopping will kick in)
IMAGE_SIZE = 640                 # Match inference resolution
BATCH_SIZE = 16                  # Lower if you run out of GPU memory
PATIENCE = 15                    # Early stopping patience

def main():
    if not os.path.exists(DATASET_YAML):
        print(f"ERROR: Dataset not found at {DATASET_YAML}")
        print("Download a helmet detection dataset from Roboflow Universe:")
        print("  https://universe.roboflow.com/search?q=helmet+detection")
        print("Export in 'YOLOv8' format and extract to datasets/helmet/")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Load base model (pretrained on COCO for transfer learning)
    model = YOLO(BASE_MODEL)

    # Train on helmet dataset
    results = model.train(
        data=DATASET_YAML,
        epochs=EPOCHS,
        imgsz=IMAGE_SIZE,
        batch=BATCH_SIZE,
        patience=PATIENCE,
        save=True,
        project=OUTPUT_DIR,
        name="helmet_training",
        # Augmentation for better generalization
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

    # Copy best model to expected path
    best_model_path = os.path.join(OUTPUT_DIR, "helmet_training", "weights", "best.pt")
    target_path = os.path.join(OUTPUT_DIR, "helmet_detector.pt")

    if os.path.exists(best_model_path):
        import shutil
        shutil.copy2(best_model_path, target_path)
        print(f"\nModel saved to: {target_path}")

        # Validate
        trained = YOLO(target_path)
        print(f"Classes: {trained.names}")
        metrics = trained.val(data=DATASET_YAML)
        print(f"mAP50: {metrics.box.map50:.4f}")
        print(f"mAP50-95: {metrics.box.map:.4f}")
    else:
        print(f"ERROR: Best model not found at {best_model_path}")


if __name__ == "__main__":
    main()
