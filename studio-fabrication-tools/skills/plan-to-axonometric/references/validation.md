# Validation evidence (synthetic reference only)

Run `python scripts/test_plan.py` (11 tests). Tested in Python 3.12 with ezdxf 1.4.5: all passing.
- Actual DXF roundtrip (audit errors 0), SVG parse, corresponding line counts and paper scale; explicit different floors/floor elevation and scale changes preserve projected model geometry.
- Rotating both geometry and view 90°, rigid translation, and explicitly mirroring the model and counter-view give numerically consistent projected line sets.
- Explicit wall height/cut and window/door cut geometry; furniture cut at its crossing. Analytic segment depth clipping verifies exact visible interval and foreground edge not wrongly removed.
- Per-wall opening bounds (including corner clear-zone), malformed JSON, duplicate IDs, missing height or scale, self-intersecting slab, bad mirror setting and attempted overwrite all rejected.
- Two touching and overlapping L-shaped cut walls: verified no internal contact interval survives; overlapping sample reports expected 4 mm² overlap. The synthetic whole room has exact abutments and no horizontal cut crossing/seam.
- DXF explicit-handle roundtrip matches direct JSON projected geometry; inconsistent declared units rejected. Semantic adapter accepted the synthetic doorway; off-centerline mapping rejected. Explicit wireframe increases segment count and is correctly labeled.

Demo rendered with Inkscape and visually checked. Synthetic final sample: 146 candidate edges, 67 fully hidden, 13 clipped, 80 visible segments; 164 projected occluding triangles; 8 cut-wall faces, 28 union-boundary segments, 10 removed/merged cut subsegments; zero cut overlap for abutting sample. Actual DXF audited with 0 errors, SVG contains vector lines, no bitmap. [Preview](../examples/preview.svg). This version is not the original raw overlapping-centerline draft: crossing corner edges were observed and corrected through explicit joint geometry and targeted horizontal cut union. Vertical wall joint lines can remain where independent wall strips meet; manual detailing is still necessary.

Limits: no general CAD object classification, automatic dimension inference, 3D wall-solid Boolean union, curved geometry, glazing, stairs, shafts/void slab holes, assigned construction/material verification, or arbitrary DWG. A valid output does not prove as-built details. View with actual drawings and render at target print scale; inspect furniture, openings and every unit type individually.
