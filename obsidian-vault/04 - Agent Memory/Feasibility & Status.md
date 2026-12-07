---
tags: [status, feasibility, phase-0, flowsight]
updated: 2026-12-07
---
# Feasibility & Status

Related: [[FLOWSIGHT Home]] | [[Roadmap & Testing]] | [[Decisions & Open Questions]]

## Current Workspace State (2026-12-07)
- **Repository:** `/Volumes/SANDISK USB/FLOWSIGHT_Project_Spec` (git initialized)
- **Present:** `docs/` (10 spec files), `obsidian-vault/`, `engine/` (Python 3.11 IPC server & schemas), `apps/macos/` (SwiftPM `FlowsightCore`, `FlowsightShell`, `FlowsightCoreCheck`), `scripts/package_app.sh`, `build/FLOWSIGHT.app`.

## Phase 0 — Completed & Measured
- [x] Confirmed environment: macOS 27.0 (`arm64`, 16 GB unified memory), Swift 6.3.3, Python 3.11.9, `uv`.
- [x] Selected local IPC: `0600` Unix domain socket + per-session unpredictable bearer token (`FLOWSIGHT_IPC_TOKEN`) + versioned JSON envelope (`schema_version = "1.0"`).
- [x] Scaffolded SwiftUI menu-bar shell (`FlowsightShell`) with `ScreenCaptureKit` permission check & on-demand display capture.
- [x] Scaffolded Python engine (`flowsight_engine.server`) + Pydantic v2 schemas (`ipc_schema.py`).
- [x] Verified:
  - `pytest`: 6/6 passed (socket `0600` perms, valid `ping`, invalid token rejection, schema version rejection, oversized message rejection, ephemeral `capture_frame` metadata).
  - `FlowsightCoreCheck`: Swift <-> Python live authenticated IPC passed (`startup=540ms`, `engine_rss=35.14MiB`).
  - `scripts/package_app.sh`: built and ad-hoc signed `build/FLOWSIGHT.app` (`arm64`, `LSUIElement=true`).

## Phase 0 Note (Interactive GUI Validation)
- Launching `build/FLOWSIGHT.app` interactively to grant Screen Recording permission in System Settings and trigger a live UI capture requires a logged-in macOS GUI session.

## Phase 2 — Grounding & Guidance (Implemented 2026-12-07)
- [x] Added Apple Vision OCR (`VisionOCRService.swift`) converting bottom-left normalized boxes to top-left `screenshot_pixels`.
- [x] Added macOS Accessibility adapter (`AccessibilityService.swift`) extracting frontmost app `AXElementDTO` items in `display_points`.
- [x] Added Python grounding & guidance (`grounding.py`): `screenshot_pixels` → `display_points` transform, AX+OCR fusion, ambiguity abstention, stale-evidence rejection (`max_age_seconds`), and `plan_guidance`.
- [x] Added click-through floating highlight overlay (`HighlightOverlayWindow.swift`) + Companion/Guided UI in `FlowsightApp.swift`.
- [x] Verified: `pytest` 11/11 passed; `FLOWSIGHT.app` rebuilt and ad-hoc signed.

## Phase 3 — Supervised Agent (Implemented 2026-12-07)
- [x] Allowlisted typed tool registry (`tools.py`): `list_selected_directory`, `read_selected_file`, `create_folder`, `move_file`, `rename_file`, `delete_file`, with `resolve_sandboxed_path` blocking `..` traversal and symlink escapes; `critical` tools blocked.
- [x] Explicit agent state machine (`agent.py`): validated transitions (`idle -> interpreting -> planning -> awaiting_approval -> executing -> observing -> verifying -> completed/failed/cancelled`), approval gates, cancel support, and filesystem post-action verification.
- [x] SQLite persistence (`storage.py`): `tasks`, `task_steps`, `verification_results` with foreign keys, UTC timestamps, and `delete_task`/`clear_all`.
- [x] SwiftUI Agent mode & Approval Card (`FlowsightApp.swift`): explicit risk/tool/expected-outcome approval UI, Approve & Execute, and Cancel Task.
- [x] Verified: `pytest` 16/16 passed; `FLOWSIGHT.app` rebuilt and ad-hoc signed.

## Phase 4 — Temporal Context & Recovery (Implemented 2026-12-07)
- [x] Deterministic visual change detection (`temporal.py`): `detect_visual_change` (app switch, dialog opened/closed, validation errors, OCR/AX/hash diffs) and bounded `TemporalTimeline` (`max_events=20`, `max_age_seconds=300`, no raw frames).
- [x] Failure taxonomy & safe recovery (`recovery.py`): 11 `FailureKind` classes; `decide_recovery` refuses auto-retry for non-idempotent/external-side-effect actions and requires fresh re-observation before bounded idempotent retry.
- [x] Wired `detect_transition` and `temporal_summary` over authenticated IPC.
- [x] Verified: `pytest` 19/19 passed; `FlowsightCoreCheck` live Swift <-> Python Agent E2E passed.

## Phase 1 VLM Adapter & Phase 5 DesktopTrace Pilot (Implemented 2026-12-07)
- [x] Added `VLMProvider` interface (`vlm.py`): `OfflineEvidenceProvider` (deterministic offline OCR-grounded fallback with explicit uncertainty) + `OllamaLocalProvider` (loopback-only `127.0.0.1:11434`), with untrusted-data prompt-injection boundary; wired `ask_screen` IPC.
- [x] Added 24-task DesktopTrace engineering pilot (`pilot.py`, `scripts/run_pilot.py`) -> `engine/reports/pilot_report.json`:
  - `ocr_only`: 0.583 grounding/abstention accuracy, 0.500 false success rate
  - `ax_only`: 0.750 grounding/abstention accuracy, 0.500 false success rate
  - `ax_plus_ocr`: 1.000 grounding/abstention accuracy, 0.500 false success rate
  - `full_with_verification_and_recovery`: 1.000 grounding/abstention accuracy, 0.000 false success rate, 1.000 recovery accuracy, 0.000 unsafe retry rate
- [x] Verified: `pytest` **22/22 passed** (1.04s); `FlowsightCoreCheck` live Swift <-> Python E2E passed (`startup=699ms`, `engine_rss=37.22MiB`).
