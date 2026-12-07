# Architecture and Technical Stack

## Recommended architecture
Two local processes:

### Native macOS shell — Swift + SwiftUI
Menu bar, lifecycle, floating UI, permissions, ScreenCaptureKit, native Accessibility APIs, overlays, settings and approval dialogs.

### Local AI engine — Python
Vision pipeline orchestration, model providers, LLM planning, agent state machine, tool registry, verification, memory logic and research instrumentation.

Communicate through versioned, typed, authenticated local IPC (prefer Unix domain socket or loopback-only service with unpredictable session token). Never expose the engine to the LAN.

## Logical modules
1. UI shell and session manager.
2. Screen/window capture and active-window metadata.
3. Accessibility adapter.
4. OCR and image preprocessing.
5. UI region detection and visual grounding.
6. Visual change detection and temporal context.
7. VLM/LLM/speech provider interfaces.
8. Intent router and task planner.
9. Tool registry and action executor.
10. Risk/approval policy.
11. Outcome verifier and recovery manager.
12. SQLite persistence and diagnostics.

## Suggested stack
| Layer | Choice |
|---|---|
| Native UI | Swift, SwiftUI |
| Capture | ScreenCaptureKit |
| UI semantics | macOS Accessibility APIs |
| OCR | Apple Vision |
| Image processing | OpenCV |
| AI/research engine | Python |
| Apple Silicon inference | MLX / MLX-VLM, benchmark exact versions |
| Alternative local runtime | llama.cpp or Ollama where suitable |
| Local service | FastAPI or direct local IPC |
| Schemas | Pydantic and typed Swift models |
| Persistence | SQLite |
| Secrets | macOS Keychain |
| Native tests | XCTest |
| Python tests | pytest |

These are starting recommendations, not assumptions that every component must be adopted.

## Model roles
- VLM: complex visual interpretation and screen Q&A.
- LLM: intent, dialogue, planning and summarization.
- OCR: deterministic text extraction.
- STT: voice transcription.
- TTS: optional spoken output.

Do not call a VLM for work that OCR, accessibility or image comparison can solve.

## Model/runtime requirements
- Provider interfaces; no model-specific logic spread across app.
- Record model name, revision, quantization and runtime.
- Test quality, latency, memory, license and image resolution.
- Use short context and image crops.
- Avoid concurrent large models on 16 GB unified memory.
- Support cancellation, unloading and graceful model-unavailable behavior.
- Core features must remain usable offline.

## IPC envelope
Every message includes schema version, request ID, session ID, message type, timestamp and typed payload. Validate size and schema, apply timeouts, support cancellation/backpressure, and avoid logging raw screen/audio data.

## Canonical evidence
Every observation records source, timestamp, session, optional window, region, coordinate space, content, confidence, freshness and sensitivity. Coordinate spaces must never be mixed without explicit transforms. Record screenshot dimensions, display scale and window origin.

## Reliability
Use bounded retries only for safe/idempotent operations, timeouts, cancellation, queue limits, circuit breakers for failing model processes, atomic task-state persistence and crash recovery. Never silently retry consequential actions.
