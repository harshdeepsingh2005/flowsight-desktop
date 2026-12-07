"""Tests for Phase D/E/F/I: closed-loop agent, independent UI verification, and structured planner."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from flowsight_engine.agent import AgentState, AgentStep, InvalidStateTransitionError, SupervisedAgentSession
from flowsight_engine.planner import plan_sandbox_goal_structured
from flowsight_engine.temporal import FrameSnapshot
from flowsight_engine.tools import ToolRegistry
from flowsight_engine.verifier import verify_ui_outcome


def test_structured_planner_rejects_unsupported_and_asks_clarification(tmp_path: Path):
    r_shell = plan_sandbox_goal_structured("run bash rm -rf /", tmp_path)
    assert r_shell.status == "unsupported"

    r_unknown = plan_sandbox_goal_structured("book me a flight to Tokyo", tmp_path)
    assert r_unknown.status == "unsupported"

    r_clarify = plan_sandbox_goal_structured("rename file", tmp_path)
    assert r_clarify.status == "needs_clarification"


def test_independent_ui_verifier_detects_pass_fail_and_uncertain():
    t0 = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)
    before = FrameSnapshot(frame_id="b", app_name="Safari", captured_at=t0, ocr_texts=["Submit"])
    same = FrameSnapshot(frame_id="a1", app_name="Safari", captured_at=t0 + timedelta(seconds=1), ocr_texts=["Submit"])
    changed = FrameSnapshot(frame_id="a2", app_name="Safari", captured_at=t0 + timedelta(seconds=2), ocr_texts=["Confirmation #42"])

    v_fail = verify_ui_outcome(step_id="s1", before=before, after=same, expected_text="Confirmation")
    assert v_fail.status == "fail"

    v_pass = verify_ui_outcome(step_id="s2", before=before, after=changed, expected_text="Confirmation")
    assert v_pass.status == "pass"

    v_uncertain = verify_ui_outcome(step_id="s3", before=before, after=changed, expected_text="Receipt")
    assert v_uncertain.status == "uncertain"


def test_closed_loop_state_machine_prevents_illegal_transitions_and_builds_report(tmp_path: Path):
    reg = ToolRegistry(tmp_path)
    session = SupervisedAgentSession(goal="Create Docs", registry=reg)
    with pytest.raises(InvalidStateTransitionError):
        session.transition(AgentState.COMPLETED)

    session.load_plan([
        AgentStep(
            description="Create Docs",
            tool_name="create_folder",
            arguments={"path": "Docs"},
            preconditions="Sandbox exists",
            expected_outcome="Docs exists",
        )
    ])
    session.approve_current_step()
    session.step_once()
    report = session.build_report()
    assert report.final_status == "completed"
    assert report.planned_count == 1
    assert report.executed_count == 1
