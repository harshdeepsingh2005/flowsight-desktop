"""Tests for natural-language sandbox planner."""

from __future__ import annotations

from pathlib import Path

from flowsight_engine.planner import plan_sandbox_goal


def test_planner_organizes_sandbox_files_by_extension(tmp_path: Path):
    (tmp_path / "notes.txt").write_text("hi", encoding="utf-8")
    (tmp_path / "photo.png").write_bytes(b"png")

    steps = plan_sandbox_goal("organize my sandbox files", tmp_path)
    tool_names = [s.tool_name for s in steps]
    assert "create_folder" in tool_names
    assert "move_file" in tool_names


def test_planner_handles_rename_move_and_delete(tmp_path: Path):
    s1 = plan_sandbox_goal("rename a.txt to b.txt", tmp_path)
    assert s1[0].tool_name == "rename_file"
    assert s1[0].arguments == {"source": "a.txt", "destination": "b.txt"}

    s2 = plan_sandbox_goal("move b.txt to Archive/b.txt", tmp_path)
    assert s2[0].tool_name == "move_file"

    s3 = plan_sandbox_goal("delete old.txt", tmp_path)
    assert s3[0].tool_name == "delete_file"
