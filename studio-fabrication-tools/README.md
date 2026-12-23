# Studio Fabrication Tools

Twelve local, file-based tools and Codex skills for architectural-model preparation. No account, network connection or API key is needed at runtime. Full project files are deliberately not included.

| Skill | What it does | Output |
|---|---|---|
| [Model Scale](skills/model-scale/SKILL.md) | Rhino, Blender, SketchUp: apply a shared-origin ratio such as 1:300. Scale a static 1:100 model to 1:300 by using a 1/3 factor. | A separate model file |
| [DXF Review](skills/dxf-review/SKILL.md) | Detect coincident line pairs, hatch bleed into declared door clearance boxes, and rectangular core guide mismatches. | JSON findings with DXF handles |
| [STL Plate Pack](skills/stl-plate-pack/SKILL.md) | Try multiple sort orders, placement scores and Z rotations. Prioritize more pieces, then compact placement, keeping scale and the original bottom orientation. | One generic multi-object 3MF and a JSON fit report |
| [Panel PDF Preflight](skills/panel-pdf-preflight/SKILL.md) | Compare effective page dimensions, orientation, page count, file size and visual ink near sheet edges to the submission brief. | Read-only JSON review flags |
| [STL Mesh Preflight](skills/stl-mesh-preflight/SKILL.md) | Check seams, shell connectivity, inconsistent normals, height and down-facing candidates before slicing. | Read-only JSON with sample face locations |
| [Reference to Print](skills/reference-to-print/SKILL.md) | Translate a visual shape into a usable object and carry it through measurements, parametric CAD, assembly checks and export. | Editable CAD, STL and a generic 3MF layout |
| [FDM Print Optimizer](skills/fdm-print-optimizer/SKILL.md) | Closed-mesh and orientation screening, padded silhouette plate packing, mixed H2S/A1 allocation, Bambu Studio CLI slicing and metadata auditing. | Generic 3MF candidates, plate manifest, independently audited slicer metrics |
| [Floor-plan Typology Analyzer](skills/floorplan-typology-analyzer/SKILL.md) | Quantify labelled space areas, adjacency, door connectivity, shell coverage and overlap from declared vector geometry. | JSON metrics in model units and SI |
| [CAD Drawing Diff](skills/cad-drawing-diff/SKILL.md) | Compare DXF revisions with explicit units, checked rigid registration and tolerance-aware entity matching. | JSON changes and SVG overlay |
| [Typical Floor Assembler](skills/typical-floor-assembler/SKILL.md) | Place verified unit templates using rigid transforms; audit corridor entries, containment and overlap. | Audit JSON, semantic JSON, DXF and SVG |
| [Plan to Axonometric](skills/plan-to-axonometric/SKILL.md) | Project explicit walls, openings, slabs and furniture through a defined cut plane; hide obscured line intervals. | Editable 2D projected DXF and scaled SVG |
| [City Axonometric Generator](skills/city-axonometric-generator/SKILL.md) | Extrude documented footprint polygons and known heights in a shared local metric frame. | Hidden-line vector DXF, scaled SVG and report |

## Quick start

Python 3.10+; install the PDF and DXF dependencies in a virtual environment with `python -m pip install -r requirements.txt`. The original STL plate-pack and mesh-preflight CLIs use only the standard library; the FDM optimizer has optional NumPy, SciPy and Pillow dependencies. Run from the repository root:

```sh
python tests/samples.py generated-examples
python skills/dxf-review/scripts/review.py generated-examples/clean.dxf --config generated-examples/checks.json
python skills/stl-plate-pack/scripts/pack.py --printer a1 --output generated-examples/plate.3mf generated-examples/part1.stl generated-examples/part2.stl generated-examples/part3.stl generated-examples/part4.stl
python skills/stl-mesh-preflight/scripts/preflight.py generated-examples/part1.stl --overhang-deg 45
python -m unittest discover -s tests -v
```

For Blender:
```sh
blender -b original.blend -t 2 --python-exit-code 2 -P skills/model-scale/scripts/blender_scale.py -- scaled.blend 1:300
```
See each skill for Rhino's Python editor and SketchUp's Ruby-console instructions. Native Rhino and SketchUp host behavior has not been tested. Work on a separate copy. For Codex, put the skill folders in your project's skill directory (for example `.agents/skills/`), retaining each folder’s `scripts/` and `SKILL.md`.

The DXF tool leaves source files untouched. Use a project clearance/core reference; core guides are closed, unrotated rectangles, not arbitrary wall outlines. It doesn't explode blocks or verify curved hatch loops; read the coverage notes and inspect flagged cases. If found, conditions such as unsupported hatch boundaries or unplaced parts give exit status 1 (errors in invocation give status 2).

The packer uses conservative axis-aligned rectangles after rotation. It will not interlock irregular silhouettes, guarantee a global optimum, generate supports, check sequential printing, or slice. Unplaced parts prevent 3MF export unless you explicitly pass `--allow-partial`; the exit status stays 1. Use `--volume X Y Z` for an alternative volume. Printer presets are nominal dimensions: [Bambu A1 guide](https://cdn1.bambulab.com/documentation/quick-start-a75adcb1d5d5e/Quick%20Start%20Guide%20for%20A1.pdf#page=22), [Bambu H2S specs](https://blog.bambulab.com/h2s-the-ultimate-single-nozzle-3d-printer-now-bigger-than-ever/). Always verify slicer keep-out zones, printer profiles, supports and sliced toolpaths before running a job. No G-code or printer profile is generated.


For a real architectural panel, substitute its actual filename and instructions:
```sh
python skills/panel-pdf-preflight/scripts/preflight.py submission.pdf --paper A1 --orientation landscape --pages 1 --safe-mm 5 --max-mb 20
```
Visible ink inside the safe margin invites review; for intentional full bleed use `--safe-mm 0`. The STL checker reports candidate problem faces, not a verdict on printability. Use exit status 1 as a review flag and inspect the output in Bambu Studio or your slicer before starting the job.


[The reference-to-print demo](skills/reference-to-print/references/demo.md) builds a
folded-wing phone cradle with OpenSCAD and checks the output with the mesh and
plate tools above. For a static, small-scale example (not a load-rated design):

```sh
python skills/reference-to-print/scripts/build_demo.py --out generated-demo --printer a1
```

## FDM print optimization

```sh
python -m pip install -r skills/fdm-print-optimizer/requirements.txt
python skills/fdm-print-optimizer/scripts/test_optimizer.py
python skills/fdm-print-optimizer/scripts/audit_3mf.py --self-test
python skills/fdm-print-optimizer/scripts/optimize_stl.py manifest.json --beds h2s,h2s,h2s,a1 --out generated-print
```

The [FDM optimizer skill](skills/fdm-print-optimizer/SKILL.md) includes [manifest and CLI examples](skills/fdm-print-optimizer/references/slicing.md), [support and material settings](skills/fdm-print-optimizer/references/settings.md), and [engineering verification guidance](skills/fdm-print-optimizer/references/engineering.md). Use Bambu Studio and full verified presets for actual slicing; this tool never sends a print to hardware. Geometric packing success or sliced metadata does not certify strength, fit, support removal or safe operation. Review preview and assembled parts before release.

## Architectural CAD geometry suite

Five interoperable, source-preserving tools for explicit architectural geometry. They do not infer undocumented geometry or automatic registration from arbitrary scans. The [synthetic, reproducible demo](examples/cad-suite/README.md) runs every tool, asserts known numeric results, catches an intentionally overlapping placement and moved door jamb, rejects a missing height, and reopens the exported DXF files with ezdxf.

```sh
python -m pip install "ezdxf>=1.4,<2" "shapely>=2,<3"
python examples/cad-suite/run_demo.py --out generated-cad-demo
```

![Synthetic CAD geometry suite preview](examples/cad-suite/preview.png)

The examples use generated data only. The vector outputs are editable design/review drawings, not surveyed construction documents or certified building-code checks.

