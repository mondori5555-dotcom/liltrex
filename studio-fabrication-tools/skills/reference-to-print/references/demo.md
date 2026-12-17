# Folded wing cradle

A generic folded-wing sketch inspired two changes: the wings serve as paired
support surfaces, and the void between them lets fingers reach the back of a
phone. The two lips stop the phone sliding. This is one static part, not a
load rating, measured phone scan, or universal fit claim.

In a copy of the repository, install OpenSCAD and run from its root:

```sh
python skills/reference-to-print/scripts/build_demo.py --out generated-demo --printer a1
```

The default trial assumes a 77 mm wide phone/case, height clearance of 151 mm
and 12 mm thickness. Device thickness and width can be supplied as parameters.
The feet and lips print as part of the body. Stand the phone on the base
behind the two lips. Inspect the slice and verify stability with a lightweight
dummy model before using a phone. There is no charging-port hole in this demo.
A report saying the mesh is closed is not confirmation that the cradle grips.

The runner saves an editable SCAD file, a separate STL, a generic one-object 3MF,
a dimensioned concept card (SVG), and geometry/packing JSON. On failure it
preserves diagnostics rather than claiming a printable result. For a skill
installation without neighboring tools, run OpenSCAD directly on the source
and use another mesh checker or the slicer.
