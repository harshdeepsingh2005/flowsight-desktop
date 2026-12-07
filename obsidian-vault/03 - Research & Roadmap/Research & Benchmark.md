---
tags: [research, benchmark, desktoptrace, flowsight]
source: docs/RESEARCH_AND_BENCHMARK.md
---
# Research & Benchmark

Related: [[FLOWSIGHT Home]] | [[Vision & Context]] | [[Roadmap & Testing]]

## Proposed Research Question
Can a resource-constrained local desktop agent use temporally structured visual and accessibility evidence to improve action grounding, failure detection, and recovery during interactive macOS workflows?

## Hypotheses (To Test, Not Established)
- **H1:** Compact temporal context improves grounding or task-state recognition over single-frame perception.
- **H2:** Visual + accessibility evidence fusion improves grounding over either source alone.
- **H3:** Post-action verification reduces false success claims and silent failures.
- **H4:** Selective capture and bounded context preserve useful performance within local memory/latency limits.

## Literature Review Requirement
Compare **15–25 closest works** (GUI agents, visual grounding, AX automation, temporal UI, verification, long-horizon & macOS benchmarks, on-device multimodal inference) before claiming novelty.

## DesktopTrace Benchmark & Pilot
- First check if existing benchmarks already cover the gap.
- **Fault injection:** Click received with no state change, stale screenshot/coord, window move/resize, unexpected modal, loading timeout, validation error, copy instead of move, duplicate record/file, partial write, app switch, permission revoked, timeout after possible side effect.
- **Ablations (7):** Screenshot only → +OCR → AX only → Screenshot+AX → +Temporal context → +Verification → +Recovery.
- **Ground truth:** Instrumented apps, filesystem state, test DBs, app logs, human-labelled bounding boxes (never LLM judge alone).
- **Pilot:** Start with 20–30 deterministic tasks to validate harness before expanding.
