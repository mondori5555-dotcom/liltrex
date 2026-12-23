# Reproducible CAD geometry suite

One synthetic workflow, no original project files. Run from the toolkit directory:

```sh
python -m pip install "ezdxf>=1.4,<2" "shapely>=2,<3"
python examples/cad-suite/run_demo.py --out generated-cad-demo
```

The demo asserts numerical results instead of checking that files merely exist:

- Floor assembly and typology: 200 m² shell, 136 m² assigned, 64 m² unassigned, four geometrically valid declared corridor-entry segments; a repeated placement must fail the overlap audit.
- Drawing revision: explicitly registered metre and millimetre DXFs with reversed geometry/order and duplicate entity multiplicity; equivalent model means 7 unchanged, a deliberately moved jamb remains one 100 mm modification.
- Unit axonometric: explicit wall, opening, furniture and 1,600 mm cut parameters; projected vector SVG/DXF, no guessed wall heights.
- Urban axonometric: two adjacent synthetic 100 m² footprints with explicitly known 4/12 m heights; missing height rejected.
- Generated DXFs reopened with ezdxf. Native CAD GUI visual validation and real building compliance are not asserted.

See `demo-summary.json` in the generated output and inspect the SVGs and DXFs. A nonzero validation exit is meaningful; don't treat it as a successful clean release.

## Verification of this release

40 automated unit/regression tests passed (typology 5, diff 9, floor assembly 6, unit axonometric 11, city axonometric 9), in addition to the integrated demo above and independent SVG rendering. The checked output is [verified-result.json](verified-result.json).
