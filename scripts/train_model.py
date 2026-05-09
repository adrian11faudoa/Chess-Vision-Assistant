"""
YOLOv8 Chess Piece Model Training Script
=========================================
Trains a YOLOv8-cls classification model on chess piece images.

Dataset structure expected (classification task):
  data/
    train/
      wK/  wQ/  wR/  wB/  wN/  wP/
      bK/  bQ/  bR/  bB/  bN/  bP/
      empty/
    val/
      (same structure)

Recommended datasets:
  - Roboflow "Chess Pieces" dataset (detection → convert to classification)
  - Custom OTB photos for real-board generalisation

Usage:
  python scripts/train_model.py --epochs 100 --batch 64 --device cuda
"""
import argparse
from pathlib import Path
from ultralytics import YOLO


def train(args):
    # Start from a pretrained YOLOv8n-cls checkpoint for transfer learning
    model = YOLO("yolov8n-cls.pt")

    results = model.train(
        data=args.data_dir,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=args.project,
        name=args.name,
        patience=20,
        lr0=0.01,
        lrf=0.01,
        momentum=0.937,
        weight_decay=0.0005,
        warmup_epochs=3,
        augment=True,
        hsv_h=0.015,
        hsv_s=0.7,
        hsv_v=0.4,
        degrees=5.0,
        translate=0.1,
        scale=0.2,
        fliplr=0.5,
        flipud=0.0,   # boards don't flip vertically
        mosaic=0.0,   # not useful for piece images
        copy_paste=0.0,
        workers=args.workers,
        save=True,
        save_period=10,
        cache=args.cache,
        plots=True,
        verbose=True,
    )

    # Export best model to the models directory
    best = Path(results.save_dir) / "weights" / "best.pt"
    dest = Path("backend/models/chess_yolov8.pt")
    dest.parent.mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copy(best, dest)
    print(f"\n✅ Model saved to {dest}")
    print(f"   Top-1 accuracy: {results.results_dict.get('metrics/accuracy_top1', 'N/A'):.3f}")


def main():
    parser = argparse.ArgumentParser(description="Train YOLOv8 chess piece classifier")
    parser.add_argument("--data-dir", default="data/chess_pieces", help="Dataset root with train/val dirs")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--imgsz", type=int, default=64)
    parser.add_argument("--device", default="auto", help="cpu | cuda | mps | 0 | 0,1")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--project", default="runs/chess")
    parser.add_argument("--name", default="piece_classifier")
    parser.add_argument("--cache", action="store_true", help="Cache images in RAM for speed")
    args = parser.parse_args()
    train(args)


if __name__ == "__main__":
    main()
