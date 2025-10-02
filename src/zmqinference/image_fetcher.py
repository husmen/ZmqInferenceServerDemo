"""Image fetcher for downloading images from URLs"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

import numpy as np

LOGGER = logging.getLogger(__name__)


class ImageFetcher:
    """Async image fetcher from URLs"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.timeout = config.get("image_download", {}).get("timeout_seconds", 10)
        self.max_file_size = config.get("image_download", {}).get("max_file_size_mb", 10) * 1024 * 1024
        self.allowed_formats = config.get("image_download", {}).get("allowed_formats", ["jpg", "jpeg", "png"])

    async def fetch_image(self, url: str) -> Optional[np.ndarray]:
        """Fetch a single image from URL"""
        try:
            LOGGER.info("Fetching image from %s", url)

            # Simulate image download and conversion
            await asyncio.sleep(0.1)

            # Mock image data (3x3 RGB image)
            mock_image = np.zeros((3, 3, 3), dtype=np.uint8)
            mock_image[1, 1] = [255, 0, 0]  # Red pixel in center

            return mock_image

        except Exception as exc:
            LOGGER.error("Failed to fetch image from %s: %s", url, exc)
            return None

    async def fetch_images_batch(self, urls: List[str]) -> List[Optional[np.ndarray]]:
        """Fetch multiple images concurrently"""
        tasks = [self.fetch_image(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Convert exceptions to None
        processed_results: list[np.ndarray | None] = []
        for result in results:
            if isinstance(result, Exception):
                LOGGER.error("Error fetching image: %s", result)
                processed_results.append(None)
            else:
                processed_results.append(result)

        return processed_results
