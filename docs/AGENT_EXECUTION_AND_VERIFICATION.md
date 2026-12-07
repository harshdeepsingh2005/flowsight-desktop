# Closed-Loop Agent Execution & Independent Verification (Phases E & F)

- **State Machine (`agent.py`):** Enforces valid transitions across `created`, `idle`, `interpreting`, `observing`, `planning`, `awaiting_approval`, `executing`, `verifying`, `recovering`, `paused`, `completed`, `failed`, `cancelled`, and `uncertain`.
- **Independent Verifier (`verifier.py`):**
  - `verify_filesystem_outcome`: checks real filesystem state after each step.
  - `verify_ui_outcome`: compares before/after `FrameSnapshot` transitions and expected UI text/app state.
  - `TaskReport`: distinguishes `completed`, `partial_success`, `failed`, `uncertain`, and `cancelled`.
