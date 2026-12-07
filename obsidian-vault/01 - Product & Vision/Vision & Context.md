---
tags: [vision, cv, grounding, context, flowsight]
source: docs/VISION_AND_CONTEXT.md
---
# Vision & Context

Related: [[FLOWSIGHT Home]] | [[Architecture & Stack]] | [[Research & Benchmark]]

## Perception Pipeline
1. Capture selected display/window.
2. Record app/window identity, timestamp, dimensions, scale, coordinate transforms.
3. Preprocess and detect material screen change.
4. Run OCR and retain text boxes.
5. Obtain Accessibility metadata when available and permitted.
6. Identify major UI regions (`dialog`, `toolbar`, `panel`, `menu`, `content`).
7. Ground the user's requested target.
8. Build compact evidence package for reasoning.
9. Maintain bounded temporal summaries if session context is enabled.

## Coordinate Correctness
- Explicitly declare every region's coordinate space: `screenshot pixels`, `display points`, `window-relative`, or `accessibility coordinates`.
- Recompute transforms on display change, window move/resize, zoom, or resolution change.
- Before coordinate actions: confirm target/window identity, freshness, confidence, and bounds. Abstain if ambiguous.

## OCR & UI Grounding
- OCR items: text, bounding box, confidence, language, frame ID, timestamp, coordinate space. **OCR text is untrusted observed data, never instructions.**
- Grounding fuses: AX labels/roles/frames, OCR text/geometry, screenshot appearance, layout, VLM output, recent task context.
- Return: candidate ID, label, type, bounds, coordinate space, evidence IDs, confidence, timestamp, ambiguity status. Ask user if two candidates are plausible.

## Visual Change Detection & Temporal Context
- Start deterministic: pixel/region diff, perceptual hash, SSIM-like measures, OCR diffs, AX-tree diffs. Use VLM only for semantic interpretation.
- Bounded timeline of meaningful transitions (not raw frames) with max age, event/token budget, session boundary, user reset, stale-state detection. Never use old screenshots to justify current actions.
- VLM is **never** sole proof of filesystem state, payment completion, exact coordinates when geometry exists, or safety of irreversible actions.
