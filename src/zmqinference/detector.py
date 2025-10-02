"""Object detection using ONNX Runtime"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import List, Optional

import cv2
import numpy as np
import onnxruntime as ort

LOGGER = logging.getLogger(__name__)


@dataclass
class Detection:
    """Represents a single object detection"""

    class_id: int
    class_name: str
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2]


class ObjectDetector:
    """ONNX-based object detector (YOLOv8)"""

    # COCO class names (YOLOv8 trained on COCO dataset)
    COCO_CLASSES = [
        "person",
        "bicycle",
        "car",
        "motorcycle",
        "airplane",
        "bus",
        "train",
        "truck",
        "boat",
        "traffic light",
        "fire hydrant",
        "stop sign",
        "parking meter",
        "bench",
        "bird",
        "cat",
        "dog",
        "horse",
        "sheep",
        "cow",
        "elephant",
        "bear",
        "zebra",
        "giraffe",
        "backpack",
        "umbrella",
        "handbag",
        "tie",
        "suitcase",
        "frisbee",
        "skis",
        "snowboard",
        "sports ball",
        "kite",
        "baseball bat",
        "baseball glove",
        "skateboard",
        "surfboard",
        "tennis racket",
        "bottle",
        "wine glass",
        "cup",
        "fork",
        "knife",
        "spoon",
        "bowl",
        "banana",
        "apple",
        "sandwich",
        "orange",
        "broccoli",
        "carrot",
        "hot dog",
        "pizza",
        "donut",
        "cake",
        "chair",
        "couch",
        "potted plant",
        "bed",
        "dining table",
        "toilet",
        "tv",
        "laptop",
        "mouse",
        "remote",
        "keyboard",
        "cell phone",
        "microwave",
        "oven",
        "toaster",
        "sink",
        "refrigerator",
        "book",
        "clock",
        "vase",
        "scissors",
        "teddy bear",
        "hair drier",
        "toothbrush",
    ]

    def __init__(self):
        self.session: Optional[ort.InferenceSession] = None
        self.input_name: Optional[str] = None
        self.input_size: tuple[int, int] = (640, 640)
        self.confidence_threshold: float = 0.5
        self.iou_threshold: float = 0.45

    async def load_model(
        self,
        model_path: str,
        device: str = "cpu",
        confidence_threshold: float = 0.5,
        iou_threshold: float = 0.45,
        input_size: Optional[List[int]] = None,
    ) -> None:
        """Load ONNX model"""

        def _load():
            providers = ["CPUExecutionProvider"]
            if device == "cuda":
                providers.insert(0, "CUDAExecutionProvider")

            session = ort.InferenceSession(model_path, providers=providers)
            return session

        # Run in thread pool to avoid blocking
        self.session = await asyncio.to_thread(_load)
        self.input_name = self.session.get_inputs()[0].name
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold

        if input_size:
            self.input_size = tuple(input_size)

        LOGGER.info("Model loaded: %s", model_path)
        LOGGER.info("Input name: %s", self.input_name)
        LOGGER.info("Input size: %s", self.input_size)
        LOGGER.info("Providers: %s", self.session.get_providers())

    def _preprocess(self, image: np.ndarray) -> tuple[np.ndarray, tuple[int, int]]:
        """Preprocess image for YOLOv8"""
        original_shape = image.shape[:2]

        # Resize with padding
        resized = cv2.resize(image, self.input_size)

        # Convert BGR to RGB
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

        # Normalize to [0, 1] and transpose to CHW
        normalized = rgb.astype(np.float32) / 255.0
        transposed = np.transpose(normalized, (2, 0, 1))

        # Add batch dimension
        batched = np.expand_dims(transposed, axis=0)

        return batched, original_shape

    def _nms(self, boxes: np.ndarray, scores: np.ndarray, iou_threshold: float) -> List[int]:
        """Non-Maximum Suppression"""
        x1 = boxes[:, 0]
        y1 = boxes[:, 1]
        x2 = boxes[:, 2]
        y2 = boxes[:, 3]

        areas = (x2 - x1) * (y2 - y1)
        order = scores.argsort()[::-1]

        keep = []
        while order.size > 0:
            i = order[0]
            keep.append(i)

            xx1 = np.maximum(x1[i], x1[order[1:]])
            yy1 = np.maximum(y1[i], y1[order[1:]])
            xx2 = np.minimum(x2[i], x2[order[1:]])
            yy2 = np.minimum(y2[i], y2[order[1:]])

            w = np.maximum(0.0, xx2 - xx1)
            h = np.maximum(0.0, yy2 - yy1)
            inter = w * h

            iou = inter / (areas[i] + areas[order[1:]] - inter)

            inds = np.where(iou <= iou_threshold)[0]
            order = order[inds + 1]

        return keep

    def _postprocess(self, outputs: np.ndarray, original_shape: tuple[int, int]) -> List[Detection]:
        """Postprocess YOLOv8 outputs"""
        # YOLOv8 output format: [batch, 84, 8400] for COCO
        # First 4 are box coords (cx, cy, w, h), rest are class scores
        predictions = outputs[0]

        # Transpose to [8400, 84]
        predictions = predictions.transpose(1, 0)

        # Extract boxes and scores
        boxes = predictions[:, :4]
        scores = predictions[:, 4:]

        # Get class IDs and confidences
        class_ids = np.argmax(scores, axis=1)
        confidences = np.max(scores, axis=1)

        # Filter by confidence
        mask = confidences > self.confidence_threshold
        boxes = boxes[mask]
        confidences = confidences[mask]
        class_ids = class_ids[mask]

        if len(boxes) == 0:
            return []

        # Convert from (cx, cy, w, h) to (x1, y1, x2, y2)
        x1 = boxes[:, 0] - boxes[:, 2] / 2
        y1 = boxes[:, 1] - boxes[:, 3] / 2
        x2 = boxes[:, 0] + boxes[:, 2] / 2
        y2 = boxes[:, 1] + boxes[:, 3] / 2
        boxes_xyxy = np.stack([x1, y1, x2, y2], axis=1)

        # Scale boxes to original image size
        scale_x = original_shape[1] / self.input_size[0]
        scale_y = original_shape[0] / self.input_size[1]
        boxes_xyxy[:, [0, 2]] *= scale_x
        boxes_xyxy[:, [1, 3]] *= scale_y

        # Apply NMS
        keep_indices = self._nms(boxes_xyxy, confidences, self.iou_threshold)

        # Build detections
        detections = []
        for idx in keep_indices:
            class_id = int(class_ids[idx])
            detections.append(
                Detection(
                    class_id=class_id,
                    class_name=(
                        self.COCO_CLASSES[class_id] if class_id < len(self.COCO_CLASSES) else f"class_{class_id}"
                    ),
                    confidence=float(confidences[idx]),
                    bbox=boxes_xyxy[idx].tolist(),
                )
            )

        return detections

    async def detect(self, image: np.ndarray) -> List[Detection]:
        """Run detection on single image"""
        if self.session is None:
            raise RuntimeError("Model not loaded")

        def _infer():
            # Preprocess
            input_tensor, original_shape = self._preprocess(image)

            # Run inference
            outputs = self.session.run(None, {self.input_name: input_tensor})

            # Postprocess
            return self._postprocess(outputs[0], original_shape)

        return await asyncio.to_thread(_infer)

    async def detect_batch(self, images: List[np.ndarray]) -> List[List[Detection]]:
        """Run detection on batch of images"""
        # For simplicity, process sequentially (can optimize with batching later)
        results = []
        for image in images:
            if image is not None:
                detections = await self.detect(image)
                results.append(detections)
            else:
                results.append([])
        return results
