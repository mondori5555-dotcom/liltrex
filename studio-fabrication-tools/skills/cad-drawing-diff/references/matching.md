# Matching and scope

Supported modelspace entity geometry: XY LINE, straight XY LWPOLYLINE and 2D POLYLINE (open/closed), ARC, CIRCLE, TEXT, and MTEXT. Non-XY geometry, nonzero Z, 3D polylines, nonzero polyline widths, bulges, splines, inserts, dimensions, hatches and layouts are excluded and reported. Use `--strict` to reject incomplete scope. Explode blocks only in a separately authorized source copy; do not modify originals. 
Explicit `--units` must agree with nonzero DXF INSUNITS in both files. Unitless source is accepted only because the user explicitly supplies units, but flagged in the report and causes exit 1 (or 2 in strict mode). No registration is guessed. Optional explicit `--registration registration.json` maps the new drawing into old coordinates using documented anchors and the declared unit conversion.

Unchanged: same kind, layer, supported style attributes, text and canonical geometry within tolerance. Reversed lines and open polylines, rotated/reversed closed-polyline vertex lists, and entity order do not count as changes. No conversion from a fragmented multi-line chain into a single polyline. Arc uses positive CCW sweep; start angle wrapping is normalized; direction or sweep changes are tracked.
Unchanged matching is maximum-cardinality bipartite pairing with complete local candidate bins. Dense coincident drawings can still be computationally expensive. Remaining same-type candidates are considered modified only if their geometric distance meets the explicit threshold and the best candidate is unique in both directions. Discrete text/style differences may be modifications when geometry matches; far or ambiguous pairs stay added/removed. Distance is maximum vertex displacement after topology-compatible alignment, plus normalized radius/angle metrics for circular entities. Text rotation metric approximates displacement over text height, not layout extents. Text angle and geometric scalar tolerances are in their derived drawing-model quantity. Modified is a geometric heuristic, not a semantic identity; review manually. 
SVG audit shows unchanged gray, old removed/modified red and new added/modified green. No sheet layout, font rendering, exact text glyph metrics, true colors beyond entity attributes, nested blocks, xrefs, external reference resolution, or 3D. Arc drawing sampled for illustrative SVG only.
Exit codes: 0 no differences and no exclusions; 1 differences or excluded entities (report written); 2 invalid input / parse / unit mismatch / strict exclusions. JSON reports original DXF handles for tracing, never for semantic matching.

SVG coordinates are translated to a local preview origin for numerical readability (the JSON and input remain in original world coordinates). This is only a display transformation, not registration/alignment. Local bins restrict candidate comparisons, but worst-case many identical/coincident entities remain dense; benchmark ordinary dispersed linework, then review actual runtime on real DWGs exported to DXF.

## Optional explicit registration

```json
{"new_units":"m","anchors":[
 {"old":[1000,2000],"new":[0,0]},
 {"old":[1000,3000],"new":[1,0]},
 {"old":[0,2000],"new":[0,1]}],
 "check_points":[{"old":[0,3000],"new":[1,1]}]}
```
Run with `--units mm --registration registration.json --registration-tolerance 0.05`. At least three non-collinear known correspondences, and a separate measured check point are required. Known unit scale is applied first, then a planar proper rotation and translation fit. Reflection, duplicate/degenerate anchor pairs, unit mismatch or excessive residual rejects. New geometry in the JSON report is transformed into old drawing units/coordinates; input files remain untouched. Independent check residuals and transform are recorded. Anchors must be manually verified control points, not moved door jambs or revision features. No automatic matching of control points, scale estimation, affine warping, or survey georeferencing.
