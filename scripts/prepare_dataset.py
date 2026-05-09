"""
Dataset preparation: takes a YOLO-detection-format chess piece dataset
and converts it into a classification dataset (one folder per class).

Also extracts individual square images from annotated whole-board images
to augment the training set.

Usage:
  python scripts/prepare_dataset.py \
    --src data/raw/chess_detection \
    --dst data/chess_pieces \
    --board-size 800 \
    --augment
"""
import argparse
import random
import shutil
from pathlib import Path

import cv2
import numpy as np

CLASSES = [
    "empty",
    "wK", "wQ", "wR", "wB", "wN", "wP",
    "bK", "bQ", "bR", "bB", "bN", "bP",
]

YOLO_CLASS_MAP = {
    0: "bB", 1: "bK", 2: "bN", 3: "bP", 4: "bQ", 5: "bR",
    6: "wB", 7: "wK", 8: "wN", 9: "wP", 10: "wQ", 11: "wR",
}  # adjust to match your dataset's label order


def prepare_from_detection_dataset(src: Path, dst: Path, board_size: int = 800):
    """
    Convert a YOLO-det dataset (images + .txt annotations) to
    classification folder structure.
    """
    dst.mkdir(parents=True, exist_ok=True)
    for split in ("train", "val"):
        img_dir = src / split / "images"
        lbl_dir = src / split / "labels"
        if not img_dir.exists():
            continue

        for cls in CLASSES:
            (dst / split / cls).mkdir(parents=True, exist_ok=True)

        for img_path in sorted(img_dir.glob("*.jpg")) + sorted(img_dir.glob("*.png")):
            lbl_path = lbl_dir / (img_path.stem + ".txt")
            if not lbl_path.exists():
                continue

            img = cv2.imread(str(img_path))
            if img is None:
                continue
            h, w = img.shape[:2]

            with open(lbl_path) as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) < 5:
                        continue
                    cls_idx, cx, cy, bw, bh = int(parts[0]), *map(float, parts[1:5])
                    piece = YOLO_CLASS_MAP.get(cls_idx, "empty")

                    # Convert to pixel coords
                    x1 = max(0, int((cx - bw / 2) * w))
                    y1 = max(0, int((cy - bh / 2) * h))
                    x2 = min(w, int((cx + bw / 2) * w))
                    y2 = min(h, int((cy + bh / 2) * h))

                    crop = img[y1:y2, x1:x2]
                    if crop.size == 0:
                        continue

                    crop = cv2.resize(crop, (64, 64))
                    out_path = dst / split / piece / f"{img_path.stem}_{x1}_{y1}.jpg"
                    cv2.imwrite(str(out_path), crop)

        print(f"✅ {split}: processed {len(list(img_dir.glob('*')))} images")


def augment_dataset(dataset_dir: Path):
    """
    Apply augmentation to minority classes (e.g., kings, queens) to balance.
    """
    for split in ("train",):
        for cls_dir in (dataset_dir / split).iterdir():
            if not cls_dir.is_dir():
                continue
            images = list(cls_dir.glob("*.jpg"))
            if len(images) >= 500:
                continue
            needed = 500 - len(images)
            print(f"  Augmenting {cls_dir.name}: {len(images)} → 500")
            for i in range(needed):
                src = random.choice(images)
                img = cv2.imread(str(src))
                aug = _random_augment(img)
                cv2.imwrite(str(cls_dir / f"aug_{i:04d}.jpg"), aug)


def _random_augment(img: np.ndarray) -> np.ndarray:
    # Random brightness
    factor = random.uniform(0.7, 1.3)
    img = np.clip(img.astype(np.float32) * factor, 0, 255).astype(np.uint8)

    # Random rotation ±15°
    angle = random.uniform(-15, 15)
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
    img = cv2.warpAffine(img, M, (w, h))

    # Random horizontal flip (pieces are mirror-symmetric enough)
    if random.random() > 0.5:
        img = cv2.flip(img, 1)

    # Random noise
    noise = np.random.normal(0, 5, img.shape).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    return img


def print_class_distribution(dataset_dir: Path):
    print("\n📊 Class distribution:")
    for split in ("train", "val"):
        print(f"\n  {split}:")
        total = 0
        for cls in CLASSES:
            cls_dir = dataset_dir / split / cls
            count = len(list(cls_dir.glob("*.jpg"))) if cls_dir.exists() else 0
            total += count
            bar = "█" * (count // 20)
            print(f"    {cls:6s}: {count:5d}  {bar}")
        print(f"    TOTAL: {total}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", required=True, help="Source YOLO detection dataset")
    parser.add_argument("--dst", required=True, help="Output classification dataset")
    parser.add_argument("--board-size", type=int, default=800)
    parser.add_argument("--augment", action="store_true")
    args = parser.parse_args()

    src, dst = Path(args.src), Path(args.dst)
    print(f"🔧 Preparing dataset: {src} → {dst}")
    prepare_from_detection_dataset(src, dst, args.board_size)

    if args.augment:
        print("\n🔄 Augmenting minority classes...")
        augment_dataset(dst)

    print_class_distribution(dst)


if __name__ == "__main__":
    main()
