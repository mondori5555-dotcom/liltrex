---
name: stl-plate-pack
description: Arrange multiple STL pieces on one rectangular 3D printer bed without scaling, using A1, H2S or a declared custom volume. Use for object placement and fit reports, not slicing or print-by-object clearance.
---

Use `scripts/pack.py`. STL coordinates are unitless: confirm they are already in millimeters. Preserve the user's bottom face; rotate only around Z. Default margins and spacing are planning buffers, not machine-specific guarantees. Enlarge them for supports, skirts, brims or a purge structure.

Compare candidate layouts and report all unplaced parts. Do not call the heuristic globally optimal. Import the resulting generic 3MF as geometry to keep objects separate. Choose the correct slicer profile and verify excluded areas, layer preview and support paths before printing. Do not silently shrink parts or send a print.
