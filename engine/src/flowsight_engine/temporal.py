"""Deterministic visual change detection and bounded temporal context timeline."""

from __future__ import annotations

import uuid
from collections import deque
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from .ipc_schema import AXElement


class TransitionType(str, Enum):
    INITIAL = "initial"
    NO_CHANGE = "no_change"
    APP_SWITCH = "app_switch"
    DIALOG_OPENED = "dialog_opened"
    DIALOG_CLOSED = "dialog_closed"
    VALIDATION_ERROR = "validation_error"
    CONTENT_CHANGED = "content_changed"


class FrameSnapshot(BaseModel):
    frame_id: str
    app_name: str
    window_title: str = ""
    captured_at: datetime
    ocr_texts: list[str] = Field(default_factory=list)
    ax_elements: list[AXElement] = Field(default_factory=list)
    image_hash: str | None = None


class TemporalEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime
    app_name: str
    transition_type: TransitionType
    summary: str
    added_text: list[str] = Field(default_factory=list)
    removed_text: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


_DIALOG_ROLES = {"AXSheet", "AXDialog", "AXAlert"}
_ERROR_KEYWORDS = ("error", "invalid", "failed", "required", "denied")


def _has_dialog(elements: list[AXElement]) -> bool:
    return any(el.role in _DIALOG_ROLES for el in elements)


def detect_visual_change(prev: FrameSnapshot | None, curr: FrameSnapshot) -> TemporalEvent:
    """Compare two consecutive snapshots deterministically before any VLM call."""
    ts = curr.captured_at if curr.captured_at.tzinfo else curr.captured_at.replace(tzinfo=timezone.utc)

    if prev is None:
        return TemporalEvent(
            timestamp=ts,
            app_name=curr.app_name,
            transition_type=TransitionType.INITIAL,
            summary=f"Initial observation in {curr.app_name}.",
            confidence=0.95,
        )

    prev_set = {t.strip() for t in prev.ocr_texts if t.strip()}
    curr_set = {t.strip() for t in curr.ocr_texts if t.strip()}
    added = sorted(curr_set - prev_set)[:10]
    removed = sorted(prev_set - curr_set)[:10]

    if prev.app_name != curr.app_name:
        return TemporalEvent(
            timestamp=ts,
            app_name=curr.app_name,
            transition_type=TransitionType.APP_SWITCH,
            summary=f"Switched app from {prev.app_name} to {curr.app_name}.",
            added_text=added,
            removed_text=removed,
            confidence=0.98,
        )

    prev_dialog = _has_dialog(prev.ax_elements)
    curr_dialog = _has_dialog(curr.ax_elements)
    if not prev_dialog and curr_dialog:
        return TemporalEvent(
            timestamp=ts,
            app_name=curr.app_name,
            transition_type=TransitionType.DIALOG_OPENED,
            summary=f"Modal or dialog opened in {curr.app_name}.",
            added_text=added,
            removed_text=removed,
            confidence=0.92,
        )
    if prev_dialog and not curr_dialog:
        return TemporalEvent(
            timestamp=ts,
            app_name=curr.app_name,
            transition_type=TransitionType.DIALOG_CLOSED,
            summary=f"Modal or dialog closed in {curr.app_name}.",
            added_text=added,
            removed_text=removed,
            confidence=0.90,
        )

    if any(any(kw in t.lower() for kw in _ERROR_KEYWORDS) for t in added):
        return TemporalEvent(
            timestamp=ts,
            app_name=curr.app_name,
            transition_type=TransitionType.VALIDATION_ERROR,
            summary=f"Validation or error text appeared in {curr.app_name}.",
            added_text=added,
            removed_text=removed,
            confidence=0.85,
        )

    hash_changed = prev.image_hash is not None and curr.image_hash is not None and prev.image_hash != curr.image_hash
    if added or removed or prev.window_title != curr.window_title or hash_changed:
        return TemporalEvent(
            timestamp=ts,
            app_name=curr.app_name,
            transition_type=TransitionType.CONTENT_CHANGED,
            summary=f"UI content changed in {curr.app_name} (+{len(added)}/-{len(removed)} text items).",
            added_text=added,
            removed_text=removed,
            confidence=0.88,
        )

    return TemporalEvent(
        timestamp=ts,
        app_name=curr.app_name,
        transition_type=TransitionType.NO_CHANGE,
        summary=f"No material visual change in {curr.app_name}.",
        confidence=0.95,
    )


class TemporalTimeline:
    """Bounded timeline of meaningful UI transitions (never stores raw frames)."""

    def __init__(self, max_events: int = 20, max_age_seconds: float = 300.0) -> None:
        self.max_events = max_events
        self.max_age_seconds = max_age_seconds
        self._events: deque[TemporalEvent] = deque(maxlen=max_events)
        self._last_snapshot: FrameSnapshot | None = None

    def record(self, snapshot: FrameSnapshot, now: datetime | None = None) -> TemporalEvent:
        event = detect_visual_change(self._last_snapshot, snapshot)
        self._last_snapshot = snapshot
        if event.transition_type != TransitionType.NO_CHANGE:
            self._events.append(event)
        self.prune(now or event.timestamp)
        return event

    def prune(self, now: datetime) -> None:
        ref = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
        while self._events:
            oldest = self._events[0]
            age = (ref - oldest.timestamp).total_seconds()
            if age > self.max_age_seconds:
                self._events.popleft()
            else:
                break

    def recent(self, now: datetime | None = None) -> list[TemporalEvent]:
        if now is not None:
            self.prune(now)
        return list(self._events)

    def reset(self) -> None:
        self._events.clear()
        self._last_snapshot = None
