# Visual Grounding & Coordinate Systems (Phase C)

## Display & Window Identity
- `ScreenCaptureService.swift` identifies the frontmost application (`NSWorkspace.shared.frontmostApplication`) and its active on-screen `SCWindow` (`windowId`, `windowTitle`, `frame`).
- Display selection picks the `SCDisplay` with maximum intersection with the active window frame and reads that specific `NSScreen`'s `backingScaleFactor`.
- `AccessibilityService.swift` scopes traversal to `kAXFocusedWindowAttribute` when exposed by the active app.

## Centralized Coordinate Transforms (`coordinates.py`)
All geometry explicitly declares one of:
- `screenshot_pixels`: top-left of captured image (`0..pixel_width`, `0..pixel_height`).
- `display_points`: global macOS top-left display coordinates (supports negative origins for secondary monitors).
- `window_relative`: relative to active window origin.
- `accessibility_coordinates`: global macOS `AXPosition` / `AXSize` points.

`HighlightOverlayWindow.swift` maps global top-left `display_points` to AppKit bottom-left coordinates using the primary screen's height (`NSScreen.screens.first`).

## Pre-Action Target Validation
`validate_target_before_action()` in `grounding.py` verifies:
1. Active app and window title match expected focus.
2. Evidence age is within `max_age_seconds`.
3. Target re-grounds clearly (`status == "clear"`).
4. Target center has not drifted beyond `max_drift_points` (default `12.0` pt).
