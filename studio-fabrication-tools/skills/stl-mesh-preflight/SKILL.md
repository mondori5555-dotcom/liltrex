---
name: stl-mesh-preflight
description: Check STL geometry before FDM slicing for open boundaries, non-manifold seams, inconsistent winding, disconnected shells, build-height outliers and down-facing overhang candidates. Use for troubleshooting failed prints, not mesh repair or guaranteed support generation.
---

Run `scripts/preflight.py` on one or more STL files in the intended print
orientation. STL does not encode units: confirm coordinates are millimeters.
The audit welds near-duplicate coordinate keys for analysis only, ignores
bed-contact overhangs, and reports connected triangle shells independently.
Multiple shells may be intentional; look near the reported hotspots and check
the actual slicer layer preview. Overhang angles are degrees from vertical;
the result does not analyze bridges, adhesion, Z seams, support clearance,
self-intersection or material behavior. It never modifies or repairs input.
