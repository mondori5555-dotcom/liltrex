"""Read-only architectural DXF quality checks."""
import argparse
from collections import defaultdict
import itertools
import json
import math
from pathlib import Path
import sys

import ezdxf

def close(a, b, tol):
    return math.dist(a, b) <= tol

def inside(p, poly):
    x, y = p[:2]
    return sum((a[1] > y) != (b[1] > y) and
               x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
               for a,b in zip(poly, poly[1:]+poly[:1])) % 2

def clip(poly, box):
    # Polygon intersection with an axis-aligned rectangle.
    for axis, limit, sign in ((0,box[0],1),(1,box[1],1),(0,box[2],-1),(1,box[3],-1)):
        if not poly:
            break
        out = []
        for a,b in zip(poly[-1:]+poly[:-1],poly):
            da, db = sign*(a[axis]-limit), sign*(b[axis]-limit)
            if (da >= 0) != (db >= 0):
                t = da/(da-db)
                out.append(tuple(a[i]+t*(b[i]-a[i]) for i in range(2)))
            if db >= 0:
                out.append(b)
        poly = out
    return poly

def area(poly):
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))) / 2

def rectangle(v, tol):
    lo = (min(x for x,y in v), min(y for x,y in v))
    hi = (max(x for x,y in v), max(y for x,y in v))
    if any(b-a <= tol for a,b in zip(lo,hi)):
        return None
    corners = list(itertools.product(*zip(lo,hi)))
    if len(v) == 4 and all(sum(close(c,p,tol) for p in v)==1 for c in corners):
        if all(abs(a[0]-b[0]) <= tol or abs(a[1]-b[1]) <= tol for a,b in zip(v,v[1:]+v[:1])):
            return (*lo,*hi)
    return None

def box_spec(raw):
    v=tuple(float(x) for x in raw)
    if len(v)!=4 or not all(map(math.isfinite,v)) or v[0]>=v[2] or v[1]>=v[3]:
        raise ValueError("Each box must be [xmin, ymin, xmax, ymax] with positive area")
    return v

def audit(doc, cfg, tol):
    msp = doc.modelspace()
    findings, missing = [], []
    def add(kind,e,**more):
        findings.append(dict(check=kind, handle=e.dxf.handle if e is not None else None, **more))
    grid = defaultdict(list)
    for e in msp.query("LINE"):
        p,q = map(tuple,(e.dxf.start,e.dxf.end))
        if close(p,q,tol):
            add("degenerate_line",e)
            continue
        def cell(v):
            return tuple(math.floor(x/tol) for x in v)
        for c in itertools.product(*(range(i-1,i+2) for i in cell(p))):
            for a,b,h in grid[c]:
                if close(p,a,tol) and close(q,b,tol):
                    add("duplicate_line",e, first=h)
                    break
            else:
                continue
            break
        grid[cell(p)].append((p,q,e.dxf.handle))
        grid[cell(q)].append((q,p,e.dxf.handle))

    doors = {k:box_spec(v) for k,v in cfg.get("doors",{}).items()}
    hatch_layers = {s.casefold() for s in cfg.get("hatch_layers",[])}
    hatch_count = 0
    for e in msp.query("HATCH"):
        if not doors or (hatch_layers and e.dxf.layer.casefold() not in hatch_layers):
            continue
        hatch_count += 1
        paths = list(e.paths)
        normal = tuple(e.dxf.extrusion)
        if (e.dxf.hatch_style != 0 or normal != (0,0,1) or not paths or
            any(not getattr(p,"is_closed",False) or len(getattr(p,"vertices",[])) < 3
                or any(abs(v[2]) > 1e-12 for v in p.vertices) for p in paths)):
            add("hatch_unverified",e, reason="Requires closed flat polygon boundaries and normal island style")
            continue
        polygons = [[tuple(v[:2]) for v in p.vertices] for p in paths]
        depths = [sum(inside(poly[0], other) for j,other in enumerate(polygons) if j != i)
                  for i,poly in enumerate(polygons)]
        for name,box in doors.items():
            overlap = sum((-1)**depth * area(clip(poly,box)) for poly,depth in zip(polygons,depths))
            if overlap > tol**2:
                add("hatch_in_door",e, zone=name, overlap_area=round(overlap,6))

    expected = {k:box_spec(v) for k,v in cfg.get("cores",{}).items()}
    core_layers = {s.casefold() for s in cfg.get("core_layers",[])}
    if expected and not core_layers:
        raise ValueError("Declare core_layers when declaring cores")
    matched = set()
    if expected:
        for e in msp:
            if e.dxf.layer.casefold() not in core_layers:
                continue
            if (e.dxftype() != "LWPOLYLINE" or not e.closed or tuple(e.dxf.extrusion)!=(0,0,1)
                or any(abs(b)>1e-12 for x,y,b in e.get_points("xyb"))):
                add("core_unverified",e, reason="Core guide must be a closed flat rectangular LWPOLYLINE")
                continue
            b = rectangle(list(e.get_points("xy")), tol)
            options = [name for name,target in expected.items() if b and all(abs(x-y)<=tol for x,y in zip(b,target))]
            if len(options) != 1:
                add("unexpected_core",e, measured=b, candidates=options)
            elif options[0] in matched:
                add("extra_core",e, core=options[0])
            else:
                matched.add(options[0])
        for name in expected.keys()-matched:
            add("missing_core",None, core=name, expected=expected[name])
    if not doors: missing.append("door_clearance_boxes_not_supplied")
    if doors and not hatch_count: missing.append("no_hatch_on_target_layers")
    if not expected: missing.append("core_references_not_supplied")
    if len(msp.query("INSERT")): missing.append("nested_block_contents_not_checked")
    return dict(units=doc.units, tolerance=tol, findings=findings, coverage_notes=missing)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("--config",type=Path)
    p.add_argument("--tol",type=float,default=0.05)
    a=p.parse_args()
    if not math.isfinite(a.tol) or a.tol<=0:
        p.error("--tol must be positive and finite")
    try:
        cfg=json.loads(a.config.read_text(encoding="utf-8")) if a.config else {}
        result=audit(ezdxf.readfile(a.source),cfg,a.tol)
    except (OSError, ValueError, TypeError, AttributeError, ezdxf.DXFError) as e:
        p.error(str(e))
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 1 if result["findings"] else 0

if __name__=="__main__":
    sys.exit(main())
