# Semantic input

All coordinates are in the declared model unit, either mm, cm, m, in or ft. No model-to-paper scaling. JSON example:
```json
{"units":"m","shell":{"outer":[[0,0],[10,0],[10,6],[0,6]]},
 "spaces":[{"id":"a","use":"living","outer":[[0,0],[5,0],[5,6],[0,6]]},
           {"id":"b","use":"bedroom","outer":[[5,0],[10,0],[10,6],[5,6]]}],
 "doors":[{"id":"d1","between":["a","b"],"segment":[[5,2],[5,3]]}]}
```
Each polygon may include `holes` (list of rings). No implicit closure assumptions beyond standard polygon closure. Door segments are validated geometrically against both boundaries; invalid ones are recorded, not inferred. Shell is optional; coverage/outside estimates then omitted. Shared edges shorter than linear tolerance are not adjacent.

DXF mode uses layer map `{"LIVING":"living","ROOM_OTHER":"unknown"}`. Each mapped closed straight 2D polyline is one independent polygon, not a nested hole or shell; holes/doors require semantic JSON. DXF handles become unique IDs. Unsupported mapped geometry is rejected or reported; use source geometry review before further work. The CLI outputs native-unit areas and lengths and a conversion factor to metres for comparison. No automatic room recognition, wall extraction, code compliance, inferred use, accessibility or egress judgment. Area is polygon area, not certified net usable area. Polygon topology operates in floating point.

The `metric_si` object duplicates volume-free area and linear metrics in square metres/metres for comparisons across input units. `space_area_sum` and `use_area_sum` may count overlap more than once; `union_area` is the geometric union. Do not treat a summed area as occupied coverage.
