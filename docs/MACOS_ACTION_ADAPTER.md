# macOS Native Action Adapter (Phase D)

- **Schema (`NativeActionRequest` in `IPCSchema.swift`):** Declares `action_id`, `action_type` (`click`, `double_click`, `right_click`, `type_text`, `press_key`, `shortcut`, `scroll`, `focus_window`, `wait_for_transition`), `target_app`, `target_window`, `target_element`, `coordinates`, `input_text`, `key_code`, `modifiers`, `scroll_delta_y`, `evidence_id`, `confidence`, `timestamp`, `requires_approval`, and `expected_result`.
- **Execution (`NativeActionExecutor.swift`):** Uses macOS `NSRunningApplication` + `CGEvent` (no shell or AppleScript shortcuts).
- **Pre-Action Safety Checks:** Verifies `AXIsProcessTrusted()`, `confidence >= 0.45`, evidence freshness (`<= 15s`), and active frontmost app match before posting any pointer/keyboard event.
