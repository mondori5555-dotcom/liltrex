---
name: floorplan-typology-analyzer
description: Analyze explicitly labelled 2D floor plans for geometric space-use metrics, adjacency, shared boundaries, and documented door connectivity from semantic JSON or mapped closed DXF polylines.
---

# Floor-plan typology analyzer

Use this skill to compare documented unit or floor-plan types without inventing room uses. Retain original geometry and coordinate units. Room labels and doors must come from the input or a verified annotation. A shared boundary is not proof of access.

1. Confirm coordinate units and valid polygon outlines; keep unknown labels unknown.
2. Prefer semantic JSON. For DXF, map each room-outline layer to its documented use with a separate JSON layer map. Only explicit closed, straight 2D polylines are supported; inspect excluded entities and do not claim completeness.
3. Run `python scripts/analyze.py input.json --output report.json`. For DXF add `--layer-map map.json --units mm`.
4. Compare area coverage, overlap, use-specific area, shared boundaries and verified door links. Examine warnings rather than patching geometry silently.

See [input format and limitations](references/schema.md). Install `requirements.txt` in an isolated environment and run `python -m unittest discover -s tests -v` before using modified code.
