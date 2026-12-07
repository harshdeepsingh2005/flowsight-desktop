"""Tests for Phase 3 supervised agent, tool registry safety, verification, and SQLite history."""

from __future__ import annotations

from pathlib import Path

import pytest

from flowsight_engine.agent import AgentState, AgentStep, SupervisedAgentSession
from flowsight_engine.storage import TaskHistoryStore
from flowsight_engine.tools import RiskTier, ToolExecutionError, ToolRegistry, resolve_sandboxed_path


def test_path_traversal_and_symlink_escape_blocked(tmp_path: Path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")

    with pytest.raises(ToolExecutionError):
        resolve_sandboxed_path("../secret.txt", sandbox)

    escape_link = sandbox / "link.txt"
    escape_link.symlink_to(outside)
    with pytest.raises(ToolExecutionError):
        resolve_sandboxed_path("link.txt", sandbox)


def test_unknown_or_shell_tool_rejected(tmp_path: Path):
    reg = ToolRegistry(tmp_path)
    with pytest.raises(ToolExecutionError):
        reg.get_spec("run_shell")


def test_supervised_agent_requires_approval_and_verifies_filesystem(tmp_path: Path):
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    src_file = sandbox / "notes.txt"
    src_file.write_text("hello", encoding="utf-8")

    reg = ToolRegistry(sandbox)
    session = SupervisedAgentSession(goal="Organize notes", registry=reg)
    steps = [
        AgentStep(
            description="Create Archive folder",
            tool_name="create_folder",
            arguments={"path": "Archive"},
            preconditions="Sandbox exists",
            expected_outcome="Archive directory exists",
        ),
        AgentStep(
            description="Move notes.txt into Archive",
            tool_name="move_file",
            arguments={"source": "notes.txt", "destination": "Archive/notes.txt"},
            preconditions="notes.txt exists",
            expected_outcome="Archive/notes.txt exists and notes.txt removed",
        ),
    ]
    session.load_plan(steps)
    assert session.state == AgentState.AWAITING_APPROVAL

    # Cannot execute without approval
    assert session.step_once() is None
    assert not (sandbox / "Archive").exists()

    # Approve step 1 -> executes & verifies
    session.approve_current_step()
    v1 = session.step_once()
    assert v1 is not None and v1.status == "pass"
    assert (sandbox / "Archive").is_dir()
    assert session.state == AgentState.AWAITING_APPROVAL

    # Approve step 2 -> executes, verifies move, completes
    session.approve_current_step()
    v2 = session.step_once()
    assert v2 is not None and v2.status == "pass"
    assert (sandbox / "Archive" / "notes.txt").is_file()
    assert not src_file.exists()
    assert session.state == AgentState.COMPLETED


def test_cancel_prevents_execution(tmp_path: Path):
    reg = ToolRegistry(tmp_path)
    session = SupervisedAgentSession(goal="Cancel test", registry=reg)
    session.load_plan(
        [
            AgentStep(
                description="Create folder",
                tool_name="create_folder",
                arguments={"path": "NewDir"},
                preconditions="Sandbox exists",
                expected_outcome="NewDir exists",
            )
        ]
    )
    session.cancel()
    assert session.state == AgentState.CANCELLED
    assert session.step_once() is None
    assert not (tmp_path / "NewDir").exists()


def test_sqlite_task_history_persistence_and_deletion(tmp_path: Path):
    db_path = tmp_path / "history.sqlite"
    store = TaskHistoryStore(db_path)
    reg = ToolRegistry(tmp_path)
    session = SupervisedAgentSession(goal="Create folder", registry=reg)
    session.load_plan(
        [
            AgentStep(
                description="Create folder",
                tool_name="create_folder",
                arguments={"path": "Docs"},
                preconditions="Sandbox exists",
                expected_outcome="Docs exists",
            )
        ]
    )
    session.approve_current_step()
    session.step_once()

    store.save_task(session.task_id, session.goal, session.state.value, session.steps, session.verifications)
    tasks = store.list_tasks()
    assert len(tasks) == 1
    assert tasks[0]["status"] == "completed"

    store.delete_task(session.task_id)
    assert store.list_tasks() == []
