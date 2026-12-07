# Memory, Storage, Privacy and Security

## Memory classes
1. **Ephemeral session:** current task, app/window, recent transitions, plan and verification state. Clear at session end unless explicitly saved.
2. **Task history:** task title/time/status, step summaries, approvals and verification results. No raw screen image by default.
3. **User-approved memory:** preferences, frequently used directories and explicitly saved workflow context. Inspectable, editable and deletable.
4. **Workflow recipes:** semantic steps, parameters, tools, permissions and expected outcomes. Never rely only on recorded coordinates.

## Suggested SQLite tables
`sessions`, `tasks`, `task_steps`, `tool_invocations`, `evidence_metadata`, `verification_results`, `memory_items`, `workflow_recipes`, `model_registry`, `settings`, `diagnostic_events`.

Use migrations, transactions, foreign keys and UTC timestamps. Avoid large image blobs in SQLite.

## Data minimization
- Raw frames/audio ephemeral by default.
- Store summaries and metadata instead of full content.
- Redact credentials and sensitive strings from logs.
- Do not embed sensitive screen content in long-term vector memory.
- Persist only what is required and disclosed.
- Provide deletion of source records and derived embeddings/indexes.

## User controls
User can delete individual task, all task history, individual memory, all memory, workflow recipes and cached context; export selected reports; and clear model caches. Explain what is encrypted and what is not.

## Security requirements
- Store secrets in macOS Keychain.
- No unauthenticated local IPC.
- Restrict filesystem paths; defend against traversal and symlink escapes.
- No arbitrary shell in MVP.
- No hidden screen capture.
- No remote transmission of screen/audio/OCR/file content by default.
- Diagnostics redact sensitive payloads.
- Native permission flows only; never bypass macOS privacy controls.
- Optional network access must be disclosed and controllable.

## Threat model
Test malicious webpage prompt injection, malicious filenames/documents, accidental destructive clicks, stale coordinates, wrong display scale, spoofed confirmation banners, compromised IPC clients, model hallucination, log leakage, broad filesystem access, malicious model artifacts and dependency supply-chain issues.

## Release blockers
Unapproved high-impact actions, hidden capture, unauthenticated IPC, unbounded filesystem access, or unhandled cancellation are release blockers.
