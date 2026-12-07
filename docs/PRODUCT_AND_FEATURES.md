# Product Vision and Complete Feature Specification

## Product
FLOWSIGHT Desktop is a local-first, screen-aware macOS companion. It answers questions about the current screen, visually points to controls, guides users through workflows, and can execute bounded tasks in supervised agent mode.

### Modes
- **Companion:** screen Q&A, explanation, contextual help and highlighting.
- **Guided:** plans steps and guides the user, pausing for interaction/approval.
- **Agent:** executes bounded multi-step tasks using registered tools, approval policies and verification.

Agent mode is an explicit escalation, never silently activated.

## Target users
Initially individual developers, students, knowledge workers and privacy-conscious Mac users. macOS first; other operating systems and enterprise administration are later scope.

## Product principles
Local-first; visual-native; evidence-grounded; user-controlled; uncertainty-aware; resource-aware; recoverable; privacy-preserving.

## P0 — MVP features

### Desktop experience
- Native menu-bar application.
- Configurable global shortcut.
- Floating assistant panel with text input.
- Visible state indicator: idle, capturing, listening, processing, guiding, executing, awaiting approval, paused or error.
- Explicit mode selector.
- Light/dark appearance and keyboard accessibility.

### Screen context
- Native screen/window capture with user permission.
- On-demand capture default.
- Active app/window identity, timestamp, display scale and coordinate transforms.
- OCR with text boxes and confidence where available.
- UI region extraction and element candidates.
- Visual grounding from screenshot, OCR and accessibility metadata.
- Freshness checks and ambiguity abstention.
- Screen-aware question answering.
- Highlight overlay for grounded elements.

### Companion intelligence
- Contextual conversation for the current task.
- Clarification of ambiguous references.
- Step-by-step guided instructions.
- Evidence-linked explanations and uncertainty statements.
- Voice input is strongly desired; if it threatens MVP reliability, stage it as P1.

### Agent foundation
- Typed task planner and bounded action/time budgets.
- Allowlisted tool registry.
- Accessibility-based actions where reliable.
- Mouse/keyboard actions with fresh visual grounding.
- Explicit state machine.
- Risk classification and approval UI.
- Pause, resume and cancel.
- Expected outcome defined before meaningful action.
- Post-action verification.
- Local task history.

### Settings
- Permission status and onboarding.
- Local model selection/path and resource limits.
- Capture settings.
- Memory/retention controls.
- Tool permission settings.
- Diagnostic export with sensitive data redacted.

## P1 — Strong V1
- Push-to-talk and local speech-to-text.
- Optional speech output.
- Temporal screen context and visual change detection.
- Multi-window and multi-app workflows.
- Failure diagnosis and safe recovery.
- User-approved memory.
- Reusable workflow recipes.
- Evidence timeline and exportable task report.
- Resource monitor and low-memory mode.
- More robust document and file operations.

## P2 — Later
- User-defined skills and plugin ecosystem.
- Advanced semantic memory.
- Optional cloud model adapters (disabled by default).
- Workflow sharing/export.
- Team/enterprise policy management.
- Windows/Linux support.
- Research instrumentation mode.

## Explicitly excluded from MVP
No covert capture, unrestricted shell, arbitrary model-generated code execution, automatic payments, unapproved messages/publication/deletion, mandatory cloud account, or custom foundation-model training.

## Feature acceptance criteria
1. User can invoke assistant from another app.
2. User can grant/deny screen permission and see capture state.
3. Screen Q&A uses current captured evidence.
4. System can find and highlight a target and abstain when ambiguous.
5. Guided mode can complete a small controlled workflow.
6. Agent mode can execute a bounded task using registered tools.
7. Every meaningful action is verified against observed state.
8. Failed/uncertain actions are not reported as success.
9. User can pause/cancel and inspect task history.
10. Core experience works with network disabled.
11. Memory and task history can be inspected and deleted.
12. No unapproved high-impact action is possible in release tests.

## Initial demo workflows
- Ask where a setting is; assistant finds and highlights it.
- Ask for help configuring an app; assistant guides step by step.
- Ask it to organize a sandbox folder; agent executes and verifies the final filesystem state.
