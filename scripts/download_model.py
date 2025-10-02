#!/usr/bin/env python3
"""Download and export YOLOv8 to ONNX format"""

import shutil
from pathlib import Path

from ultralytics import YOLO


def export_yolov8_to_onnx():
    """Download YOLOv8n and export to ONNX"""
    model_dir = Path("models")
    model_dir.mkdir(exist_ok=True)

    print("Downloading YOLOv8 nano model...")
    # Download YOLOv8 nano (smallest, fastest)
    model = YOLO("yolov8n.pt")

    print("Exporting to ONNX format...")
    # Export to ONNX
    onnx_path = model.export(format="onnx", dynamic=True, simplify=True, opset=12)  # Dynamic batch size

    print(f"Model exported to: {onnx_path}")

    # Copy to models directory
    dest = model_dir / "yolov8n.onnx"
    if Path(onnx_path).exists():
        shutil.copy(onnx_path, dest)
        print(f"Model copied to: {dest}")
        print("\nModel download complete! Update config.toml to use:")
        print(f'  model_path = "{dest}"')
    else:
        print(f"Error: Could not find exported model at {onnx_path}")


if __name__ == "__main__":
    export_yolov8_to_onnx()
