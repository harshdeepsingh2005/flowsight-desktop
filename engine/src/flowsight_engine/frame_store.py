"""Transient in-memory frame store with strict TTL and size/dimension validation."""

from __future__ import annotations

import base64
import binascii
import time
from dataclasses import dataclass

MAX_IMAGE_BYTES = 12 * 1024 * 1024  # 12 MiB decoded cap
MAX_IMAGE_DIMENSION = 8192
MAX_STORED_FRAMES = 8


class FrameValidationError(ValueError):
    """Raised when a captured frame fails format, size, or dimension checks."""


@dataclass(frozen=True)
class StoredFrame:
    frame_id: str
    app_name: str
    window_title: str
    pixel_width: int
    pixel_height: int
    display_scale: float
    image_format: str
    image_bytes: bytes
    image_base64: str
    stored_at_monotonic: float
    expires_at_monotonic: float


class TransientFrameStore:
    """In-memory-only frame buffer with strict TTL and bounded capacity."""

    def __init__(self, ttl_seconds: float = 30.0, max_frames: int = MAX_STORED_FRAMES) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_frames = max_frames
        self._frames: dict[str, StoredFrame] = {}

    def put(
        self,
        *,
        frame_id: str,
        app_name: str,
        window_title: str,
        pixel_width: int,
        pixel_height: int,
        display_scale: float,
        image_format: str,
        image_base64: str,
        now_monotonic: float | None = None,
    ) -> StoredFrame:
        self.purge_expired(now_monotonic=now_monotonic)
        if image_format not in ("png", "jpeg"):
            raise FrameValidationError(f"Unsupported image format: {image_format}")
        if pixel_width <= 0 or pixel_height <= 0:
            raise FrameValidationError("Image dimensions must be positive.")
        if pixel_width > MAX_IMAGE_DIMENSION or pixel_height > MAX_IMAGE_DIMENSION:
            raise FrameValidationError(
                f"Image dimensions {pixel_width}x{pixel_height} exceed max {MAX_IMAGE_DIMENSION}."
            )
        try:
            decoded = base64.b64decode(image_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise FrameValidationError("Invalid base64 image payload.") from exc

        if not decoded:
            raise FrameValidationError("Empty image payload.")
        if len(decoded) > MAX_IMAGE_BYTES:
            raise FrameValidationError(
                f"Decoded image size {len(decoded)} bytes exceeds max {MAX_IMAGE_BYTES} bytes."
            )

        if image_format == "png" and not decoded.startswith(b"\x89PNG\r\n\x1a\n"):
            raise FrameValidationError("Payload does not have a valid PNG header.")
        if image_format == "jpeg" and not decoded.startswith(b"\xff\xd8\xff"):
            raise FrameValidationError("Payload does not have a valid JPEG header.")

        now = now_monotonic if now_monotonic is not None else time.monotonic()
        while len(self._frames) >= self.max_frames:
            oldest_id = next(iter(self._frames))
            self._frames.pop(oldest_id, None)

        stored = StoredFrame(
            frame_id=frame_id,
            app_name=app_name,
            window_title=window_title,
            pixel_width=pixel_width,
            pixel_height=pixel_height,
            display_scale=display_scale,
            image_format=image_format,
            image_bytes=decoded,
            image_base64=image_base64,
            stored_at_monotonic=now,
            expires_at_monotonic=now + self.ttl_seconds,
        )
        self._frames[frame_id] = stored
        return stored

    def get(self, frame_id: str, now_monotonic: float | None = None) -> StoredFrame | None:
        self.purge_expired(now_monotonic=now_monotonic)
        return self._frames.get(frame_id)

    def purge_expired(self, now_monotonic: float | None = None) -> int:
        now = now_monotonic if now_monotonic is not None else time.monotonic()
        expired = [fid for fid, frame in self._frames.items() if now >= frame.expires_at_monotonic]
        for fid in expired:
            self._frames.pop(fid, None)
        return len(expired)

    def count(self, now_monotonic: float | None = None) -> int:
        self.purge_expired(now_monotonic=now_monotonic)
        return len(self._frames)

    def clear(self) -> None:
        self._frames.clear()
