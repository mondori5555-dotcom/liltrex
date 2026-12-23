# Semantic input and DXF/typology adapters

## Direct plan JSON
See [synthetic unit](../examples/unit.json) for a complete input. Every coordinate/dimension is in millimetres and elevations are relative to declared floor datum except `floor_elevation_mm`, which records the source building's elevation and is not a translation of a unit sheet.

| Field | Meaning |
|---|---|
| units | Required literal "mm"; no guessed source scale |
| floor_id, source | Required nonempty strings linking floor/type and evidence |
| floor_elevation_mm, cut_height_mm | Absolute source floor datum, positive local horizontal cut height |
| scale_denominator | Explicit positive SVG scale (50 means 1:50); never fit by arbitrary stretching |
| view | `azimuth_deg`, `elevation_deg` (5–85). At azimuth 0, x is horizontal right, near viewer points to -Y; at positive elevation camera looks from above. |
| transform | Optional `rotation_deg`, explicit boolean `mirror_x`, `translation_mm:[x,y]`; mirror is off by default. Applies uniformly to all plan geometry. |
| slabs | id, simple closed footprint_mm, base_mm, top_mm |
| walls | id, start_mm/end_mm actual centerline endpoints, thickness_mm, base_mm/top_mm, openings list (may be empty) |
| openings | id, kind door/window/void, start_mm and end_mm distances along wall centerline from its start, sill_mm/head_mm local elevations. A door sill equals its wall base. Corner clear-zone is half wall thickness on each end. Rectangular holes only. |
| furniture | id, footprint_mm, base_mm, height_mm; simple vertical extrusions, clipped only where cut intersects |
 
IDs unique across all objects/openings. Exterior slab outline and wall joints must be explicit: use correctly abutting or overlapping centerline endpoints based on the construction source; do not terminate both joined centerlines at a corner if that would create an unintended notch. Outer slab may extend to wall outer face if source supports it. Cut union merges only horizontal CUT wall drawing boundaries. Report positive overlap as a diagnostic, not proof of correct solid joints. Vertical linework at separate wall strip boundaries is not a solid Boolean union.

## DXF geometry adapter
Read vector data by *explicit approved entity handles* with a sidecar. Only top-level world XY LINE walls and closed linear LWPOLYLINE slab/furniture footprints; no bulges, arbitrary blocks, DWG or unitless files. Sidecar is the direct plan JSON except add `dxf_units:"mm"` or `"m"`, remove footprint coordinates or wall endpoints, and specify each entity's `handle` string from CAD properties. Construction values remain mm; source DXF header $INSUNITS must match. For wall, use optional `reverse_line:true` only if approved opening distances measured from opposite endpoint. The adapter preserves all IDs and records CAD handles.
```json
{"units":"mm","dxf_units":"mm","floor_id":"L01","source":"verified drawing",
 "floor_elevation_mm":0,"scale_denominator":50,"cut_height_mm":1600,
 "view":{"azimuth_deg":35,"elevation_deg":35.264},
 "slabs":[{"id":"S1","handle":"AB","base_mm":-150,"top_mm":0}],
 "walls":[{"id":"W1","handle":"AC","thickness_mm":150,"base_mm":0,"top_mm":2800,"openings":[]}],
 "furniture":[]}
```
```bash
python scripts/dxf_to_plan_geometry.py verified.dxf construction.json --out normalized.json
python scripts/plan_to_axono.py normalized.json --out generated
```
Do not pass fictitious handles; example above illustrates schema.

## Semantic room/typology interoperability
The sibling typology/typical-floor tools supply `{units:"m",shell:{outer:[...]},spaces:[{id,use,outer,holes?}],doors:[{id,between,segment:[[x,y],[x,y]]}]}`. That is a room inventory, **not** a construction model. Supply a separately verified construction sidecar containing direct plan schema in mm, explicit wall geometry/height, furniture, `shell_slab:{id,base_mm,top_mm}` and `door_map:{ "<door-id>":{wall_id,sill_mm,head_mm}}`. The adapter takes the shell footprint in metres and converts only that geometry to mm; it maps each semantic door segment to the explicitly designated wall, requiring collinearity within 0.1 mm and extent contained by wall. Direct plan processing then checks corner/height limits. Room IDs/uses and door relationships are retained as metadata, not used to infer walls. Shell holes must be modeled separately with explicit slab pieces using direct-plan schema.
```bash
python scripts/adapt_typology.py examples/typology.json examples/construction-sidecar.json --out adapted.json
python scripts/plan_to_axono.py adapted.json --out generated-adapted
```

## Output
- `axonometric.svg`: paper dimensions in mm, exact orthographic projection / scale; line widths in paper mm, margins 8 mm, 8 mm footnote.
- `axonometric.dxf`: 2D projected modelspace millimetres (INSUNITS 4), layers CUT, WALL, OPENING, SLAB, FURNITURE as present. Set plot scale in CAD; no automatic title block.
- `report.json`: source, inventory, view/cut/scale, references, geometry counts, joint diagnostics, omitted/unsupported information.

Camera is orthographic, not perspective. Angles need not be exactly isometric; orthographic foreshortening is preserved, and projected lengths should not be mistaken for raw plan dimensions. To recover actual dimension consult plan geometry.

The DXF mapping report includes declared input units, conversion factor, mapped entity count, and counts/types of unmapped model-space entities. Unmapped entities are intentionally not interpreted; review the report for potential omitted source geometry.
