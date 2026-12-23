---
name: city-axonometric-generator
description: Generate orthographic city/building massing axonometrics from explicitly measured local metric footprints and known building heights or explicit floor-level dimensions. Use normalized JSON or handle-mapped DXF footprints to create true vector SVG/DXF, floor-level lines, visibility-clipped edges and provenance reports; do not infer unknown heights, GIS CRS or arbitrary 3D details.
---

# City axonometric generator

1. Gather verified footprint polygons, consistent local metric coordinate system, explicit XY and elevation origin, building ID and footprint/height sources. Geographic latitude/longitude must be reprojected with an appropriate metric CRS before input; never guess scale from image shape. Provide explicit height in metres or explicit floor heights/uniform floor count×height. Floor count alone is not a height. Keep unknown building heights outside the drawing or resolve them through approved sources.
2. Read [input schema and examples](references/schema.md). Use normalized JSON or map explicitly selected closed linear DXF footprint entities to sidecar height/provenance fields. Do not infer roof type, basements, setbacks or levels.
3. Run the tool. It triangulates simple concave polygons, extrudes flat roof solids, applies a consistent orthographic camera and clips hidden portions of vector edges against projected opaque triangles. Explicit level distances can produce thin horizontal floor lines; absent heights/levels are not invented. Labels are sampled against visible roof areas, may be shortened to ID to fit or omitted and reported.
4. Verify source IDs, heights, orientation, extents, axis scale, every adjacent building and label. Confirm SVG physical dimensions and DXF reopen. Compare to photographs/referenced footprints; retain reliable coordinate provenance. Building lines are not merged into one structure; independent touching building boundaries remain. Intersections are not repaired. This is local model-space projected massing, not georeferenced GIS or detailed as-built geometry. Wireframe is an explicit diagnostic option, never present it as hidden-line removal.
5. Deliver SVG, DXF and report; preserve source, use same camera/scale across comparison groups.
 
## Run
From this skill folder:
```bash
python -m pip install -r requirements.txt
python scripts/city_axono.py examples/city.json --out generated-city
python scripts/test_city.py
```
On invalid/unknown data or nonempty output directory the program fails instead of silently substituting geometry. Read [QA and limits](references/validation.md).
