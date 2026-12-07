"""Failure taxonomy and safe recovery policy for supervised agent execution."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel


class FailureKind(str, Enum):
    MISSING_TARGET = "missing_target"
    AMBIGUITY = "ambiguity"
    STALE_EVIDENCE = "stale_evidence"
    PERMISSION_DENIED = "permission_denied"
    TIMEOUT = "timeout"
    UNEXPECTED_MODAL = "unexpected_modal"
    VALIDATION_FAILURE = "validation_failure"
    PARTIAL_COMPLETION = "partial_completion"
    UNKNOWN_EXTERNAL_STATE = "unknown_external_state"
    MODEL_FAILURE = "model_failure"
    CANCELLED = "cancelled"


class RecoveryDecision(BaseModel):
    failure_kind: FailureKind
    action: Literal["retry_after_reobserve", "ask_user", "abort"]
    reason: str


def decide_recovery(
    failure_kind: FailureKind,
    *,
    idempotent: bool,
    external_side_effect: bool,
    retry_count: int = 0,
    max_retries: int = 1,
) -> RecoveryDecision:
    """Never silently repeat non-idempotent or external-side-effect actions."""
    if failure_kind == FailureKind.CANCELLED:
        return RecoveryDecision(
            failure_kind=failure_kind,
            action="abort",
            reason="Task cancelled by user.",
        )

    if failure_kind in (
        FailureKind.AMBIGUITY,
        FailureKind.PERMISSION_DENIED,
        FailureKind.UNEXPECTED_MODAL,
        FailureKind.PARTIAL_COMPLETION,
        FailureKind.UNKNOWN_EXTERNAL_STATE,
    ):
        return RecoveryDecision(
            failure_kind=failure_kind,
            action="ask_user",
            reason=f"Unsafe to auto-recover from {failure_kind.value}; user input required.",
        )

    if external_side_effect or not idempotent:
        return RecoveryDecision(
            failure_kind=failure_kind,
            action="ask_user",
            reason="Action is non-idempotent or has external side effects; refusing automatic retry.",
        )

    if retry_count < max_retries and failure_kind in (
        FailureKind.STALE_EVIDENCE,
        FailureKind.MISSING_TARGET,
        FailureKind.TIMEOUT,
    ):
        return RecoveryDecision(
            failure_kind=failure_kind,
            action="retry_after_reobserve",
            reason=f"Safe idempotent retry ({retry_count + 1}/{max_retries}) after fresh re-observation.",
        )

    return RecoveryDecision(
        failure_kind=failure_kind,
        action="ask_user",
        reason=f"Retry budget exhausted or non-retryable failure ({failure_kind.value}).",
    )
