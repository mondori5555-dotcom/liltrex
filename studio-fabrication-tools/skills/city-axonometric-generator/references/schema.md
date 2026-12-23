# Explicit city massing JSON

See [complete synthetic example](../examples/city.json).
- `units:"m"`, `coordinate_system:"local_metric"`: required. Data must already be projected into metre Cartesian XY axes. `source_crs` is a descriptive reference, not a reprojection command (explicit common geographic CRS inputs are rejected).
- `origin_m:[east,north]`, `origin_elevation_m`: required datum; subtracted before conversion to projected millimetres. For large projected-world coordinates, choose a nearby origin and use this consistently across groups. No source geometry is changed or projected into a different CRS.
- `title`, `scale_denominator`, `view:{azimuth_deg,elevation_deg}`: explicit scale and camera; elevation supported 5–85°. At azimuth 0, X projects right and camera looks from negative Y.
- `buildings:[...]`: unique ID; `source` footprint provenance and `height_source` height provenance required. `footprint_m`: simple polygon, concave accepted, no self-intersection, holes or curved edges. `base_elevation_m`: stated absolute datum. `height_m`: explicit positive height, OR `floor_heights_m:[...]` nonempty positive array, OR `floor_count` positive integer plus explicit `floor_height_m`. If combined, heights must agree; floor count by itself is insufficient. When explicit total height but no actual floor elevations, no level lines are inferred. `label` optional (ID otherwise).
- `show_floor_lines` (default false), `show_labels` (default true): optional booleans. Labels may be shortened to ID or omitted if not suitable on visible roof; original ID/provenance stays in report.
 
## Direct DXF adapter
DXF `$INSUNITS=6` must be metre-valued, world-XY and local metric/preprojected. Sidecar uses above schema but each building row replaces `footprint_m` with string `handle` of its explicit approved top-level closed linear LWPOLYLINE. No arbitrary polygon identification, arcs, external block transforms, or DXF/DWG parser. Heights and base elevations must still be explicit. Duplicate handles rejected. The output preserves CAD handles as provenance.
```bash
python scripts/dxf_footprints_to_city.py verified-footprints.dxf height-sidecar.json --out normalized-city.json
python scripts/city_axono.py normalized-city.json --out generated-city
```

## Output and scale
- `axonometric.svg`: physically sized at 1:declared scale; white background, model plane output in paper mm, roof/building/floor lines with different stroke strengths; source IDs preserved on line elements and labels placed on visible roof when feasible.
- `axonometric.dxf`: 2D projected lines and labels in millimetres (INSUNITS 4), BUILDING, ROOF, FLOOR, LABEL layers as present. Plot by source scale separately.
- `report.json`: original source CRS/explicit origin, height and source inventory, footprint areas, geometry/visibility statistics, shortened/missing labels, limitations.
 
Orthographic projection foreshortens axes depending on camera, so projected line lengths are not unprojected physical lengths. Never stretch to fit layouts. For real georeferencing use the original footprint dataset and transform provenance, not the 2D axonometric.

The DXF mapping report includes declared input units, conversion factor, mapped entity count, and counts/types of unmapped model-space entities. Unmapped entities are intentionally not interpreted; review the report for potential omitted source geometry.
