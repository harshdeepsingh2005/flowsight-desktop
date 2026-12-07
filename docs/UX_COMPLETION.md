# UX Completion (Phase J)

- **Live Status Visibility (`FlowsightApp.swift`):**
  - Mode selector: `Companion`, `Guided`, `Agent`.
  - State dot & label: `Idle`, `Capturing`, `Guiding`, `Awaiting Approval`, `Executing`, `Awaiting Permission`, `Error`.
  - Permission indicators: `Screen: On/Off`, `AX: Trusted/Off`.
  - Context & Model provenance: displays active observed app/window and whether a local VLM analyzed pixels or the offline OCR/AX fallback ran.
  - Explicit Approval Card: displays risk tier, tool name, description, expected outcome, **Approve & Execute**, and **Cancel Task**.
- **Design Discipline:** Native macOS SwiftUI controls (`MenuBarExtra` + floating `Window`), no decorative bloat.
