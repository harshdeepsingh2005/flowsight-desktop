"""Multimodal UI target grounding (AX + OCR fusion), freshness checks, and guided steps."""

from __future__ import annotations

from datetime import datetime, timezone
from difflib import SequenceMatcher

from .coordinates import bounds_drift_distance, to_display_points
from .ipc_schema import (
    AXElement,
    Bounds,
    CoordinateSpace,
    GroundTargetPayload,
    GuidedStep,
    OCRBox,
    PlanGuidancePayload,
    TargetCandidate,
)

MIN_CONFIDENCE_THRESHOLD = 0.45
AMBIGUITY_MARGIN = 0.10


def _text_similarity(query: str, text: str) -> float:
    q = query.strip().lower()
    t = text.strip().lower()
    if not q or not t:
        return 0.0
    if q == t:
        return 1.0
    if q in t:
        return 0.85 + 0.1 * (len(q) / len(t))
    return SequenceMatcher(None, q, t).ratio() * 0.8


def _iou(a: Bounds, b: Bounds) -> float:
    ax1, ay1, ax2, ay2 = a.x, a.y, a.x + a.width, a.y + a.height
    bx1, by1, bx2, by2 = b.x, b.y, b.x + b.width, b.y + b.height
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    union = (a.width * a.height) + (b.width * b.height) - inter
    return inter / union if union > 0 else 0.0


def ground_target(
    req: GroundTargetPayload,
    now: datetime | None = None,
) -> dict:
    """Rank AX + OCR candidates in display_points and abstain when stale or ambiguous."""
    current_time = now or datetime.now(timezone.utc)
    captured_at = req.captured_at
    if captured_at.tzinfo is None:
        captured_at = captured_at.replace(tzinfo=timezone.utc)

    age_seconds = (current_time - captured_at).total_seconds()
    if age_seconds > req.max_age_seconds:
        return {
            "status": "stale",
            "age_seconds": round(age_seconds, 2),
            "selected": None,
            "candidates": [],
            "reason": f"Evidence is {age_seconds:.1f}s old (max {req.max_age_seconds:.1f}s). Re-capture required.",
        }

    scored: list[TargetCandidate] = []

    # 1. Score Accessibility elements (and boost if corroborated by overlapping OCR)
    ocr_dp = [
        (
            idx,
            box,
            to_display_points(box.bounds, req.display_scale, req.display_origin_x, req.display_origin_y),
        )
        for idx, box in enumerate(req.ocr_boxes)
    ]

    for ax in req.ax_elements:
        label = ax.title or ax.value or ax.role
        sim = max(_text_similarity(req.query, ax.title), _text_similarity(req.query, ax.value))
        if sim < 0.25:
            continue
        ax_dp = to_display_points(ax.bounds, req.display_scale, req.display_origin_x, req.display_origin_y)
        evidence_ids = [f"ax:{ax.element_id}"]

        ocr_boost = 0.0
        for idx, box, box_dp in ocr_dp:
            if _iou(ax_dp, box_dp) > 0.15 and _text_similarity(req.query, box.text) >= 0.4:
                ocr_boost = 0.12
                evidence_ids.append(f"ocr:{idx}")
                break

        conf = min(1.0, sim * 0.9 + ocr_boost + (0.05 if ax.enabled else -0.05))
        scored.append(
            TargetCandidate(
                candidate_id=f"cand-ax-{ax.element_id}",
                label=label,
                element_type=ax.role,
                bounds=ax_dp,
                evidence_ids=evidence_ids,
                confidence=round(conf, 3),
                timestamp=captured_at,
                ambiguity_status="clear",
            )
        )

    # 2. Score OCR boxes not already covered by a strong AX match
    for idx, box, box_dp in ocr_dp:
        sim = _text_similarity(req.query, box.text)
        if sim < 0.35:
            continue
        already_covered = any(_iou(c.bounds, box_dp) > 0.35 for c in scored)
        if already_covered:
            continue
        conf = min(1.0, sim * 0.85 * (0.5 + 0.5 * box.confidence))
        scored.append(
            TargetCandidate(
                candidate_id=f"cand-ocr-{idx}",
                label=box.text,
                element_type="ocr_text",
                bounds=box_dp,
                evidence_ids=[f"ocr:{idx}"],
                confidence=round(conf, 3),
                timestamp=captured_at,
                ambiguity_status="clear",
            )
        )

    scored.sort(key=lambda c: c.confidence, reverse=True)
    top_candidates = scored[:5]

    if not top_candidates or top_candidates[0].confidence < MIN_CONFIDENCE_THRESHOLD:
        return {
            "status": "abstained",
            "age_seconds": round(age_seconds, 2),
            "selected": None,
            "candidates": [c.model_dump(mode="json") for c in top_candidates],
            "reason": "No target matched with sufficient confidence.",
        }

    if len(top_candidates) >= 2 and (top_candidates[0].confidence - top_candidates[1].confidence) < AMBIGUITY_MARGIN:
        for c in top_candidates[:2]:
            c.ambiguity_status = "ambiguous"
        return {
            "status": "ambiguous",
            "age_seconds": round(age_seconds, 2),
            "selected": None,
            "candidates": [c.model_dump(mode="json") for c in top_candidates],
            "reason": "Multiple plausible UI targets found; user clarification required.",
        }

    return {
        "status": "clear",
        "age_seconds": round(age_seconds, 2),
        "selected": top_candidates[0].model_dump(mode="json"),
        "candidates": [c.model_dump(mode="json") for c in top_candidates],
        "reason": "Grounded target from current AX/OCR evidence.",
    }


def validate_target_before_action(
    *,
    prior_candidate: TargetCandidate,
    fresh_observation: GroundTargetPayload,
    expected_app: str,
    expected_window_title: str = "",
    max_drift_points: float = 12.0,
    now: datetime | None = None,
) -> dict:
    """Re-validate target existence, app/window focus, freshness, and position stability before acting."""
    if fresh_observation.app_name != expected_app:
        return {
            "valid": False,
            "reason": f"wrong_focus: expected app '{expected_app}', observed '{fresh_observation.app_name}'.",
        }
    if expected_window_title and fresh_observation.window_title and fresh_observation.window_title != expected_window_title:
        return {
            "valid": False,
            "reason": f"wrong_window: expected '{expected_window_title}', observed '{fresh_observation.window_title}'.",
        }

    regrounded = ground_target(fresh_observation, now=now)
    if regrounded["status"] != "clear" or not regrounded.get("selected"):
        return {
            "valid": False,
            "reason": f"target_not_clear: {regrounded['status']} — {regrounded.get('reason', '')}",
        }

    fresh_cand = TargetCandidate.model_validate(regrounded["selected"])
    drift = bounds_drift_distance(prior_candidate.bounds, fresh_cand.bounds)
    if drift > max_drift_points:
        return {
            "valid": False,
            "reason": f"target_moved: drifted {drift:.1f}pt (max {max_drift_points:.1f}pt).",
            "fresh_candidate": fresh_cand.model_dump(mode="json"),
        }

    return {
        "valid": True,
        "reason": "Target verified fresh, focused, and stable.",
        "fresh_candidate": fresh_cand.model_dump(mode="json"),
    }


def build_guided_plan(req: PlanGuidancePayload) -> list[GuidedStep]:
    """Build a bounded, inspectable step-by-step guided workflow from current screen context."""
    # Extract likely interactive target labels from AX/OCR to ground step 2
    candidate_labels = [el.title for el in req.ax_elements if el.title.strip()]
    if not candidate_labels:
        candidate_labels = [box.text for box in req.ocr_boxes if box.text.strip()]

    matched = [lbl for lbl in candidate_labels if _text_similarity(req.goal, lbl) >= 0.35]
    primary_target = matched[0] if matched else None

    steps = [
        GuidedStep(
            step_number=1,
            instruction=f"Confirm you are in {req.app_name} and verify the current window matches your goal: '{req.goal}'.",
            target_query=None,
            requires_user_action=True,
        ),
        GuidedStep(
            step_number=2,
            instruction=(
                f"Locate and review the highlighted control '{primary_target}'."
                if primary_target
                else f"Identify the target control for '{req.goal}' on screen (or refine your query)."
            ),
            target_query=primary_target,
            requires_user_action=True,
        ),
        GuidedStep(
            step_number=3,
            instruction="Perform the action and verify the resulting UI state before proceeding.",
            target_query=None,
            requires_user_action=True,
        ),
    ]
    return steps
