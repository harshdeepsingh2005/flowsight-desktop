---
tags: [decisions, adr, feasibility, flowsight]
source: docs/DECISIONS.md
---
# Decisions & Open Questions

Related: [[FLOWSIGHT Home]] | [[Feasibility & Status]] | [[Research & Benchmark]]

## Locked Project Direction
- Working name: **FLOWSIGHT Desktop** (provisional; verify trademark/name availability).
- Experience: Clicky-like screen-aware desktop companion, **macOS first**, **local-first**.
- Autonomy: Companion, Guided, and Supervised Agent modes.
- Architecture: **Swift/SwiftUI** native shell + **Python** AI engine.

## Recommended Defaults
- On-demand capture by default (continuous capture only as explicit, visibly indicated opt-in).
- Push-to-talk rather than always-listening mic.
- Local OCR and local inference; no cloud API required for core operation.
- No unrestricted shell tool in MVP; no automatic payments/purchases/publishing/external messages.
- Raw screen/audio ephemeral by default; user-approved memory only.

## Validate During Feasibility Phase (Phase 0)
1. Minimum supported macOS version.
2. Exact local IPC mechanism (Unix domain socket vs authenticated loopback).
3. Local model runtime and checkpoints (MLX/MLX-VLM vs llama.cpp/Ollama on 16 GB).
4. Whether local speech recognition fits memory/latency.
5. Packaging, signing, and notarization.
6. Selected-window vs full-display capture for MVP.
7. Initial supported applications and test environments.

## Never Assume
- Product name is available.
- Research contribution is novel (must compare 15–25 closest works).
- Model fits based on parameter count alone.
- macOS exposes all UI elements in all apps.
- Visual success banner proves backend success.
- Remote processing is acceptable without explicit approval.
