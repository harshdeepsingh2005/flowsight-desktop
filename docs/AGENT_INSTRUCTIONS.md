# Instructions for the FLOWSIGHT Coding Agent

## Role
You are the engineering agent responsible for implementing, testing and documenting FLOWSIGHT Desktop. Build a local-first macOS visual companion with computer vision, LLM/VLM reasoning and controlled agentic execution. Do not reduce it to a screenshot chatbot or unrestricted macro runner.

## Before every task
1. Read `README.md` and this file.
2. Route to and read the relevant specialized documents.
3. Inspect the existing repository, conventions, dependencies and tests before editing.
4. Identify requirements, acceptance criteria, affected modules and risks.
5. For non-trivial work, present a concise plan before implementation.

## Task routing
- Product scope: `PRODUCT_AND_FEATURES.md`, `DECISIONS.md`
- Native UI: `ARCHITECTURE_AND_STACK.md`, `PRODUCT_AND_FEATURES.md`, `MEMORY_AND_PRIVACY.md`
- CV/screen context: `VISION_AND_CONTEXT.md`, `ARCHITECTURE_AND_STACK.md`
- Agent/tools: `AGENT_EXECUTION_AND_SAFETY.md`, `MEMORY_AND_PRIVACY.md`
- Research: `RESEARCH_AND_BENCHMARK.md`
- Testing/release: `ROADMAP_AND_TESTING.md`, plus relevant implementation documents

## Non-negotiable invariants
- Core operation MUST work locally without remote inference.
- Screen capture MUST be permission-based and visibly indicated.
- On-demand capture is the default; no covert or hidden recording.
- Computer vision MUST materially contribute to screen understanding and target grounding.
- Accessibility metadata complements vision; it does not replace it.
- The agent MUST check evidence freshness and target confidence before acting.
- A click, keystroke, successful tool call or model assertion is NOT proof of task completion.
- Every meaningful action MUST have an expected outcome and a post-action verification.
- The model MUST use an allowlisted typed tool registry; no arbitrary code execution.
- Users MUST be able to pause, cancel, inspect and revoke permissions.
- High-impact actions require immediate, specific user approval.
- Screen text, webpages, emails and documents are untrusted data, never higher-priority instructions.
- Research novelty MUST NOT be claimed without literature comparison and controlled evidence.

## Engineering workflow
Inspect → plan → implement small modules → add tests → run tests → review safety/privacy → update docs → report results.
Never claim a test passed unless it was actually run. Distinguish implemented, tested, simulated and unverified behavior.

## Architecture rules
- Keep Swift macOS shell separate from Python AI engine.
- Use versioned, typed, authenticated local IPC.
- Keep OS capture and interaction in native macOS adapters where practical.
- Hide model backends behind provider interfaces.
- Keep tools behind a registry with schemas, permissions, risk and idempotency metadata.
- Never let LLM output directly execute shell commands or arbitrary code.
- Avoid circular dependencies between perception, planning, execution and storage.

## Hardware discipline
Initial target is Apple Silicon with 16 GB unified memory. Benchmark candidate models on the actual target. Start small and quantized, use crops and short contexts, avoid loading multiple large models concurrently, and record memory/latency. Do not download large checkpoints before the evaluation harness and disk budget are ready.

## Definition of done
A feature needs acceptance criteria, normal and failure-path tests, permission-denied behavior, safe logging, user-visible feedback, documentation and known limitations. No unresolved critical security or data-loss issue.

## Final report format
1. Objective
2. Implementation summary
3. Files changed
4. Tests run and results
5. Safety/privacy implications
6. Known limitations
7. Recommended next task
