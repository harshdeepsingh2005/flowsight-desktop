"""Closed-loop supervised agent state machine with temporal before/after verification."""

from __future__ import annotations

import uuid
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from .temporal import FrameSnapshot, TemporalTimeline
from .tools import RiskTier, ToolExecutionError, ToolRegistry
from .verifier import TaskReport, VerificationResult, verify_filesystem_outcome


class AgentState(str, Enum):
    CREATED = "created"
    IDLE = "idle"
    INTERPRETING = "interpreting"
    OBSERVING = "observing"
    PLANNING = "planning"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    RECOVERING = "recovering"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    UNCERTAIN = "uncertain"


ALLOWED_TRANSITIONS: dict[AgentState, set[AgentState]] = {
    AgentState.CREATED: {AgentState.IDLE, AgentState.OBSERVING, AgentState.INTERPRETING, AgentState.CANCELLED},
    AgentState.IDLE: {AgentState.INTERPRETING, AgentState.OBSERVING, AgentState.CANCELLED},
    AgentState.INTERPRETING: {AgentState.OBSERVING, AgentState.PLANNING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.OBSERVING: {AgentState.PLANNING, AgentState.VERIFYING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.PLANNING: {AgentState.AWAITING_APPROVAL, AgentState.EXECUTING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.AWAITING_APPROVAL: {AgentState.EXECUTING, AgentState.PAUSED, AgentState.CANCELLED, AgentState.FAILED},
    AgentState.EXECUTING: {AgentState.OBSERVING, AgentState.VERIFYING, AgentState.FAILED, AgentState.CANCELLED},
    AgentState.VERIFYING: {
        AgentState.EXECUTING,
        AgentState.AWAITING_APPROVAL,
        AgentState.RECOVERING,
        AgentState.COMPLETED,
        AgentState.FAILED,
        AgentState.UNCERTAIN,
        AgentState.CANCELLED,
    },
    AgentState.RECOVERING: {AgentState.AWAITING_APPROVAL, AgentState.EXECUTING, AgentState.FAILED, AgentState.UNCERTAIN, AgentState.CANCELLED},
    AgentState.PAUSED: {AgentState.AWAITING_APPROVAL, AgentState.PLANNING, AgentState.CANCELLED},
    AgentState.COMPLETED: {AgentState.IDLE},
    AgentState.FAILED: {AgentState.IDLE},
    AgentState.CANCELLED: {AgentState.IDLE},
    AgentState.UNCERTAIN: {AgentState.IDLE},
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


def verify_step_outcome(step: AgentStep, sandbox_root: Path) -> VerificationResult:
    return verify_filesystem_outcome(step.step_id, step.tool_name, step.arguments, sandbox_root)


class SupervisedAgentSession:
    """Bounded, approval-gated, closed-loop verifiable agent runner."""

    def __init__(
        self,
        goal: str,
        registry: ToolRegistry,
        max_steps: int = 10,
        timeline: TemporalTimeline | None = None,
    ) -> None:
        self.task_id = str(uuid.uuid4())
        self.goal = goal
        self.registry = registry
        self.max_steps = max_steps
        self.timeline = timeline or TemporalTimeline()
        self.state = AgentState.IDLE
        self.steps: list[AgentStep] = []
        self.current_index = 0
        self.verifications: list[VerificationResult] = []
        self.failed_steps: list[str] = []
        self.recovery_attempts = 0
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
        if self.state == AgentState.AWAITING_APPROVAL:
            self.transition(AgentState.PAUSED)

    def cancel(self) -> None:
        if self.state not in (AgentState.COMPLETED, AgentState.FAILED, AgentState.CANCELLED, AgentState.UNCERTAIN):
            self.transition(AgentState.CANCELLED)

    def step_once(self, after_snapshot: FrameSnapshot | None = None) -> VerificationResult | None:
        """Execute at most one approved/low-risk step and verify its outcome."""
        if self.state in (
            AgentState.CANCELLED,
            AgentState.PAUSED,
            AgentState.COMPLETED,
            AgentState.FAILED,
            AgentState.UNCERTAIN,
            AgentState.AWAITING_APPROVAL,
        ):
            return None

        step = self.steps[self.current_index]
        if step.requires_approval and not step.approved:
            self.transition(AgentState.AWAITING_APPROVAL)
            return None

        try:
            _ = self.registry.execute(step.tool_name, step.arguments)
            self.transition(AgentState.OBSERVING)
            if after_snapshot is not None:
                self.timeline.record(after_snapshot)
            self.transition(AgentState.VERIFYING)
            ver = verify_step_outcome(step, self.registry.sandbox_root)
            self.verifications.append(ver)
            if ver.status == "uncertain":
                self.error = f"Verification uncertain: {ver.evidence_summary}"
                self.failed_steps.append(step.step_id)
                self.transition(AgentState.UNCERTAIN)
                return ver
            if ver.status != "pass":
                self.error = f"Verification {ver.status}: {ver.evidence_summary}"
                self.failed_steps.append(step.step_id)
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
            self.failed_steps.append(step.step_id)
            self.transition(AgentState.FAILED)
            return VerificationResult(
                step_id=step.step_id,
                status="fail",
                evidence_summary=f"Execution error: {exc}",
            )

    def build_report(self) -> TaskReport:
        if self.state == AgentState.COMPLETED:
            final = "completed"
        elif self.state == AgentState.CANCELLED:
            final = "cancelled"
        elif self.state == AgentState.UNCERTAIN:
            final = "uncertain"
        elif self.verifications and self.failed_steps:
            final = "partial_success"
        else:
            final = "failed"

        return TaskReport(
            task_id=self.task_id,
            objective=self.goal,
            planned_count=len(self.steps),
            executed_count=len(self.verifications),
            verifications=self.verifications,
            failed_steps=self.failed_steps,
            recovery_attempts=self.recovery_attempts,
            final_status=final,
        )
