---
tags: [memory, privacy, security, sqlite, flowsight]
source: docs/MEMORY_AND_PRIVACY.md
---
# Memory & Privacy

Related: [[FLOWSIGHT Home]] | [[Architecture & Stack]] | [[Agent Execution & Safety]]

## Four Memory Classes
1. **Ephemeral session:** Current task, app/window, recent transitions, plan, verification state (cleared at session end unless saved).
2. **Task history:** Title, time, status, step summaries, approvals, verification results (no raw screen images by default).
3. **User-approved memory:** Preferences, frequent directories, explicitly saved workflow context (inspectable, editable, deletable).
4. **Workflow recipes:** Semantic steps, parameters, tools, permissions, expected outcomes (never rely solely on coordinates).

## SQLite Persistence
Tables: `sessions`, `tasks`, `task_steps`, `tool_invocations`, `evidence_metadata`, `verification_results`, `memory_items`, `workflow_recipes`, `model_registry`, `settings`, `diagnostic_events`.
- Use migrations, transactions, foreign keys, UTC timestamps. Avoid large image blobs in SQLite.

## Data Minimization & Security
- Raw frames/audio ephemeral by default; redact credentials from logs; no sensitive screen content in vector memory.
- Secrets in **macOS Keychain**; no unauthenticated local IPC; defend against path traversal & symlink escapes; no hidden capture; no remote transmission by default.
- Native macOS permission flows only.

## Release Blockers
Unapproved high-impact actions, hidden capture, unauthenticated IPC, unbounded filesystem access, or unhandled cancellation.
