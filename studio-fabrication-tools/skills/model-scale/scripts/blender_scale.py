"""Blender background runner: write a separate .blend with scaled static geometry."""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

p = argparse.ArgumentParser()
p.add_argument("output", type=Path)
p.add_argument("ratio", help="e.g. 1:300 or 100:300")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
out = a.output.resolve()
if not bpy.data.filepath or out.exists() or out.suffix.lower() != ".blend":
    p.error("Open a saved source .blend and choose a new .blend output")
try:
    x, y = map(float, a.ratio.split(":"))
    ratio = x / y
except (ValueError, ZeroDivisionError):
    p.error("Expected a positive ratio like 1:300")
if x <= 0 or y <= 0 or not math.isfinite(ratio) or ratio <= 0:
    p.error("Expected a positive finite ratio")
if len(bpy.data.scenes) != 1:
    p.error("Prepare a static single-scene copy")
objs = set(bpy.context.scene.objects)
supported = {"MESH", "CURVE", "SURFACE", "FONT", "META"}
if not any(o.type in supported for o in objs):
    p.error("No supported geometry")
if any(o.library or o.constraints or o.animation_data or
       (o.parent and o.parent not in objs) or
       (o.type == "EMPTY" and o.instance_type != "NONE") or
       (o.type not in supported | {"CAMERA", "LIGHT", "EMPTY"}) for o in objs):
    p.error("Prepare a static non-linked copy without constraints or collection instances")

def bounds():
    deps = bpy.context.evaluated_depsgraph_get()
    pts = [ev.matrix_world @ Vector(v) for o in objs if o.type in supported
           for ev in (o.evaluated_get(deps),) for v in ev.bound_box]
    return [max(v[i] for v in pts) - min(v[i] for v in pts) for i in range(3)]

before = bounds()
for o in objs:
    if not o.parent and o.type not in {"CAMERA", "LIGHT"}:
        o.matrix_world = Matrix.Scale(ratio, 4) @ o.matrix_world
bpy.context.view_layer.update()
after = bounds()
if not all(math.isclose(v * ratio, w, rel_tol=2e-5, abs_tol=1e-6)
           for v, w in zip(before, after)):
    p.error("Measured geometry did not scale uniformly; no file written")
print("World bounds (Blender units):", before, "->", after)
bpy.ops.wm.save_as_mainfile(filepath=str(out))
