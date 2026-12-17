---
name: model-scale
description: Create a separate scaled copy of Rhino, Blender or SketchUp geometry from a requested ratio such as 1:300, preserving relative geometry and reporting units and before/after dimensions. Use for modeled geometry, not PDF drawing viewport scales.
---

Interpret ratios as output size divided by input size. If scaling a model already at 1:100 to 1:300, use 100:300, not 1:300. Keep source units and transform around a single origin. Do not scale drawings, dimensions, layout sheets or printer settings as if they were geometry. Save to a new file.

- Blender: use `scripts/blender_scale.py` with Blender's background runner. It transforms hierarchy roots once. For constrained, animated or shared scenes, prepare a static copy instead.
- Rhino: open a saved working copy, select geometry, then run `scripts/rhino_scale.py` from Rhino's Python editor. Inspect the reported world bounds and save that copy. The original is not used as an output.
- SketchUp: open a saved working copy, exit nested editing, and run `scripts/sketchup_scale.rb` via the Ruby console. Only selected root geometry is transformed. Use Undo if inspection fails.

Report an axis dimension in source units and the expected scaled value. A small scaled detail may disappear in printing; flag it rather than inflating automatically.
