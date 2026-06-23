#!/usr/bin/env bash
# Download a pre-trained chess piece YOLOv8 model from Roboflow Universe
# or use your own trained model from scripts/train_model.py
set -e

DEST="./backend/models/chess_yolov8.pt"
mkdir -p ./backend/models

if [ -f "$DEST" ]; then
  echo "Model already exists at $DEST"
  exit 0
fi

echo "⚠️  No pre-trained model is bundled."
echo ""
echo "Options:"
echo "  1. Train your own model:"
echo "     python scripts/prepare_dataset.py --src data/raw --dst data/chess_pieces"
echo "     python scripts/train_model.py --epochs 100 --device cuda"
echo ""
echo "  2. Download from Roboflow (requires free account + API key):"
echo "     pip install roboflow"
echo "     python -c \""
echo "     from roboflow import Roboflow"
echo "     rf = Roboflow(api_key='YOUR_KEY')"
echo "     project = rf.workspace('roboflow-chess').project('chess-pieces-detect')"
echo "     project.version(1).download('yolov8')"
echo "     \""
echo ""
echo "  3. Use the Ultralytics pretrained as a starting point (no chess-specific weights):"
echo "     python -c \"from ultralytics import YOLO; YOLO('yolov8n-cls.pt').export()\""
echo ""
echo "Place the final .pt file at: $DEST"
