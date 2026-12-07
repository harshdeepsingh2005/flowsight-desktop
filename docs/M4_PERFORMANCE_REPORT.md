# Apple M4 Performance & Resource Report (Phase L)

## Target Hardware (Directly Observed)
- **Chip:** `Apple M4` (`arm64`)
- **Unified Memory:** `16 GB` (`17,179,869,184` bytes)
- **OS:** macOS `27.0` (`BuildVersion 26A428`)

## Measured Footprint & Baseline Latency (No VLM Loaded)
- **`build/FLOWSIGHT.app` bundle:** `1.2 MB`
- **`engine/src`:** `2.0 MB`
- **Python virtual environment (`/tmp/flowsight-venv`):** `49 MB`
- **Engine cold startup + authenticated IPC handshake (`FlowsightCoreCheck`):** `226 ms`
- **Python engine idle RSS (`FlowsightCoreCheck`):** `37.52 MiB`
- **Full Python test suite (39 tests):** `0.38 s`

## Local Model Status & Unmeasured Metrics
- Ollama is running at `127.0.0.1:11434` with `qwen2.5-coder:7b-instruct-q4_K_M` (`4.68 GB`, text-only) and remote `:cloud` / `-cloud` entries (which FLOWSIGHT rejects by default).
- **Not yet measured (no local vision model pulled yet):**
  - Model-loaded RAM / peak unified memory under a 4-bit quantized VLM (e.g. `qwen2.5vl:3b`).
  - VLM inference latency (p50 / p95), CPU/GPU utilization, and battery impact.
  - *Recommendation:* Pull a single 4-bit quantized vision model (`ollama pull qwen2.5vl:3b`) and avoid loading multiple large models concurrently on 16 GB unified memory.
