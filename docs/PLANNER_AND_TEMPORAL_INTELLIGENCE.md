# Structured Planner & Temporal Intelligence (Phase I)

- **Structured Planner (`planner.py`):** `plan_sandbox_goal_structured()` returns `PlanResult` (`ready`, `needs_clarification`, or `unsupported`), rejecting shell/payment/messaging requests and asking for missing parameters instead of silently defaulting to `create_folder`.
- **Temporal Integration (`temporal.py`, `agent.py`):** `SupervisedAgentSession` records `FrameSnapshot` observations into `TemporalTimeline` and `verify_ui_outcome()` compares before/after states to detect silent failures.
