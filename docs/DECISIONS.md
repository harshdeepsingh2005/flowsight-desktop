# Locked Decisions and Open Questions

## Locked project direction
- Working name: FLOWSIGHT Desktop (provisional; check name/trademark availability).
- Product experience: Clicky-like screen-aware desktop companion.
- Platform: macOS first.
- Deployment: local-first.
- Autonomy: companion, guided and supervised agent modes.
- Core pillars: computer vision, LLM/VLM reasoning and agentic AI.
- Research direction: temporal context, multimodal grounding, outcome verification and local resource constraints.
- Recommended architecture: Swift/SwiftUI native shell plus Python AI engine.

## Recommended defaults
- On-demand capture by default.
- Continuous capture only as an explicit, visibly indicated opt-in.
- Push-to-talk rather than always-listening microphone.
- Local OCR and local inference.
- No cloud API required for core operation.
- No unrestricted shell tool in MVP.
- No automatic payments, purchases, publishing or external messages.
- Raw screen/audio ephemeral by default.
- User-approved memory only.

## Validate during feasibility phase
1. Minimum supported macOS version.
2. Exact IPC mechanism.
3. Local model runtime and checkpoints.
4. Whether local speech recognition fits memory/latency.
5. Packaging, signing and notarization.
6. Selected-window vs full-display capture for MVP.
7. Initial supported applications and test environments.

## Research questions to resolve with evidence
- Does temporal context improve grounding/task-state recognition?
- Does visual/accessibility fusion outperform either modality alone?
- Does verification reduce false success?
- Can useful performance fit 16 GB unified memory?
- What gap remains after comparison with current GUI/macOS benchmarks?

## Never assume
- Product name is available.
- Research contribution is novel.
- Model fits based on parameter count alone.
- macOS exposes all UI elements in all apps.
- Visual success banner proves backend success.
- Remote processing is acceptable without explicit approval.

## Decision record template
Decision ID, date, context, options, decision, rationale, consequences and revisit trigger.
