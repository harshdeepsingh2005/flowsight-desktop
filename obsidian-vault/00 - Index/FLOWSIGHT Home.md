---
tags: [index, moc, flowsight]
updated: 2026-12-07
---
# FLOWSIGHT Desktop — Vault Index

> Local-first, screen-aware macOS AI companion with guided and supervised autonomous modes.

## North Star
A user can ask what is on their desktop, ask to be shown where to do something, or delegate a bounded task. The assistant grounds its answer in current evidence and verifies outcomes before claiming success.

## Core Pillars
1. **Computer Vision** — OCR, UI-region understanding, visual grounding, temporal change detection
2. **LLM / VLM** — Screen interpretation, conversation, planning, uncertainty communication
3. **Agentic AI** — Typed tools, multi-step planning, controlled execution, verification, recovery

## Vault Map

### 01 - Product & Vision
- [[Product & Features]] — Modes (Companion, Guided, Agent), P0/P1/P2 scope, exclusions, acceptance criteria
- [[Vision & Context]] — Perception pipeline, coordinate spaces, OCR, grounding, change detection, temporal context
- [[Decisions & Open Questions]] — Locked direction, defaults, feasibility validation items, research questions

### 02 - Technical Architecture
- [[Architecture & Stack]] — Two-process SwiftUI + Python split, local IPC, model roles, 16 GB discipline
- [[Agent Execution & Safety]] — State machine, typed tool registry, risk tiers, verification, recovery, prompt injection
- [[Memory & Privacy]] — 4 memory classes, SQLite tables, data minimization, security & release blockers

### 03 - Research & Roadmap
- [[Research & Benchmark]] — Hypotheses H1–H4, literature review (15–25 works), DesktopTrace, fault injection, ablations
- [[Roadmap & Testing]] — Phases 0–5 (12-week target), test strategy, quality gates, scope protection

### 04 - Agent Memory
- [[Agent Invariants & Workflow]] — Non-negotiable rules, task routing, engineering workflow, definition of done
- [[Feasibility & Status]] — Current repo state, Phase 0 checklist, open validation items
