"""Object detection model wrapper"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np

LOGGER = logging.getLogger(__name__)


@dataclass
class Detection:
    """Represents a single object detection"""

    class_name: str
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2]


class ObjectDetector:
    """Wrapper for object detection/classification models"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.model = None
        self.class_names: list[str] = []

    async def load_model(self) -> None:
        """Load the detection model"""
        model_config = self.config.get("model", {})
        model_path = model_config.get("model_path", "")
        device = model_config.get("device", "cpu")

        LOGGER.info(f"Loading model from {model_path} on {device}")

        # Simulate model loading for now (replace with actual model loading)
        await asyncio.sleep(0.1)

        # Mock class names for demonstration
        self.class_names = ["person", "car", "dog", "cat", "bicycle"]

        LOGGER.info("Model loaded successfully")

    async def detect(self, image: np.ndarray) -> List[Detection]:
        """Run detection on a single image"""
        # Simulate inference
        await asyncio.sleep(0.05)

        # Mock detection results
        detections = [
            Detection(class_name="person", confidence=0.95, bbox=[100, 100, 200, 300]),
            Detection(class_name="car", confidence=0.87, bbox=[300, 150, 500, 350]),
        ]

        return detections

    async def detect_batch(self, images: List[np.ndarray]) -> List[List[Detection]]:
        """Run detection on a batch of images"""
        results = []
        for image in images:
            detections = await self.detect(image)
            results.append(detections)
        return results
