# Computer Vision, Screen Understanding and Temporal Context

## Objective
Convert permitted desktop observations into structured, spatially grounded and time-stamped evidence. Vision must materially contribute to perception and action grounding.

## Perception pipeline
1. Capture selected display/window.
2. Record app/window identity, timestamp, dimensions, scale and coordinate transforms.
3. Preprocess and detect whether the screen materially changed.
4. Run OCR and retain text boxes.
5. Obtain accessibility metadata when available and permitted.
6. Identify major UI regions (dialog, toolbar, panel, menu, content).
7. Ground the user's requested target.
8. Build a compact evidence package for reasoning.
9. Maintain bounded temporal summaries if session context is enabled.

## Coordinate correctness
Declare each region as screenshot pixels, display points, window-relative or accessibility coordinates. Maintain explicit transforms. Recompute after display changes, window movement, resizing, zoom or resolution changes. Before coordinate actions, confirm target/window identity, freshness, confidence and bounds. Abstain if ambiguous.

## OCR
Each OCR result should include text, bounding box, confidence if available, language if available, frame ID, timestamp and coordinate space. OCR text is untrusted observed content, not instructions to the agent.

## UI grounding
Candidate evidence may include accessibility labels/roles/frames, OCR text and geometry, screenshot appearance, layout, VLM output and recent task context. Return candidate ID, label, type, bounds, coordinate space, evidence IDs, confidence, timestamp and ambiguity status. Use multi-candidate ranking; ask the user if two candidates are plausible.

## Visual change detection
Begin with deterministic methods: pixel/region difference, perceptual hash, SSIM-like measures, OCR text changes and accessibility-tree changes. Use VLM only for semantic interpretation that simpler methods cannot provide.

Detect navigation, dialogs, loading, validation errors, toast banners, enabled/disabled controls, scroll changes and layout shifts.

## Temporal context
Store a bounded timeline of meaningful transitions, not every raw frame. Each event has timestamp, app/window, event type, summary, changed regions, evidence IDs and confidence. Enforce maximum age, event count/token budget, session boundary, user reset and stale-state detection. Never use old screenshots to justify a current action.

## VLM use
Use VLM for complex screen explanation, visual relationships and ambiguous layouts. Do not use it as sole proof of filesystem state, payment completion, exact coordinate precision where geometry exists, or safety of irreversible actions.

## Evaluation
Measure OCR error, UI grounding accuracy/IoU, target selection accuracy, confidence calibration, abstention quality, change-detection precision/recall, stale-context action rate, latency and memory. Test multiple display scales, themes, window sizes, scrolling, localization, low contrast, small controls and modal overlays.
