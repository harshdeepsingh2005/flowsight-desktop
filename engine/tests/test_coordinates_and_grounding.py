"""Tests for Phase C: Retina, multi-display, negative origin, window drift, wrong focus, and staleness."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flowsight_engine.coordinates import (
    bounds_drift_distance,
    display_points_to_screenshot_pixels,
    to_display_points,
)
from flowsight_engine.grounding import ground_target, validate_target_before_action
from flowsight_engine.ipc_schema import AXElement, Bounds, CoordinateSpace, GroundTargetPayload, TargetCandidate


def test_negative_origin_and_multi_display_round_trip():
    # Secondary display to the left/above primary: origin (-1920, -1080), Retina 2x
    px = Bounds(x=400.0, y=200.0, width=160.0, height=60.0, coordinate_space=CoordinateSpace.SCREENSHOT_PIXELS)
    dp = to_display_points(px, display_scale=2.0, origin_x=-1920.0, origin_y=-1080.0)
    assert dp.x == -1720.0
    assert dp.y == -980.0
    assert dp.width == 80.0
    assert dp.height == 30.0

    back = display_points_to_screenshot_pixels(dp, display_scale=2.0, origin_x=-1920.0, origin_y=-1080.0)
    assert back.x == 400.0
    assert back.y == 200.0


def test_retina_3x_and_window_relative_transform():
    win_rel = Bounds(x=20.0, y=40.0, width=100.0, height=30.0, coordinate_space=CoordinateSpace.WINDOW_RELATIVE)
    dp = to_display_points(win_rel, display_scale=3.0, window_origin_x=500.0, window_origin_y=200.0)
    assert dp.x == 520.0
    assert dp.y == 240.0


def test_validate_target_detects_wrong_focus_and_window_movement():
    now = datetime.now(timezone.utc)
    prior = TargetCandidate(
        candidate_id="cand-ax-b1",
        label="Save",
        element_type="AXButton",
        bounds=Bounds(x=100.0, y=100.0, width=80.0, height=30.0, coordinate_space=CoordinateSpace.DISPLAY_POINTS),
        evidence_ids=["ax:b1"],
        confidence=0.95,
        timestamp=now,
        ambiguity_status="clear",
    )

    # Wrong focus
    wrong_app = GroundTargetPayload(
        query="Save",
        frame_id="f1",
        app_name="Safari",
        window_title="Docs",
        display_scale=2.0,
        captured_at=now,
        ax_elements=[AXElement(element_id="b1", role="AXButton", title="Save", bounds=prior.bounds)],
    )
    res_wrong = validate_target_before_action(
        prior_candidate=prior,
        fresh_observation=wrong_app,
        expected_app="TextEdit",
        now=now,
    )
    assert res_wrong["valid"] is False
    assert "wrong_focus" in res_wrong["reason"]

    # Window moved > 12pt
    moved_bounds = Bounds(x=250.0, y=100.0, width=80.0, height=30.0, coordinate_space=CoordinateSpace.DISPLAY_POINTS)
    moved_obs = GroundTargetPayload(
        query="Save",
        frame_id="f2",
        app_name="TextEdit",
        window_title="Untitled",
        display_scale=2.0,
        captured_at=now,
        ax_elements=[AXElement(element_id="b1", role="AXButton", title="Save", bounds=moved_bounds)],
    )
    res_moved = validate_target_before_action(
        prior_candidate=prior,
        fresh_observation=moved_obs,
        expected_app="TextEdit",
        max_drift_points=12.0,
        now=now,
    )
    assert res_moved["valid"] is False
    assert "target_moved" in res_moved["reason"]

    # Valid stable target
    stable_obs = GroundTargetPayload(
        query="Save",
        frame_id="f3",
        app_name="TextEdit",
        window_title="Untitled",
        display_scale=2.0,
        captured_at=now,
        ax_elements=[AXElement(element_id="b1", role="AXButton", title="Save", bounds=prior.bounds)],
    )
    res_ok = validate_target_before_action(
        prior_candidate=prior,
        fresh_observation=stable_obs,
        expected_app="TextEdit",
        now=now,
    )
    assert res_ok["valid"] is True
