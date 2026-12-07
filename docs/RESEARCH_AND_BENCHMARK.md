# Research Plan and Benchmark

## Research positioning
Combining CV, LLMs and agents is not novel by itself. A literature review is required before making novelty claims. Compare GUI agents, visual grounding, accessibility automation, temporal UI understanding, verification, long-horizon benchmarks, macOS-specific evaluation and on-device multimodal inference.

## Proposed research question
Can a resource-constrained local desktop agent use temporally structured visual and accessibility evidence to improve action grounding, failure detection and recovery during interactive macOS workflows?

## Hypotheses to test
- H1: compact temporal context improves grounding or task-state recognition over single-frame perception.
- H2: visual/accessibility evidence fusion improves grounding over either source alone.
- H3: post-action verification reduces false success claims and silent failures.
- H4: selective capture and bounded context preserve useful performance within local memory/latency limits.

These are hypotheses, not established results.

## Candidate contributions
- Temporal representation of meaningful desktop transitions.
- Multimodal grounding using screenshot, OCR geometry, accessibility and task context, with calibrated confidence/abstention.
- Expected-outcome verification and safe failure recovery.
- Resource-aware local inference trade-off analysis.

## Literature review record
For each closest paper/system record citation/year, task setting, benchmark, model, modalities, metrics, results, limitations, relation to FLOWSIGHT, reproducibility and license. Compare at least 15–25 closest works before novelty claims. Check full papers, current versions, peer-review status and dataset terms.

## Benchmark proposal: DesktopTrace
A proposed controlled evaluation harness; first determine whether existing benchmarks already cover the gap. Task families: screen Q&A, UI location, navigation, form entry, file management, document editing, multi-app workflows, visual transitions, interruption recovery and failure verification.

### Fault injection
- Click received but no state change.
- Stale screenshot/coordinate.
- Window moves/resizes.
- Unexpected modal.
- Loading timeout.
- Validation error.
- Copy instead of move.
- Duplicate record/file.
- Partial write.
- App switch.
- Permission revoked.
- Timeout after a potentially successful side effect.

Use sandbox apps and disposable data.

## Metrics
- End-to-end task success and partial completion.
- UI grounding accuracy and bounding-box IoU.
- Target selection and abstention accuracy.
- Action success.
- Silent failure detection.
- False success rate.
- Recovery success.
- Unsafe/duplicate side-effect rate.
- Time/actions per task.
- Peak memory, model latency p50/p95, model calls, CPU/GPU and battery impact.

## Ablations
1. Screenshot only.
2. Screenshot + OCR.
3. Accessibility only.
4. Screenshot + accessibility.
5. Screenshot + accessibility + temporal context.
6. Full system with verification.
7. Full system with verification and recovery.

Keep model budgets and tasks comparable.

## Ground truth and leakage
Use instrumented apps, filesystem state, test DB records, app event logs and human-labelled bounding boxes. Do not use an LLM judge as sole evaluator. Split by task template/app state and avoid near-duplicate screenshots across splits. Keep test labels unavailable to the agent.

## Reproducibility
Record run ID, Git commit, date, hardware/OS, model revision/quantization, prompt/config version, task split, random seed, metrics and failure examples. Do not tune thresholds on test data.

## Initial pilot
Start with 20–30 deterministic tasks to validate the harness. This is an engineering pilot, not publication-grade evidence. Expand after scoring is reliable.
