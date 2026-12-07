"""Independent post-action verification (filesystem, UI transitions, and task reports)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from .temporal import FrameSnapshot, TransitionType, detect_visual_change
from .tools import resolve_sandboxed_path


class VerificationResult(BaseModel):
    step_id: str
    status: Literal["pass", "fail", "uncertain", "not_verifiable"]
    evidence_summary: str
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TaskReport(BaseModel):
    task_id: str
    objective: str
    planned_count: int
    executed_count: int
    verifications: list[VerificationResult]
    failed_steps: list[str]
    recovery_attempts: int
    final_status: Literal["completed", "partial_success", "failed", "uncertain", "cancelled"]


def verify_filesystem_outcome(step_id: str, tool_name: str, arguments: dict, sandbox_root: Path) -> VerificationResult:
    """Verify actual filesystem state independently of the tool's return dict."""
    try:
        if tool_name == "create_folder":
            target = resolve_sandboxed_path(str(arguments["path"]), sandbox_root)
            if target.is_dir():
                return VerificationResult(step_id=step_id, status="pass", evidence_summary=f"Directory exists: {target.name}")
            return VerificationResult(step_id=step_id, status="fail", evidence_summary=f"Directory missing: {target.name}")

        if tool_name in ("move_file", "rename_file"):
            src = resolve_sandboxed_path(str(arguments["source"]), sandbox_root)
            dst = resolve_sandboxed_path(str(arguments["destination"]), sandbox_root)
            if dst.exists() and not src.exists():
                return VerificationResult(step_id=step_id, status="pass", evidence_summary=f"Moved to {dst.name}; source removed.")
            return VerificationResult(
                step_id=step_id,
                status="fail",
                evidence_summary=f"Expected move state not observed (src_exists={src.exists()}, dst_exists={dst.exists()}).",
            )

        if tool_name == "delete_file":
            target = resolve_sandboxed_path(str(arguments["path"]), sandbox_root)
            if not target.exists():
                return VerificationResult(step_id=step_id, status="pass", evidence_summary=f"Confirmed deleted: {target.name}")
            return VerificationResult(step_id=step_id, status="fail", evidence_summary=f"File still exists: {target.name}")

        if tool_name in ("list_selected_directory", "read_selected_file"):
            target = resolve_sandboxed_path(str(arguments.get("path", ".")), sandbox_root)
            if target.exists():
                return VerificationResult(step_id=step_id, status="pass", evidence_summary=f"Read-only target verified: {target.name}")
            return VerificationResult(step_id=step_id, status="fail", evidence_summary=f"Target missing: {target.name}")

        return VerificationResult(step_id=step_id, status="not_verifiable", evidence_summary="No filesystem verifier for tool.")
    except Exception as exc:
        return VerificationResult(step_id=step_id, status="uncertain", evidence_summary=f"Verification error: {exc}")


def verify_ui_outcome(
    *,
    step_id: str,
    before: FrameSnapshot,
    after: FrameSnapshot,
    expected_text: str | None = None,
    expected_app: str | None = None,
) -> VerificationResult:
    """Verify UI/window state independently by comparing before and after observations."""
    event = detect_visual_change(before, after)
    if expected_app and after.app_name != expected_app:
        return VerificationResult(
            step_id=step_id,
            status="fail",
            evidence_summary=f"Expected app '{expected_app}', observed '{after.app_name}'.",
        )
    if expected_text:
        if any(expected_text.lower() in t.lower() for t in after.ocr_texts):
            return VerificationResult(
                step_id=step_id,
                status="pass",
                evidence_summary=f"Observed expected UI text '{expected_text}' ({event.transition_type.value}).",
            )
        if event.transition_type == TransitionType.NO_CHANGE:
            return VerificationResult(
                step_id=step_id,
                status="fail",
                evidence_summary="No UI change observed after action.",
            )
        return VerificationResult(
            step_id=step_id,
            status="uncertain",
            evidence_summary=f"UI changed ({event.transition_type.value}), but '{expected_text}' was not observed.",
        )

    if event.transition_type == TransitionType.NO_CHANGE:
        return VerificationResult(
            step_id=step_id,
            status="uncertain",
            evidence_summary="No visual or accessibility transition observed.",
        )
    return VerificationResult(
        step_id=step_id,
        status="pass",
        evidence_summary=f"Observed transition: {event.summary}",
    )
