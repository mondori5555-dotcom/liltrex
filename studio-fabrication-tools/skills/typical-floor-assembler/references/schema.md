# Input schema and constraints

```json
{"units":"m",
 "shell":{"outer":[[0,0],[12,0],[12,8],[0,8]]},
 "corridors":[{"id":"hall","outer":[[0,3],[12,3],[12,5],[0,5]]}],
 "cores":[{"id":"stair","outer":[[10,5],[12,5],[12,8],[10,8]]}],
 "templates":[{"id":"unit-A","outer":[[0,0],[4,0],[4,3],[0,3]],
   "doors":[{"id":"entry","segment":[[1,3],[2,3]],"connect_to":"hall"}]}],
 "placements":[{"id":"A101","template":"unit-A","origin":[0,0],"rotation_deg":0}]}
```

Polygons may include `holes`, each a coordinate ring. Geometry may be concave but must be valid. `origin` is translation after counterclockwise rotation about template coordinate origin (0,0), in declared units. Corridor / core IDs and placement IDs must be unique across regions. Entry segments must lie on the unit boundary and on their named corridor boundary in world coordinates. Doors are explicit, not automatically created. Unknown or absent entry data is flagged, not inferred. Unit footprint, shell, corridors and cores are separate semantic layers. Positive-area overlaps among any two regions are conflicts (edges may touch). Areas outside the shell and residual shell coverage are audited. Core/corridor overlap is not assumed valid; if a source expresses an intentional overlap, adjust explicit polygon zoning or interpret the flag. 
The default tolerance 1e-6 is in drawing units: area threshold equals tolerance squared, and door geometry is compared inside a boundary buffer. Floating point cannot certify construction precision. 
Exports: JSON audit plus optional SVG preview (red marking conflicts, translucent outlines) and DXF R2010 modelspace, preserving units. The DXF is a simple geometric study, not a construction drawing; holes are separate lines, text IDs label regions. Exit 0 = no detected conflicts; 1 = report exists but unresolved checks (no automatic pass); 2 = invalid input or export error. Residual shell area is not a failure by itself because it may indicate intentional unmodelled space.

Optional `--semantic assembled.json` writes the floorplan-typology-analyzer schema: region IDs and polygons, `use` equal to core/corridor/unit, shell and validated door segments. These labels are footprint types, not individual room uses. Invalid or unknown door connections remain only in the assembly audit.

Invalid assemblies do not write semantic output unless `--allow-invalid-semantic-preview` is passed; any previous file at that path is explicitly marked stale in the new audit and left untouched. Invalid doors are red in SVG and placed on ENTRY_INVALID in DXF. SVG coordinates are translated to a local preview origin to avoid far-from-origin rounding, while DXF and JSON preserve original model coordinates. This is not alignment between drawings.
