"""Supervised agent state machine, plan validation, approval policy, and post-action verification."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from .tools import RiskTier, ToolExecutionError, ToolRegistry, resolve_sandboxed_path


class AgentState(str, Enum):
    IDLE = "idle"
    INTERPRETING = "interpreting"
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    OBSERVING = "observing"
    VERIFYING = "verifying"
    RECOVERING = "recovering"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


ALLOWED_TRANSITIONS: dict[AgentState, set[AgentState]] = {
    AgentState.IDLE: {AgentState.INTERPRETING, AgentState.CANCELLED},
    AgentState.INTERPRETING: {AgentState.PLANNING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.PLANNING: {AgentState.AWAITING_APPROVAL, AgentState.EXECUTING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.AWAITING_APPROVAL: {AgentState.EXECUTING, AgentState.PAUSED, AgentState.CANCELLED, AgentState.FAILED},
    AgentState.EXECUTING: {AgentState.OBSERVING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.OBSERVING: {AgentState.VERIFYING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.VERIFYING: {
        AgentState.EXECUTING,
        AgentState.AWAITING_APPROVAL,
        AgentState.RECOVERING,
        AgentState.COMPLETED,
        AgentState.FAILED,
        AgentState.CANCELLED,
    },
    AgentState.RECOVERING: {AgentState.AWAITING_APPROVAL, AgentState.EXECUTING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.PAUSED: {AgentState.AWAITING_APPROVAL, AgentState.PLANNING, AgentState.CANCELLED},
    AgentState.COMPLETED: {AgentState.IDLE},
    AgentState.FAILED: {AgentState.IDLE},
    AgentState.CANCELLED: {AgentState.IDLE},
}


class InvalidStateTransitionError(Exception):
    """Raised when an invalid agent state transition is attempted."""


class AgentStep(BaseModel):
    step_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    preconditions: str = Field(min_length=1)
    expected_outcome: str = Field(min_length=1)
    risk: RiskTier = RiskTier.LOW
    requires_approval: bool = True
    approved: bool = False
    idempotent: bool = False


class VerificationResult(BaseModel):
    step_id: str
    status: Literal["pass", "fail", "uncertain", "not_verifiable"]
    evidence_summary: str
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def verify_step_outcome(step: AgentStep, sandbox_root: Path) -> VerificationResult:
    """Verify actual filesystem state after a tool execution (never trust tool return alone)."""
    try:
        if step.tool_name == "create_folder":
            target = resolve_sandboxed_path(str(step.arguments["path"]), sandbox_root)
            if target.is_dir():
                return VerificationResult(step_id=step.step_id, status="pass", evidence_summary=f"Directory exists: {target.name}")
            return VerificationResult(step_id=step.step_id, status="fail", evidence_summary=f"Directory missing: {target.name}")

        if step.tool_name in ("move_file", "rename_file"):
            src = resolve_sandboxed_path(str(step.arguments["source"]), sandbox_root)
            dst = resolve_sandboxed_path(str(step.arguments["destination"]), sandbox_root)
            if dst.exists() and not src.exists():
                return VerificationResult(step_id=step.step_id, status="pass", evidence_summary=f"Moved to {dst.name}; source removed.")
            return VerificationResult(step_id=step.step_id, status="fail", evidence_summary=f"Expected move state not observed (src_exists={src.exists()}, dst_exists={dst.exists()}).")

        if step.tool_name == "delete_file":
            target = resolve_sandboxed_path(str(step.arguments["path"]), sandbox_root)
            if not target.exists():
                return VerificationResult(step_id=step.step_id, status="pass", evidence_summary=f"Confirmed deleted: {target.name}")
            return VerificationResult(step_id=step.step_id, status="fail", evidence_summary=f"File still exists: {target.name}")

        if step.tool_name in ("list_selected_directory", "read_selected_file"):
            target = resolve_sandboxed_path(str(step.arguments.get("path", ".")), sandbox_root)
            if target.exists():
                return VerificationResult(step_id=step.step_id, status="pass", evidence_summary=f"Read-only target verified: {target.name}")
            return VerificationResult(step_id=step.step_id, status="fail", evidence_summary=f"Target missing: {target.name}")

        return VerificationResult(step_id=step.step_id, status="not_verifiable", evidence_summary="No verifier defined for tool.")
    except Exception as exc:
        return VerificationResult(step_id=step.step_id, status="uncertain", evidence_summary=f"Verification error: {exc}")


class SupervisedAgentSession:
    """Bounded, approval-gated, verifiable agent runner."""

    def __init__(
        self,
        goal: str,
        registry: ToolRegistry,
        max_steps: int = 10,
    ) -> None:
        self.task_id = str(uuid.uuid4())
        self.goal = goal
        self.registry = registry
        self.max_steps = max_steps
        self.state = AgentState.IDLE
        self.steps: list[AgentStep] = []
        self.current_index = 0
        self.verifications: list[VerificationResult] = []
        self.error: str | None = None

    def transition(self, next_state: AgentState) -> None:
        if next_state not in ALLOWED_TRANSITIONS[self.state]:
            raise InvalidStateTransitionError(f"Cannot transition {self.state.value} -> {next_state.value}")
        self.state = next_state

    def load_plan(self, steps: list[AgentStep]) -> None:
        self.transition(AgentState.INTERPRETING)
        self.transition(AgentState.PLANNING)
        if not steps or len(steps) > self.max_steps:
            self.transition(AgentState.FAILED)
            self.error = f"Plan must have 1..{self.max_steps} steps."
            raise ToolExecutionError(self.error)

        validated: list[AgentStep] = []
        for s in steps:
            spec = self.registry.get_spec(s.tool_name)
            if spec.risk == RiskTier.CRITICAL:
                self.transition(AgentState.FAILED)
                self.error = f"Critical tool blocked: {s.tool_name}"
                raise ToolExecutionError(self.error)
            validated.append(
                s.model_copy(
                    update={
                        "risk": spec.risk,
                        "requires_approval": spec.requires_approval,
                        "idempotent": spec.idempotent,
                    }
                )
            )
        self.steps = validated
        self.current_index = 0
        first = self.steps[0]
        if first.requires_approval and not first.approved:
            self.transition(AgentState.AWAITING_APPROVAL)
        else:
            self.transition(AgentState.EXECUTING)

    def approve_current_step(self) -> None:
        if self.state != AgentState.AWAITING_APPROVAL:
            raise InvalidStateTransitionError("No step awaiting approval.")
        self.steps[self.current_index].approved = True
        self.transition(AgentState.EXECUTING)

    def pause(self) -> None:
        if self.state in (AgentState.AWAITING_APPROVAL,):
            self.transition(AgentState.PAUSED)

    def cancel(self) -> None:
        if self.state not in (AgentState.COMPLETED, AgentState.FAILED, AgentState.CANCELLED):
            self.transition(AgentState.CANCELLED)

    def step_once(self) -> VerificationResult | None:
        """Execute at most one approved/low-risk step and verify its outcome."""
        if self.state in (AgentState.CANCELLED, AgentState.PAUSED, AgentState.COMPLETED, AgentState.FAILED):
            return None
        if self.state == AgentState.AWAITING_APPROVAL:
            return None

        step = self.steps[self.current_index]
        if step.requires_approval and not step.approved:
            self.transition(AgentState.AWAITING_APPROVAL)
            return None

        try:
            _ = self.registry.execute(step.tool_name, step.arguments)
            self.transition(AgentState.OBSERVING)
            self.transition(AgentState.VERIFYING)
            ver = verify_step_outcome(step, self.registry.sandbox_root)
            self.verifications.append(ver)
            if ver.status != "pass":
                self.error = f"Verification {ver.status}: {ver.evidence_summary}"
                self.transition(AgentState.FAILED)
                return ver

            self.current_index += 1
            if self.current_index >= len(self.steps):
                self.transition(AgentState.COMPLETED)
            else:
                nxt = self.steps[self.current_index]
                if nxt.requires_approval and not nxt.approved:
                    self.transition(AgentState.AWAITING_APPROVAL)
                else:
                    self.transition(AgentState.EXECUTING)
            return ver
        except Exception as exc:
            self.error = str(exc)
            self.transition(AgentState.FAILED)
            return VerificationResult(
                step_id=step.step_id,
                status="fail",
                evidence_summary=f"Execution error: {exc}",
            )
