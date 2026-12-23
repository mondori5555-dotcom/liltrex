---
name: cad-drawing-diff
description: Compare two 2D DXF modelspace drawings numerically, matching reordered or reversed supported geometry within an explicit tolerance and producing added, removed, modified and unchanged entities plus an SVG overlay.
---

# CAD drawing diff

Use to audit revisions, not to merge or edit a source. Compare exact versions of the same drawing with documented model units and coordinate registration. Do not guess coordinate transformations. If documented registration anchors exist, use the optional rigid registration described in the matching reference; verify a distinct control point.

Run `python scripts/diff.py old.dxf new.dxf --units mm --tolerance 0.01 --modified-distance 2 --output report.json --svg overlay.svg`. Review the unchanged count, changed geometry and exclusions. An unchanged entity can have a different file handle or order. A proposed modification is only a unique nearby same-type candidate, not proof of author intent. Ambiguous nearby entities stay added/removed.

Read [format and matching limits](references/matching.md) before using the result. Run tests with `python -m unittest discover -s tests -v`. Exported SVG is a schematic visual audit; use CAD for final line weight, annotation, sheet and feature checks.
