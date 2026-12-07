---
tags: [roadmap, testing, milestones, flowsight]
source: docs/ROADMAP_AND_TESTING.md
---
# Roadmap & Testing

Related: [[FLOWSIGHT Home]] | [[Feasibility & Status]] | [[Research & Benchmark]]

## Delivery Roadmap (12-Week Initial Target)
- **Phase 0 — Feasibility & Repo Foundation:** SwiftUI menu-bar shell, ScreenCaptureKit permission, local Python engine, authenticated IPC, startup/memory baseline. *Exit: captures permitted screen/window and passes to local engine.*
- **Phase 1 — Screen-Aware Companion:** Floating panel + shortcut, active-window metadata, OCR + screenshot context, local VLM adapter, screen Q&A with evidence refs.
- **Phase 2 — Grounding & Guidance:** AX adapter, target candidate schema & grounding, confidence/abstention, highlight overlay, guided step-by-step flow, stale evidence checks.
- **Phase 3 — Supervised Agent:** Typed tools & planner, state machine, mouse/keyboard/AX actions, risk/approval policy, pause/cancel, basic verification.
- **Phase 4 — Temporal Context & Recovery:** Visual change detection, bounded temporal summaries, post-action verifier, failure taxonomy & safe recovery.
- **Phase 5 — Research Pilot & Alpha Hardening:** DesktopTrace pilot & baselines, ablations, resource profiling, privacy/security tests, usability feedback, packaging.

## Quality Gates
Tests pass · No critical/high security issues · Permission/privacy tests pass · No unapproved high-impact action path · Cancellation works · False-completion regression suite passes · Licenses reviewed · Known limitations documented.

## Scope Protection Priority
Preserve in order if schedule slips: Screen companion → Visual grounding/highlighting → Safe supervised actions → Verification → Temporal context → Voice polish → Advanced memory/workflow ecosystem. *Never sacrifice safety or verification for a demo.*
