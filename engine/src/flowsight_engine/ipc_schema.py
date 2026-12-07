"""Typed, versioned local IPC schemas for FLOWSIGHT Desktop."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0"
MAX_IPC_MESSAGE_BYTES = 16 * 1024 * 1024  # 16 MiB cap per frame/message


class CoordinateSpace(str, Enum):
    SCREENSHOT_PIXELS = "screenshot_pixels"
    DISPLAY_POINTS = "display_points"
    WINDOW_RELATIVE = "window_relative"
    ACCESSIBILITY_COORDINATES = "accessibility_coordinates"


class Bounds(BaseModel):
    x: float
    y: float
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    coordinate_space: CoordinateSpace


class MessageType(str, Enum):
    PING = "ping"
    CAPTURE_FRAME = "capture_frame"
    GROUND_TARGET = "ground_target"
    PLAN_GUIDANCE = "plan_guidance"
    AGENT_PLAN = "agent_plan"
    AGENT_PLAN_GOAL = "agent_plan_goal"
    AGENT_APPROVE = "agent_approve"
    AGENT_CANCEL = "agent_cancel"
    AGENT_HISTORY = "agent_history"
    DETECT_TRANSITION = "detect_transition"
    TEMPORAL_SUMMARY = "temporal_summary"
    ASK_SCREEN = "ask_screen"
    SHUTDOWN = "shutdown"


class IPCEnvelope(BaseModel):
    schema_version: str = SCHEMA_VERSION
    request_id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    message_type: MessageType
    timestamp: datetime
    auth_token: str = Field(min_length=16, max_length=512)
    payload: dict[str, Any] = Field(default_factory=dict)


class CaptureFramePayload(BaseModel):
    frame_id: str = Field(min_length=1, max_length=128)
    app_name: str = Field(min_length=1, max_length=256)
    window_title: str = Field(default="", max_length=512)
    window_id: int | None = None
    display_id: int
    pixel_width: int = Field(gt=0)
    pixel_height: int = Field(gt=0)
    display_scale: float = Field(gt=0)
    bounds: Bounds
    captured_at: datetime
    image_format: Literal["png", "jpeg"] = "png"
    # Transient in-memory payload only; never logged or written to SQLite.
    image_base64: str | None = None


class OCRBox(BaseModel):
    text: str
    bounds: Bounds
    confidence: float = Field(ge=0.0, le=1.0)
    frame_id: str
    timestamp: datetime


class AXElement(BaseModel):
    element_id: str
    role: str
    title: str = ""
    value: str = ""
    bounds: Bounds
    enabled: bool = True


class GroundTargetPayload(BaseModel):
    query: str = Field(min_length=1, max_length=512)
    frame_id: str
    app_name: str
    window_title: str = ""
    display_scale: float = Field(gt=0)
    display_origin_x: float = 0.0
    display_origin_y: float = 0.0
    captured_at: datetime
    max_age_seconds: float = Field(default=15.0, gt=0)
    ocr_boxes: list[OCRBox] = Field(default_factory=list)
    ax_elements: list[AXElement] = Field(default_factory=list)


class TargetCandidate(BaseModel):
    candidate_id: str
    label: str
    element_type: str
    bounds: Bounds  # Always normalized to display_points for overlay/UI
    evidence_ids: list[str]
    confidence: float = Field(ge=0.0, le=1.0)
    timestamp: datetime
    ambiguity_status: Literal["clear", "ambiguous", "abstained", "stale"]


class PlanGuidancePayload(BaseModel):
    goal: str = Field(min_length=1, max_length=512)
    app_name: str
    ocr_boxes: list[OCRBox] = Field(default_factory=list)
    ax_elements: list[AXElement] = Field(default_factory=list)


class GuidedStep(BaseModel):
    step_number: int = Field(ge=1)
    instruction: str
    target_query: str | None = None
    requires_user_action: bool = True


class IPCResponse(BaseModel):
    schema_version: str = SCHEMA_VERSION
    request_id: str
    session_id: str
    status: Literal["ok", "error"]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payload: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
