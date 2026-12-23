---
name: typical-floor-assembler
description: Compose a typical floor from approved shell, corridor and core geometry and known unit template polygons using explicit rigid placements, then audit containment, overlap and entry connections.
---

# Typical-floor assembler

Use only verified shell, core, corridor and unit templates; never invent missing walls, doors or units. Maintain real model coordinates and explicit placement transformations. Mirroring changes handedness and is intentionally not supported.

1. Confirm source floor and unit type; record model units separately from plotted scale. Create a semantic input using [schema](references/schema.md).
2. Run `python scripts/assemble.py input.json --output audit.json --svg preview.svg --dxf assembled.dxf --semantic assembled.json`. DXF is optional and requires ezdxf.
3. Inspect warnings and preview. A nonzero exit is not a passing assembly; correct source geometry or transforms and rerun. Preserve excluded areas as unknown.
4. Validate desired construction detail independently in the original drawings. Exported DXF contains labelled outlines and entry segments, not walls, openings, furniture or code-compliant architecture.

Run the synthetic tests with `python -m unittest discover -s tests -v` before changing the script. See the schema for numerical tolerances and limits.
