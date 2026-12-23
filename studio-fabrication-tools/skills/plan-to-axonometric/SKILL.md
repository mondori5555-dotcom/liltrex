---
name: plan-to-axonometric
description: Turn a verified unit/floor plan in normalized semantic JSON or explicitly mapped vector DXF into a scaled orthographic axonometric section drawing with walls, door/window voids, furniture, slabs and hidden-line clipping. Use for architectural unit axonometrics, floor plan comparison, geometry checks and SVG/DXF delivery; never infer unprovided heights or arbitrary CAD semantics.
---

# Plan to axonometric

## Workflow
1. Establish a trustworthy plan, floor/type ID, units, elevation and source reference. Align the plan and axonometric with the same model coordinates; never flip a view to improve appearance without explicit authorization. Verify wall centerlines and thicknesses, wall/base and top elevations, openings along each wall (distances from its start, sill and head), slab footprint/base/top, and furniture footprint/base/height. Treat dimensions inferred from an image as unknown unless separately approved and marked.
2. Use [schema and examples](references/schema.md). Input is explicit normalized millimetre JSON; optionally convert mapped DXF handles or semantic room inventory using the companion adapters. Do not invent structural walls from room polygons or guess unit heights from plans.
3. Run the exporter and review both SVG at the declared paper scale and DXF in projected model millimetres. The program constructs planar-faced volume geometry, clips the wall and furniture to explicit cut height, subtracts rectangular voids in wall-plane cells, removes internal horizontal same-material CUT wall linework by boundary union, and performs orthographic hidden-line clipping against opaque projected triangles using depth. The report names every source object/opening and records mesh/line counts and CUT overlap area. This is a drawing, not BIM.
4. Inspect cut wall joins, doors/windows, furniture occlusion, slab edges, orientation, all room/source IDs and scale. Verify against approved drawings/photos. Horizontal wall cut seams are merged; remaining vertical joints are independent wall strips and may need CAD detailing. Do not infer curves, stairs, holes, door swings, glazing, Boolean solid unions or real material. Never force invisible furniture to show. Wireframe only by explicit request, not a proof of visibility.
5. For several floors, use consistent camera, scale and verified floor IDs; individual output drawings are floor-local. Create a separate sheet with consistent layout, not stretched geometry. Deliver the finished vector drawings and QA report; preserve source files.

## Quick start
From this skill folder:
```bash
python -m pip install -r requirements.txt
python scripts/plan_to_axono.py examples/unit.json --out generated-unit
python scripts/test_plan.py
```
The program refuses invalid dimensions, missing heights, duplicate IDs, invalid polygons, crossing-corner or overlapping openings, invalid transforms and existing nonempty outputs. Exit 2 is a blocker; fix input rather than bypassing. Example is synthetic, not surveyed or construction-ready. Read [QA evidence and limits](references/validation.md).
