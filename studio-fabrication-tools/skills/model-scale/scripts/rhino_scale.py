"""Run inside Rhino on a saved working copy, then inspect and save."""
from __future__ import print_function
import rhinoscriptsyntax as rs
import scriptcontext as sc

def run():
    if not rs.DocumentPath():
        raise RuntimeError("Save a separate working copy first")
    ids = rs.GetObjects("Select geometry in the working copy", preselect=True)
    if not ids:
        return
    if any(not rs.IsObjectNormal(i) or rs.IsAnnotation(i) for i in ids):
        raise RuntimeError("Select only unlocked, visible model geometry (no annotations)")
    a = rs.GetReal("From denominator (1 for full size)", 1.0, 0.000001)
    if a is None:
        return
    b = rs.GetReal("To denominator", 300.0, 0.000001)
    if b is None:
        return
    f = a / b
    undo = sc.doc.BeginUndoRecord("Scale model copy")
    try:
        before = rs.BoundingBox(ids)
        result = rs.ScaleObjects(ids, (0, 0, 0), (f, f, f), False)
        if not result or len(result) != len(ids):
            raise RuntimeError("Transform incomplete. Undo before saving.")
        after = rs.BoundingBox(result)
        print("Bounding diagonal in document units: {} -> {}".format(
            before[0].DistanceTo(before[6]), after[0].DistanceTo(after[6])))
    finally:
        if undo:
            sc.doc.EndUndoRecord(undo)

if __name__ == "__main__":
    run()
