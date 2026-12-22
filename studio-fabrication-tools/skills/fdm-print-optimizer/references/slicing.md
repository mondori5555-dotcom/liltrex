# Slicing, plate QA and reproducible outputs

Official [Bambu Studio CLI wiki](https://github.com/bambulab/BambuStudio/wiki/Command-Line-Usage) and [Docker run guide](https://github.com/bambulab/BambuStudio/wiki/Docker-Run-Guide) explain --slice 0 (all) or plate index, export, complete machine/process/filament profiles and command precedence. Installed executable --help is authoritative for version. Save profile version and original, do not alter shared defaults. Never predict hours from mesh volume.

Example with explicit verified complete machine/process/filament JSON:
```bash
bambu-studio --arrange 0 --orient 0 --load-settings 'machine.json;process.json' --load-filaments 'filament.json' --slice 0 --export-3mf out_sliced.3mf input.3mf
```
For native already configured projects, keep original settings when correct and omit overrides. For cloud AppImage use extracted AppRun with correct APPDIR when available; do not assume paths/version from earlier projects. Plain 3MF geometry-only candidates from our script intentionally have no Bambu printer or slicer metadata; slice with complete verified profiles. If CLI import/export fails, use GUI when permitted or export transformed STLs + manifest, and disclose. Never tag plain 3MF as Bambu native or write fake slice_info.

```bash
python scripts/optimize_stl.py manifest.json --printer h2s --out /new/empty/folder
python scripts/audit_3mf.py out_sliced.3mf --expected-count 7 --max-hours 10 --printer h2s
python scripts/audit_3mf.py --self-test
```

Manifest schema:
```json
{"parts":[
 {"id":"housing","path":"housing.stl","qty":1,"role":"structure","orientations":["z+","x+"],"support":true,"pad_mm":12},
 {"id":"pin","path":"pin.stl","qty":4,"role":"fit","orientations":["z+"],"support":false},
 {"id":"figurine","path":"figurine.stl","qty":1,"role":"decorative","orientations":["auto"],"support":true}
]}
```
Units explicitly mm. Orientation z+ is original, z- flips, x±/y± set indicated original axis upward. Use only approved orientations when strength/surface matters. In-plane angles tested 0/45/90/135 degrees by default. Footprint packing uses padded raster silhouettes, not real slicer support envelopes or sequential toolhead clearance. It exports per-plate generic 3MF, JSON report and padded footprint preview; explicit omissions/invalid geometry stop export. Run on a copy and compare output. Use a configurable margin and support pad. Worst-case support needs extra separation; inspect actual sliced previews. For native 3MF preserve rich per-object and machine metadata rather than re-exporting as generic geometry.

Audit validates Bambu-generated ZIP and compares expected metadata object counts, skipped/outside flags, nonempty G-code member, nozzle, time/weight and profile identification where present. Verify names and quantities from exact manifest, compare toolpaths and actual visible layers. A missing printer ID is a warning unless project config confirms profile. Audit does not parse every motion command, prove actual print stability, or determine fit/strength. A pass is metadata audit pass only.

Fixed mixed-bed plan: `--beds h2s,h2s,h2s,a1 --attempts 3`. The script tries multiple greedy sort orders but is not an exact solver. A failed plan emits no 3MF and reports unplaced IDs. A mixed-bed job can fail even when summed padded area is below available bed area: narrow gaps, irregular geometry, tall-part stability, and support envelopes constrain placement. Sector splitting with a revalidated joint can improve fit, but requires checking the assembled mechanism and all parts. Do not declare success from area or silently superpose parts. Keep exact counts; consider orientation constraints, part redesign/splitting with assembly revalidation, backtracking/solver or revised time/plate limits; actual slice with each bed profile and object-specific supports.

## Serial slicer comparison helper
Rather than changing global presets or blindly reslicing, create an explicit plan listing each native Bambu project or geometry candidate and its verified full profile files (exported trusted settings). Execute serially:
```json
{"cases":[
 {"id":"baseline","project":"native_baseline.3mf","expected_count":7,"printer":"h2s","max_hours":10},
 {"id":"easy_support","project":"plate3.3mf","machine":"h2s_04_full.json","process":"pla_tree_easy_full.json","filament":"pla_basic_full.json","expected_count":7,"printer":"h2s","max_hours":10}
]}
```
```bash
python scripts/slice_variants.py plan.json --slicer /path/to/bambu-studio --out /new/empty/comparison
```
The helper captures independent logs, does not alter source files or request printing, retains original orientations and placements, checks count/profile/time/status, and ranks metadata-passing alternatives by material then time. It cannot assess functional surfaces or mechanical safety. Only choose candidates that pass all manual/agent preview and assembly gates; a low-g invalid attempt must never win. For larger jobs use appropriate timeout and bounded retries. Compare per-object support, interface and walls via native slicer settings where possible; when only generic geometry is available, the whole plate uses explicitly loaded process profile unless separately grouped. Keep fit/load parts protected: do not blanket-reduce wall loops, infill or structural layer count.
