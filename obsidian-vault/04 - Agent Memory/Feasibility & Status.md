---
tags: [status, feasibility, audit, flowsight]
updated: 2026-12-07
---
# Feasibility & Status

Related: [[FLOWSIGHT Home]] | [[Roadmap & Testing]] | [[Decisions & Open Questions]]

## Current Workspace State (2026-12-07)
- **Repository:** `/Volumes/SANDISK USB/FLOWSIGHT_Project_Spec` (`https://github.com/harshdeepsingh2005/flowsight-desktop`, branch `main`)
- **Hardware:** Apple M4, 16 GB unified memory, macOS 27.0 (`arm64`), Swift 6.3.3, Python 3.11.9.

## Completed & Verified Foundations
- **Phase A (Audit):** `docs/IMPLEMENTATION_AUDIT.md` — full component audit completed.
- **Phase B (Screenshot-to-VLM):** `frame_store.py` (in-memory `TransientFrameStore`, 30s TTL, PNG/JPEG header + 12 MiB size validation, no disk persistence), `vlm.py` (`OllamaLocalProvider` rejects `-cloud`/`:cloud` remote models; `OfflineEvidenceProvider` sets `image_analyzed=False`), `ask_screen` wired from SwiftUI -> `capture_frame` -> `ask_screen`.
- **Phase C (Capture & Grounding):** `ScreenCaptureService.swift` selects active window (`windowId`, `windowTitle`) and intersecting `SCDisplay` + matching `NSScreen.backingScaleFactor`; `AccessibilityService.swift` scopes to `kAXFocusedWindowAttribute`; `coordinates.py` centralizes `screenshot_pixels`/`window_relative`/`display_points` (including negative origins); `validate_target_before_action()` checks focus, freshness, and drift.
- **Phase D (Native Action Adapter):** `NativeActionExecutor.swift` + `NativeActionRequest` (`click`, `double_click`, `right_click`, `type_text`, `press_key`, `shortcut`, `scroll`, `focus_window`, `wait_for_transition`) with pre-action AX trust, confidence, freshness, and focus checks.
- **Phase E/F/I (Closed-Loop Agent, Verifier & Planner):** `agent.py` (`CREATED`/`OBSERVING`/`PLANNING`/`AWAITING_APPROVAL`/`EXECUTING`/`VERIFYING`/`RECOVERING`/`UNCERTAIN`/`COMPLETED`/`FAILED`/`CANCELLED`), `verifier.py` (filesystem + UI before/after verification + `TaskReport`), `planner.py` (`PlanResult` rejects unsupported/shell/payment requests and asks for clarification).
- **Phase G/H (Filesystem & IPC Security):** Server-side `approved_sandbox_roots` enforcement, no-clobber default on move/rename, symlink/traversal/TOCTOU guards; active-socket probe before unlinking, `session_id` binding, `request_id` replay protection, `MAX_JSON_DEPTH=32`, and `redact_payload()`.
- **Phase J/K/L (UX, Evaluation & M4 Profiling):** Live observed app/model/permission status in `FlowsightApp.swift`; `research/LITERATURE_REVIEW.md` (18 works), `EVALUATION_PROTOCOL.md`, `EXPERIMENT_RESULTS.md`; `docs/M4_PERFORMANCE_REPORT.md` (`startup=226ms`, `engine_rss=37.52MiB`, `FLOWSIGHT.app=1.2MB`, `venv=49MB`).

## Latest Test Results (2026-12-07)
- `pytest -v`: **39/39 passed** in `0.38s`
- `FlowsightCoreCheck`: **Passed** (`startup=226ms`, `engine_rss=37.52MiB`, live Phase 3 Agent IPC + filesystem verification)
- `scripts/package_app.sh`: Built and ad-hoc signed `build/FLOWSIGHT.app` (`9.83s`)

## Remaining Gaps & Next Actions
- [ ] Pull a local vision model (`ollama pull qwen2.5vl:3b`) and benchmark live VLM latency + peak M4 memory.
- [ ] Run interactive GUI verification of `NativeActionExecutor` with Accessibility permission enabled.
- [ ] Expand DesktopTrace from the 24-task engineering smoke pilot to live instrumented-app multi-run ablations.
