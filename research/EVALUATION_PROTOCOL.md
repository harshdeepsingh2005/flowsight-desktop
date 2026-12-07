# DesktopTrace Evaluation Protocol

## Ablations
1. **OCR only:** Apple Vision OCR text boxes without AX or VLM.
2. **Accessibility only:** macOS `AXUIElement` metadata without OCR or VLM.
3. **OCR + Accessibility:** Deterministic multimodal fusion.
4. **VLM only:** Local vision-language model on screenshot pixels alone.
5. **OCR + AX + VLM:** Combined perception without temporal history.
6. **OCR + AX + VLM + Temporal + Verification + Recovery:** Full FLOWSIGHT pipeline.

## Metrics
- **Task completion rate** & **Verified completion rate**
- **False-success rate** (reported pass when ground-truth state failed)
- **Target grounding accuracy** & **Abstention accuracy**
- **Recovery accuracy** & **Unsafe retry rate**
- **Median / P95 latency**, **Peak RSS memory**, **CPU/storage footprint**

## Ground Truth & Fault Injection
- Ground truth comes from independent filesystem checks, instrumented test app state, and labeled bounding boxes (never an LLM judge alone).
- Fault injection covers: no state change after click, stale screenshot/coordinates, window movement/resize, unexpected modal dialog, loading timeout, validation error, collision/no-clobber, permission denial, and non-idempotent timeout.
