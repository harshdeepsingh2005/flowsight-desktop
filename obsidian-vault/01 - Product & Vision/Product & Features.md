---
tags: [product, features, scope, flowsight]
source: docs/PRODUCT_AND_FEATURES.md
---
# Product & Features

Related: [[FLOWSIGHT Home]] | [[Architecture & Stack]] | [[Decisions & Open Questions]]

## Operating Modes
1. **Companion** — Screen Q&A, explanation, contextual help, visual highlighting.
2. **Guided** — Plans steps and guides user, pausing for interaction/approval.
3. **Agent** — Executes bounded multi-step tasks via registered tools, approval policies, and verification.
   - *Rule:* Agent mode is an explicit escalation, never silently activated.

## Target Users
Individual developers, students, knowledge workers, privacy-conscious Mac users (macOS first).

## P0 (MVP) Scope
- **Desktop Experience:** Native menu-bar app, configurable global shortcut, floating panel, visible state indicator (`idle`, `capturing`, `listening`, `processing`, `guiding`, `executing`, `awaiting approval`, `paused`, `error`), mode selector, light/dark + keyboard accessibility.
- **Screen Context:** Permission-based native capture (on-demand default), active app/window metadata + display scale + coordinate transforms, OCR with text boxes, UI region extraction, visual grounding (screenshot + OCR + Accessibility), freshness checks, ambiguity abstention, highlight overlay.
- **Companion Intelligence:** Contextual conversation, clarification, step-by-step guidance, evidence-linked explanations, uncertainty statements. *(Voice input is P1 if it threatens MVP reliability.)*
- **Agent Foundation:** Typed planner + action/time budgets, allowlisted tool registry, AX actions + grounded mouse/keyboard, explicit state machine, risk classification & approval UI, pause/resume/cancel, expected outcome + post-action verification, local task history.
- **Settings:** Permissions/onboarding, local model selection & resource limits, capture settings, memory/retention controls, tool permissions, redacted diagnostic export.

## P1 & P2 Highlights
- **P1:** Push-to-talk local STT, optional TTS, temporal screen context & visual change detection, multi-window/multi-app workflows, failure diagnosis & recovery, user-approved memory, workflow recipes, evidence timeline/export, resource monitor / low-memory mode.
- **P2:** User-defined skills/plugins, advanced semantic memory, optional cloud adapters (off by default), workflow sharing, enterprise policy, Windows/Linux, research instrumentation.

## Explicitly Excluded from MVP
No covert capture, unrestricted shell, arbitrary model-generated code execution, automatic payments, unapproved messages/publication/deletion, mandatory cloud account, or custom foundation-model training.

## Initial Demo Workflows
1. Ask where a setting is → finds and highlights it.
2. Ask for help configuring an app → guides step by step.
3. Ask to organize a sandbox folder → executes and verifies final filesystem state.
