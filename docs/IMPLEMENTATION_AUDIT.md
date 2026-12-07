# FLOWSIGHT Desktop — Implementation Audit (Phase A)

**Date:** 2026-12-07  
**Baseline Verified:** `pytest` **24/24 passed** (`0.30s`), `FlowsightCoreCheck` **passed** (`startup=219ms`, `engine_rss=37.33MiB`), `ollama` running at `127.0.0.1:11434` (local `qwen2.5-coder:7b-instruct-q4_K_M` text-only; no local vision model pulled yet).

---

## Component Classification & Findings

### 1. Native SwiftUI Shell & Packaging
- **Files:** `apps/macos/Package.swift`, `apps/macos/Sources/FlowsightShell/FlowsightApp.swift`, `scripts/package_app.sh`
- **Status:** **Partially implemented**
- **Existing behavior:** MenuBarExtra + floating window, Companion/Guided/Agent modes, ad-hoc signed `FLOWSIGHT.app` bundle.
- **Problem:** Missing explicit capture-active / model-local-vs-remote / active-window indicators, no global shortcut, no task progress/verification timeline view, and no interactive native UI execution feedback.
- **Required correction:** Add clear status indicators (active app/window, capture state, local-only vs fallback model status, verification status) and optional global hotkey if clean.
- **Tests needed:** `FlowsightCoreCheck` schema/IPC checks + packaged bundle signature verification.

### 2. Screenshot-to-VLM Pipeline
- **Files:** `apps/macos/Sources/FlowsightShell/FlowsightApp.swift`, `engine/src/flowsight_engine/server.py`, `engine/src/flowsight_engine/vlm.py`
- **Status:** **Partially implemented**
- **Existing behavior:** `ScreenCaptureService` captures PNG `imageBase64` in `CaptureFramePayload`, but `askScreen()` in `FlowsightApp.swift` only sends `ocrTexts` to `ask_screen`, and `server.py` never passes `image_base64` or stores transient frames by `frame_id`.
- **Problem:** Real screenshots do not reach `OllamaLocalProvider.ask_screen()`. No transient in-memory `FrameStore` with TTL/eviction exists. `vlm.py` does not distinguish `vlm_grounded`, `ocr_grounded`, `ax_grounded`, or `combined_evidence` responses, nor does it reject remote `:cloud` models by default.
- **Required correction:** Implement `FrameStore` (in-memory, unique `frame_id`, strict TTL, size/dimension validation, auto-purge), wire `capture_frame` → `frame_id` → `ask_screen` with real image bytes, enforce local-only model selection, and tag response provenance (`grounding_mode`).
- **Tests needed:** Mock VLM verifying image bytes received, capture-to-VLM integration test, TTL expiration test, oversized image rejection, and non-persistence verification.

### 3. Screen Capture & Visual Grounding
- **Files:** `apps/macos/Sources/FlowsightShell/ScreenCaptureService.swift`, `AccessibilityService.swift`, `HighlightOverlayWindow.swift`, `engine/src/flowsight_engine/grounding.py`
- **Status:** **Partially implemented**
- **Existing behavior:** `ScreenCaptureService` grabs `content.displays.first` (arbitrary display) and leaves `windowTitle = ""` / `windowId = nil`. `HighlightOverlayWindow` uses `NSScreen.main`. `AccessibilityService` traverses frontmost app without window-level scoping.
- **Problem:** Breaks on multi-display setups, negative display origins, and non-main displays. Pre-action target validation does not verify window focus/movement or target persistence.
- **Required correction:** Identify active display from frontmost window frame, extract `windowId` & `windowTitle` via `SCShareableContent` / `CGWindowListCopyWindowInfo`, scope AX to focused window, centralize coordinate transforms (including negative origins & Retina scaling) in `coordinates.py` / `CoordinateMapper.swift`, and add pre-action target re-validation.
- **Tests needed:** Retina scale, multi-display, negative origin, window movement, display change, stale evidence, wrong focus, and ambiguous target tests.

### 4. Native macOS Computer-Use Action Adapter
- **Files:** *(Missing)*
- **Status:** **Missing**
- **Existing behavior:** Only sandboxed filesystem tools exist; no native UI click/type/key/scroll/focus actions.
- **Problem:** Agent cannot perform supervised UI actions on macOS.
- **Required correction:** Implement typed `NativeAction` schema (`action_id`, `target_app`, `target_window`, `target_element`, `coordinates`, `params`, `evidence_id`, `confidence`, `timestamp`, `requires_approval`, `expected_result`) and Swift `NativeActionExecutor` using `AXUIElement` + `CGEvent` (no shell/AppleScript shortcuts) with full pre-action safety checks.
- **Tests needed:** Action schema validation, ambiguous target refusal, stale evidence refusal, wrong-window refusal, non-idempotent retry refusal.

### 5. Closed-Loop Agent & Independent Verification
- **Files:** `engine/src/flowsight_engine/agent.py`
- **Status:** **Partially implemented**
- **Existing behavior:** `SupervisedAgentSession` has a state machine and `verify_step_outcome` for filesystem tools, but lacks `CREATED` / `UNCERTAIN` states, does not integrate before/after temporal observation around every step, and has no UI/window verification.
- **Problem:** Cannot run closed-loop UI + filesystem tasks or report `partial_success` / `uncertain` across multi-step plans with independent UI state verification.
- **Required correction:** Align state machine (`CREATED`, `OBSERVING`, `PLANNING`, `AWAITING_APPROVAL`, `EXECUTING`, `VERIFYING`, `RECOVERING`, `COMPLETED`, `FAILED`, `CANCELLED`, `UNCERTAIN`), decouple `verifier.py` (filesystem + UI + window + expected-vs-actual comparison + structured task report), and integrate temporal before/after checks into every step.
- **Tests needed:** Closed-loop execution, verification failure, partial completion, uncertain outcome, and cancellation tests.

### 6. Filesystem Sandbox Hardening
- **Files:** `engine/src/flowsight_engine/tools.py`
- **Status:** **Unsafe or requiring redesign** (for production edge cases)
- **Existing behavior:** `resolve_sandboxed_path` checks `is_relative_to(root)`, but `server.py` accepts `sandbox_root` directly from the IPC request payload (`agent_plan` / `agent_plan_goal`)! `shutil.move` and `src.rename(dst)` clobber existing files silently.
- **Problem:** Client/untrusted payload can specify arbitrary `sandbox_root` (e.g. `/` or `~`), `move_file`/`rename_file` silently overwrite existing destinations, and there is no TOCTOU revalidation or `O_NOFOLLOW` / atomic guard.
- **Required correction:** Configure approved sandbox roots server-side (default `/tmp/flowsight-sandbox`, reject any root outside approved list), enforce no-clobber by default (require explicit `overwrite=True` + approval), revalidate paths immediately before execution, and handle partial/collision failures.
- **Tests needed:** Disallowed sandbox root rejection, `..` traversal, symlink escape, collision/no-clobber, explicit overwrite, and partial failure tests.

### 7. IPC & Security Hardening
- **Files:** `engine/src/flowsight_engine/server.py`, `ipc_schema.py`, `apps/macos/Sources/FlowsightCore/UnixSocketClient.swift`
- **Status:** **Implemented but insufficiently tested**
- **Existing behavior:** `0600` Unix socket, `hmac.compare_digest` token auth, 16 MiB message cap, schema version check.
- **Problem:** `server.py` blindly unlinks `socket_path` on startup even if another live engine owns it; no `request_id` replay/duplicate detection for non-idempotent actions; no JSON nesting depth limit; no `session_id` binding to the server session; `auth_token` or sensitive payload fields are not explicitly redacted in error/diagnostic paths.
- **Required correction:** Probe existing socket before unlinking (refuse if active instance responds), bind `session_id` + deduplicate `request_id`s (reject replays of non-idempotent actions), enforce JSON max depth (e.g. 32), validate socket ownership (`uid`), and redact sensitive fields in logs.
- **Tests needed:** Replay protection, duplicate `request_id`, deep JSON nesting rejection, active-socket protection, and log redaction tests.

### 8. Structured Planner & Temporal Intelligence
- **Files:** `engine/src/flowsight_engine/planner.py`, `temporal.py`
- **Status:** **Partially implemented**
- **Existing behavior:** `planner.py` falls back to `create_folder` for *any* unknown text! `temporal.py` is isolated from `agent.py` and `FlowsightApp.swift`.
- **Problem:** Arbitrary unknown requests silently become `create_folder` instead of rejecting unsupported operations or asking clarifying questions; temporal before/after transitions are not used during agent verification.
- **Required correction:** Return structured `PlanResult` (`ready` | `needs_clarification` | `unsupported`), reject unsupported requests cleanly, and integrate `TemporalTimeline` before/after comparison into every closed-loop agent step.
- **Tests needed:** Unsupported request rejection, clarification request, and temporal before/after transition verification tests.

### 9. Research Evaluation & M4 Performance Profiling
- **Files:** `engine/src/flowsight_engine/pilot.py`, `reports/pilot_report.json`
- **Status:** **Implemented but insufficiently tested** (engineering smoke test only)
- **Existing behavior:** 24 deterministic synthetic tasks.
- **Problem:** No literature review (15–25 works), no formal evaluation protocol/ablations covering VLM-only vs OCR+AX+VLM+Temporal, no instrumented test-app harness, and no real Apple M4 memory/latency/CPU/storage profiling with a loaded model.
- **Required correction:** Build `research/LITERATURE_REVIEW.md`, `research/EVALUATION_PROTOCOL.md`, `research/EXPERIMENT_RESULTS.md`, expand benchmark harness (`benchmark.py`), and run real M4 resource benchmarks (`docs/M4_PERFORMANCE_REPORT.md`).
