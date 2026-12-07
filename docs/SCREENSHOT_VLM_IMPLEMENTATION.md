# Screenshot-to-VLM Pipeline (Phase B)

## Overview
FLOWSIGHT transfers captured screenshots from the native Swift shell to the Python engine over authenticated Unix domain socket IPC, stores them transiently in memory with strict TTL, and passes actual image bytes to local vision-language models.

## Flow
1. **Capture (`ScreenCaptureService.swift`):** Captures active display/window as PNG (`CaptureFramePayload`) with explicit dimensions, display scale, and `frame_id`.
2. **IPC & Validation (`frame_store.py`, `server.py`):**
   - `capture_frame` validates image format (`png` / `jpeg`), magic header, dimensions (`<= 8192`), and decoded size (`<= 12 MiB`).
   - `TransientFrameStore` holds frames in memory only (`ttl_seconds = 30.0`, `max_frames = 8`), automatically purging expired frames. No screenshots are written to disk or SQLite.
3. **VLM Execution (`vlm.py`):**
   - `ask_screen` retrieves the frame by `frame_id` (returning `frame_expired_or_missing` if expired) and passes `image_base64` to `OllamaLocalProvider`.
   - `OllamaLocalProvider` verifies via `/api/tags` that the model is **strictly local** (rejecting `:cloud` / remote-hosted models) before calling `http://127.0.0.1:11434/api/generate` with `images: [image_base64]`.
   - If no local vision model is pulled, `OfflineEvidenceProvider` runs deterministically over OCR/AX and sets `image_analyzed = false` so the UI never falsely claims pixels were analyzed.

## Provenance Modes
- `vlm_grounded`: local VLM analyzed image pixels without OCR/AX context.
- `combined_evidence`: local VLM analyzed image pixels + OCR/AX, or offline OCR + AX fusion.
- `ocr_grounded`: OCR-only fallback (`image_analyzed = false`).
- `ax_grounded`: Accessibility-only fallback (`image_analyzed = false`).
