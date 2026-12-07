# Experiment Results

> **Important Distinction:** The numbers below are from the **24-task deterministic DesktopTrace engineering smoke pilot** (`engine/scripts/run_pilot.py`, `seed=42`). Live instrumented-app + loaded-VLM multi-run benchmarks are **not yet executed** and are marked as pending.

## Measured Engineering Pilot (`reports/pilot_report.json`)
- **Tasks:** 24 total (12 grounding/abstention/staleness + 12 fault-injection)
- **Temporal transition check:** `true`

| Ablation | Grounding & Abstention Acc | False-Success Rate | Recovery Accuracy | Unsafe Retry Rate |
|---|---|---|---|---|
| `ocr_only` | `0.583` | `0.500` | `0.000` | N/A |
| `ax_only` | `0.750` | `0.500` | `0.000` | N/A |
| `ax_plus_ocr` | `1.000` | `0.500` | `0.000` | N/A |
| `full_with_verification_and_recovery` | `1.000` | `0.000` | `1.000` | `0.000` |

## Pending Research Experiments
- Live VLM-only vs OCR+AX+VLM comparison once a local vision model (e.g. `qwen2.5vl:3b`) is pulled.
- Multi-run evaluation on instrumented macOS test applications with held-out templates.
