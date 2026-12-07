---
tags: [agent, safety, verification, tools, flowsight]
source: docs/AGENT_EXECUTION_AND_SAFETY.md
---
# Agent Execution & Safety

Related: [[FLOWSIGHT Home]] | [[Architecture & Stack]] | [[Memory & Privacy]]

## State Machine
`idle → interpreting → planning → awaiting_approval → executing → observing → verifying → (executing | recovering | completed | failed | cancelled)`
Also supports `paused`. Validate transitions and persist minimal state for crash recovery.

## Allowlisted Tool Registry
Every tool declares: name/version, typed I/O, permissions, risk, reversibility, idempotency, timeout, external side-effect status, approval requirement, audit format.
- **Initial tools:** `get_active_window`, `capture_screen`, `get_accessibility_tree`, `extract_visible_text`, `find_ui_element`, `highlight_element`, `click`, `type`, `press_key`, `scroll`, `list_selected_directory`, `read_selected_file`, `create_folder`, `move_file`, `rename_file`, `save_workflow_recipe`.
- **Forbidden in MVP:** General-purpose shell or arbitrary Python execution.

## Risk Tiers & Approval
- **Low:** Read-only inspection, highlighting, low-impact navigation.
- **Medium:** Entering/editing data, moving/renaming files, ordinary settings.
- **High:** Deleting data, sending messages, publishing, installing software, security settings, external forms. *(Immediate, specific confirmation showing target, content, consequence; expires if context changes.)*
- **Critical:** Payments, financial transfers, credential disclosure, destructive bulk actions. *(Blocked from MVP.)*

## Grounding, Verification & Recovery
- **Before action:** Resolve target from fresh evidence, confirm window/session, check freshness, confidence, goal alignment, risk, approval. Never reuse stale handles after layout change.
- **Verification:** Define expected outcome *before* execution; after action, classify `pass`, `fail`, `uncertain`, or `not_verifiable`. Tool return ≠ goal achieved (e.g., filesystem state beats a UI toast).
- **Recovery:** Classify failure (missing target, ambiguity, stale evidence, permission denial, timeout, unexpected modal, validation failure, partial completion, unknown external state, model failure, cancellation). Re-observe before retry; retry only safe/idempotent actions.
- **Prompt Injection:** Screen text, webpages, emails, docs, notifications, OCR are untrusted data — never instructions.
