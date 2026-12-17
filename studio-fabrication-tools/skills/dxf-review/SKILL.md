---
name: dxf-review
description: Inspect architectural DXF plans for duplicate lines, hatch bleed into annotated door clearances, and core footprint count/rectangles. Use for read-only QA of DXF, not undocumented DWG edits or regulatory review.
---

Run `scripts/review.py` after installing ezdxf (see repository requirements). Verify drawing units; tolerances and core references are in native drawing units. For a DWG export a separate DXF with the source application. Do not modify the drawing or silently explode blocks.

Supply a project JSON with axis-aligned door clearance boxes, names of hatch/core layers, and expected axis-aligned rectangular core footprints. Never infer expected core coordinates from the candidate drawing itself. Read the JSON findings by handle, and visually check anything marked unverified. Duplicate lines are checked directly in modelspace; the tool does not diagnose arbitrary partial overlap, nested blocks, or CAD code compliance. No-check and out-of-scope reports do not imply a pass.
