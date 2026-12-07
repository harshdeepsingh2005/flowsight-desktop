"""Tests for Phase 4 deterministic change detection, bounded temporal timeline, and safe recovery."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from flowsight_engine.ipc_schema import AXElement, Bounds, CoordinateSpace
from flowsight_engine.recovery import FailureKind, decide_recovery
from flowsight_engine.temporal import FrameSnapshot, TemporalTimeline, TransitionType


def test_temporal_timeline_detects_transitions_and_enforces_bounds():
    t0 = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)
    tl = TemporalTimeline(max_events=2, max_age_seconds=60.0)

    e1 = tl.record(FrameSnapshot(frame_id="f1", app_name="Finder", captured_at=t0, ocr_texts=["Desktop"]))
    assert e1.transition_type == TransitionType.INITIAL

    # No-change frame should not bloat the timeline
    e2 = tl.record(FrameSnapshot(frame_id="f2", app_name="Finder", captured_at=t0 + timedelta(seconds=5), ocr_texts=["Desktop"]))
    assert e2.transition_type == TransitionType.NO_CHANGE
    assert len(tl.recent(t0 + timedelta(seconds=5))) == 1

    # Unexpected modal dialog opened
    e3 = tl.record(
        FrameSnapshot(
            frame_id="f3",
            app_name="Finder",
            captured_at=t0 + timedelta(seconds=10),
            ocr_texts=["Desktop", "Confirm Delete?"],
            ax_elements=[
                AXElement(
                    element_id="dlg",
                    role="AXDialog",
                    title="Confirm",
                    bounds=Bounds(x=100, y=100, width=300, height=150, coordinate_space=CoordinateSpace.DISPLAY_POINTS),
                )
            ],
        )
    )
    assert e3.transition_type == TransitionType.DIALOG_OPENED

    # App switch evicts oldest when max_events=2
    e4 = tl.record(FrameSnapshot(frame_id="f4", app_name="Safari", captured_at=t0 + timedelta(seconds=20), ocr_texts=["Search"]))
    assert e4.transition_type == TransitionType.APP_SWITCH
    assert len(tl.recent(t0 + timedelta(seconds=20))) == 2

    # Age eviction after max_age_seconds
    assert tl.recent(t0 + timedelta(seconds=120)) == []


def test_recovery_never_retries_non_idempotent_or_external_actions():
    d1 = decide_recovery(FailureKind.TIMEOUT, idempotent=False, external_side_effect=False)
    assert d1.action == "ask_user"

    d2 = decide_recovery(FailureKind.TIMEOUT, idempotent=True, external_side_effect=True)
    assert d2.action == "ask_user"

    d3 = decide_recovery(FailureKind.UNEXPECTED_MODAL, idempotent=True, external_side_effect=False)
    assert d3.action == "ask_user"


def test_recovery_allows_bounded_idempotent_retry_after_reobserve():
    d1 = decide_recovery(FailureKind.STALE_EVIDENCE, idempotent=True, external_side_effect=False, retry_count=0, max_retries=1)
    assert d1.action == "retry_after_reobserve"

    d2 = decide_recovery(FailureKind.STALE_EVIDENCE, idempotent=True, external_side_effect=False, retry_count=1, max_retries=1)
    assert d2.action == "ask_user"
