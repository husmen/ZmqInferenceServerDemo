"""Image fetcher for downloading images from URLs"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

import cv2
import httpx
import numpy as np

LOGGER = logging.getLogger(__name__)


class ImageFetcher:
    """Async image fetcher from URLs"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.timeout = config.get("image_download", {}).get("timeout_seconds", 10)
        self.max_file_size = config.get("image_download", {}).get("max_file_size_mb", 10) * 1024 * 1024
        self.allowed_formats = config.get("image_download", {}).get("allowed_formats", ["jpg", "jpeg", "png"])
        self.max_concurrent = config.get("image_download", {}).get("max_concurrent_downloads", 5)
        self.semaphore = asyncio.Semaphore(self.max_concurrent)

    async def fetch_image(self, url: str) -> Optional[np.ndarray]:
        """Fetch a single image from URL"""
        async with self.semaphore:
            try:
                LOGGER.info("Fetching image from %s", url)

                async with httpx.AsyncClient() as client:
                    response = await client.get(
                        url,
                        timeout=self.timeout,
                        follow_redirects=True
                    )
                    response.raise_for_status()

                    # Check file size
                    content = response.content
                    if len(content) > self.max_file_size:
                        LOGGER.error("Image too large: %d bytes (max: %d)", len(content), self.max_file_size)
                        return None

                    # Decode image using OpenCV
                    image_array = np.frombuffer(content, np.uint8)
                    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

                    if image is None:
                        LOGGER.error("Failed to decode image from %s", url)
                        return None

                    LOGGER.info("Successfully fetched image from %s (shape: %s)", url, image.shape)
                    return image

            except httpx.TimeoutException:
                LOGGER.error("Timeout fetching image from %s", url)
                return None
            except httpx.HTTPStatusError as exc:
                LOGGER.error("HTTP error fetching image from %s: %s", url, exc)
                return None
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
