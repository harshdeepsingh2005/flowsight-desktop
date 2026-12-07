---
tags: [architecture, stack, ipc, models, flowsight]
source: docs/ARCHITECTURE_AND_STACK.md
---
# Architecture & Stack

Related: [[FLOWSIGHT Home]] | [[Vision & Context]] | [[Agent Execution & Safety]] | [[Memory & Privacy]]

## Two-Process Architecture
1. **Native macOS Shell (Swift + SwiftUI)**
   - Menu bar, lifecycle, floating UI, permissions, `ScreenCaptureKit`, macOS Accessibility APIs, highlight overlays, settings, approval dialogs.
2. **Local AI Engine (Python)**
   - Vision pipeline orchestration, model providers, LLM planning, agent state machine, tool registry, verification, memory logic, research instrumentation.
3. **Authenticated Local IPC**
   - Versioned, typed, authenticated (Unix domain socket or loopback-only with unpredictable session token). Never expose to LAN.
   - Envelope: `schema_version`, `request_id`, `session_id`, `message_type`, `timestamp`, typed `payload`. Enforce size/schema validation, timeouts, cancellation/backpressure; never log raw screen/audio.

## Suggested Stack
| Layer | Choice |
|---|---|
| Native UI | Swift, SwiftUI |
| Capture | ScreenCaptureKit |
| UI Semantics | macOS Accessibility APIs |
| OCR | Apple Vision |
| Image Processing | OpenCV |
| AI/Research Engine | Python |
| Apple Silicon Inference | MLX / MLX-VLM (benchmark exact versions) |
| Alt Local Runtime | llama.cpp or Ollama |
| Local Service | FastAPI or direct local IPC |
| Schemas | Pydantic + typed Swift models |
| Persistence | SQLite |
| Secrets | macOS Keychain |
| Tests | XCTest (Swift), pytest (Python) |

## Model Roles & 16 GB Unified Memory Discipline
- **VLM:** Complex visual interpretation & screen Q&A (do not call VLM for work OCR/AX/image diff can solve).
- **LLM:** Intent, dialogue, planning, summarization.
- **OCR:** Deterministic text extraction.
- **STT / TTS:** Voice transcription / optional spoken output.
- Hide backends behind provider interfaces; record model name/revision/quantization/runtime; use short contexts & image crops; avoid concurrent large models on 16 GB; support cancellation, unloading, and graceful model-unavailable fallback.
