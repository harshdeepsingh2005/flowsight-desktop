"""Tests for Phase 2 grounding, coordinate transforms, ambiguity, staleness, and guidance."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flowsight_engine.grounding import build_guided_plan, ground_target, to_display_points
from flowsight_engine.ipc_schema import (
    AXElement,
    Bounds,
    CoordinateSpace,
    GroundTargetPayload,
    OCRBox,
    PlanGuidancePayload,
)


def test_screenshot_pixels_to_display_points_transform():
    px = Bounds(
        x=200.0,
        y=400.0,
        width=160.0,
        height=60.0,
        coordinate_space=CoordinateSpace.SCREENSHOT_PIXELS,
    )
    dp = to_display_points(px, display_scale=2.0, origin_x=10.0, origin_y=20.0)
    assert dp.coordinate_space == CoordinateSpace.DISPLAY_POINTS
    assert dp.x == 110.0
    assert dp.y == 220.0
    assert dp.width == 80.0
    assert dp.height == 30.0


def test_ground_target_fuses_ax_and_ocr_clearly():
    now = datetime.now(timezone.utc)
    req = GroundTargetPayload(
        query="Save",
        frame_id="f1",
        app_name="TextEdit",
        display_scale=2.0,
        captured_at=now,
        ocr_boxes=[
            OCRBox(
                text="Save",
                bounds=Bounds(x=200, y=200, width=120, height=40, coordinate_space=CoordinateSpace.SCREENSHOT_PIXELS),
                confidence=0.95,
                frame_id="f1",
                timestamp=now,
            )
        ],
        ax_elements=[
            AXElement(
                element_id="btn-save",
                role="AXButton",
                title="Save",
                bounds=Bounds(x=100, y=100, width=60, height=20, coordinate_space=CoordinateSpace.DISPLAY_POINTS),
                enabled=True,
            )
        ],
    )
    result = ground_target(req, now=now)
    assert result["status"] == "clear"
    assert result["selected"]["candidate_id"] == "cand-ax-btn-save"
    assert "ax:btn-save" in result["selected"]["evidence_ids"]
    assert "ocr:0" in result["selected"]["evidence_ids"]


def test_ground_target_abstains_on_ambiguity():
    now = datetime.now(timezone.utc)
    req = GroundTargetPayload(
        query="Submit",
        frame_id="f2",
        app_name="Safari",
        display_scale=2.0,
        captured_at=now,
        ax_elements=[
            AXElement(
                element_id="b1",
                role="AXButton",
                title="Submit",
                bounds=Bounds(x=10, y=10, width=80, height=30, coordinate_space=CoordinateSpace.DISPLAY_POINTS),
            ),
            AXElement(
                element_id="b2",
                role="AXButton",
                title="Submit",
                bounds=Bounds(x=10, y=200, width=80, height=30, coordinate_space=CoordinateSpace.DISPLAY_POINTS),
            ),
        ],
    )
    result = ground_target(req, now=now)
    assert result["status"] == "ambiguous"
    assert result["selected"] is None
    assert len(result["candidates"]) == 2


def test_ground_target_rejects_stale_evidence():
    old = datetime.now(timezone.utc) - timedelta(seconds=30)
    req = GroundTargetPayload(
        query="Save",
        frame_id="f3",
        app_name="TextEdit",
        display_scale=2.0,
        captured_at=old,
        max_age_seconds=10.0,
        ax_elements=[
            AXElement(
                element_id="b1",
                role="AXButton",
                title="Save",
                bounds=Bounds(x=10, y=10, width=80, height=30, coordinate_space=CoordinateSpace.DISPLAY_POINTS),
            )
        ],
    )
    result = ground_target(req, now=datetime.now(timezone.utc))
    assert result["status"] == "stale"
    assert result["selected"] is None


def test_build_guided_plan_grounds_step():
    req = PlanGuidancePayload(
        goal="Open Settings",
        app_name="FLOWSIGHT",
        ax_elements=[
            AXElement(
                element_id="s1",
                role="AXButton",
                title="Settings",
                bounds=Bounds(x=20, y=20, width=80, height=24, coordinate_space=CoordinateSpace.DISPLAY_POINTS),
            )
        ],
    )
    steps = build_guided_plan(req)
    assert len(steps) == 3
    assert steps[1].target_query == "Settings"
