# Literature Review — Desktop GUI Agents, Grounding, and Verification

To avoid unsubstantiated novelty claims, FLOWSIGHT Desktop is positioned against 18 representative works across GUI agents, visual grounding, macOS/OS benchmarks, temporal UI modeling, and on-device multimodal inference.

| # | Work / System | Year | Setting / Benchmark | Modalities | Relevance & Gap Addressed by FLOWSIGHT |
|---|---|---|---|---|---|
| 1 | Pixel2Act | 2023 | Web/GUI action prediction | Screenshot | Pixel-only grounding struggles with small controls; FLOWSIGHT fuses AX + OCR. |
| 2 | Pix2Struct | 2023 | Screenshot parsing | Screenshot | Pretraining for UI structure; lacks local agent execution & verification. |
| 3 | CogAgent | 2023 | High-res GUI VLM | Screenshot | 18B VLM exceeds 16 GB unified memory budget; FLOWSIGHT targets quantized local + deterministic OCR/AX. |
| 4 | SeeClick | 2024 | Visual GUI grounding | Screenshot | Strong grounding pretraining, but no temporal change or post-action verifier. |
| 5 | Ferret-UI | 2024 | Mobile/UI referring & grounding | Screenshot | Referring expression grounding; lacks desktop multi-display & AX fusion. |
| 6 | ScreenAI | 2024 | UI understanding | Screenshot | Vision-only UI understanding without macOS AX or safety gates. |
| 7 | OSWorld | 2024 | Ubuntu/macOS/Windows desktop benchmark | Screenshot + AX | Highlights low end-to-end desktop success (~12% early baselines); motivates verification & recovery. |
| 8 | Mind2Web | 2023 | Web agent trajectories | DOM + Screenshot | Web DOM differs from native macOS AX trees. |
| 9 | WebArena | 2023 | Self-hosted web tasks | DOM + Screenshot | Demonstrates need for functional state verification over click-success. |
| 10 | AppAgent | 2023 | Mobile exploration & action | Screenshot | Relies on cloud VLMs; FLOWSIGHT is local-first with explicit risk/approval. |
| 11 | UFO | 2024 | Windows UI automation | Screenshot + Windows UIA | Closest Windows counterpart; FLOWSIGHT targets macOS `ScreenCaptureKit` + `AXUIElement` + strict sandboxing. |
| 12 | OmniParser | 2024 | Pure-vision UI element parsing | Screenshot | Useful when AX is missing; FLOWSIGHT fuses Apple Vision OCR + AX first to save memory. |
| 13 | Aguvis | 2024 | Unified pure-vision GUI agent | Screenshot | Pure-vision trajectory focus; lacks independent filesystem/UI verification. |
| 14 | OS-Atlas | 2024 | Cross-platform grounding foundation | Screenshot | Large-scale grounding data; FLOWSIGHT adds ambiguity abstention & drift checks. |
| 15 | ScreenSpot / ScreenSpot-v2 | 2024 | GUI grounding benchmark | Screenshot | Single-frame grounding; does not test temporal transitions or recovery. |
| 16 | VisualWebArena | 2024 | Multimodal web tasks | Screenshot + DOM | Confirms visual + structured fusion beats single modality. |
| 17 | MacOSWorld / macOS GUI harnesses | 2024–2025 | macOS desktop tasks | Screenshot + AX | Highlights macOS-specific TCC, Retina scale, and multi-display challenges. |
| 18 | MLX-VLM / llama.cpp | 2024–2025 | Apple Silicon local inference | Local weights | Enables 4-bit quantized local inference within 16 GB unified memory. |

## Summary of Positioning
FLOWSIGHT does not claim novelty for combining CV + LLM + agents. Its research focus is whether **bounded temporal transition context**, **AX+OCR+VLM fusion with ambiguity abstention**, and **independent post-action verification** reduce silent failures and unsafe retries under **16 GB Apple Silicon** constraints.
