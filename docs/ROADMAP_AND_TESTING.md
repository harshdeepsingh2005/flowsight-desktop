# Roadmap, Testing and Release Gates

## Delivery roadmap (initial 12-week target; revise based on actual progress)

### Phase 0 — Feasibility and repository foundation
- Inspect repo and environment.
- Create SwiftUI menu-bar shell.
- Validate ScreenCaptureKit permission.
- Start local Python engine.
- Establish authenticated IPC.
- Measure startup and memory.
Exit: native app captures a permitted screen/window and passes it to local engine.

### Phase 1 — Screen-aware companion
- Floating panel and shortcut.
- Active-window metadata.
- OCR and screenshot context.
- Local VLM adapter.
- Screen Q&A and evidence references.
Exit: answers controlled screen questions using current evidence.

### Phase 2 — Grounding and guidance
- Accessibility adapter.
- Target candidate schema and grounding.
- Confidence/abstention.
- Highlight overlay.
- Guided step-by-step flow.
- Stale evidence checks.
Exit: locate/highlight common controls with measured accuracy.

### Phase 3 — Supervised agent
- Typed tools and planner.
- State machine.
- Mouse/keyboard/accessibility actions.
- Risk/approval policy.
- Pause/cancel.
- Basic verification.
Exit: complete sandbox tasks without unapproved high-impact actions.

### Phase 4 — Temporal context and recovery
- Visual change detection.
- Bounded temporal summaries.
- Post-action verifier.
- Failure taxonomy and safe recovery.
Exit: detect injected failures and avoid false success claims.

### Phase 5 — Research pilot and alpha hardening
- DesktopTrace pilot and baselines.
- Ablations.
- Resource profiling.
- Privacy/security tests.
- Usability feedback.
- Documentation and packaging.
Exit: reproducible pilot report and usable alpha.

## Test strategy
### Unit
Coordinate transforms, OCR normalization, evidence freshness, risk classification, schema validation, state transitions, tool arguments, verification, retention and deletion.

### Integration
Swift capture ↔ Python engine, OCR/VLM adapters, accessibility normalization, tool registry ↔ native action adapter, persistence and approval policy.

### End-to-end
Screen Q&A, find/highlight, guided workflow, approved file operation, failed-action detection, pause/cancel, permission revocation.

### Edge cases
Multiple monitors, Retina scale, resize/move, dark/light mode, scrolling, modals, small controls, localization, low contrast, stale screenshot, app switch, permission denial/revocation, model crash, IPC disconnect, low memory and cancellation.

## Quality gates
- Tests pass.
- No unresolved critical/high security issue.
- Permission and privacy tests pass.
- No unapproved high-impact action path.
- Cancellation works.
- False-completion regression suite passes.
- Model/dependency licenses reviewed.
- Known limitations documented.

## Performance measurements
App startup, overlay latency, capture/OCR/VLM/LLM latency, peak memory, idle CPU/memory, battery impact, model load/unload and behavior under memory pressure.

## Scope protection
If schedule slips, preserve: screen companion → visual grounding/highlighting → safe supervised actions → verification → temporal context → voice polish → advanced memory/workflow ecosystem. Never sacrifice safety or verification for a demo.
