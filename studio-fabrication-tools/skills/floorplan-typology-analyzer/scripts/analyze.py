#!/usr/bin/env python3
"""Area and adjacency analysis of explicitly documented space polygons."""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union

UNITS={"mm":.001,"cm":.01,"m":1.0,"in":.0254,"ft":.3048}

def point(p):
    if not isinstance(p,(list,tuple)) or len(p)!=2 or not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in p):
        raise ValueError("Expected a finite 2D coordinate")
    return tuple(p)

def poly(d):
    p=Polygon([point(v) for v in d["outer"]],[[point(v) for v in h] for h in d.get("holes",[])])
    if not p.is_valid or p.is_empty or p.area<=0:
        raise ValueError("Invalid or empty polygon; correct source, not automatically repaired")
    return p

def from_dxf(path,mapping,units):
    import ezdxf
    doc=ezdxf.readfile(path)
    expected={"in":1,"ft":2,"mm":4,"cm":5,"m":6}[units]
    ins=int(doc.header.get("$INSUNITS",0))
    if ins not in (0,expected):
        raise ValueError("DXF INSUNITS disagrees with --units; rescale explicitly first")
    spaces=[]
    excluded={}
    for e in doc.modelspace():
        layer=e.dxf.layer
        if layer not in mapping:
            continue
        typ=e.dxftype()
        if typ=="LWPOLYLINE":
            pts=list(e.get_points("xyb"))
            ok=e.closed and not any(p[2] for p in pts) and abs(e.dxf.elevation)<1e-9 and tuple(e.dxf.extrusion)==(0,0,1)
            coords=[list(p[:2]) for p in pts]
        elif typ=="POLYLINE" and e.is_2d_polyline:
            pts=list(e.vertices)
            ok=e.is_closed and all(not v.dxf.bulge and abs(v.dxf.location.z)<1e-9 for v in pts) and abs(e.dxf.elevation.z)<1e-9 and tuple(e.dxf.extrusion)==(0,0,1)
            coords=[[v.dxf.location.x,v.dxf.location.y] for v in pts]
        else:
            ok=False
        if not ok:
            excluded[typ]=excluded.get(typ,0)+1
            continue
        spaces.append({"id":e.dxf.handle,"use":mapping[layer],"outer":coords})
    if excluded:
        raise ValueError("Unsupported entities on mapped room layers: "+str(excluded))
    return {"units":units,"spaces":spaces,"doors":[],"source_limit":"DXF has no explicit shell or door semantics","source_warnings":[{"issue":"INSUNITS is unitless; explicit units assumed"}] if ins==0 else []}

def analyze(d,tol=1e-6):
    if not math.isfinite(tol) or tol<=0:
        raise ValueError("Tolerance must be positive and finite")
    if d["units"] not in UNITS: raise ValueError("Unsupported units")
    spaces={}
    for s in d["spaces"]:
        i=s["id"]
        if not isinstance(i,str) or not i or i in spaces: raise ValueError("Each space needs unique nonempty string ID")
        use=s.get("use","unknown")
        if not isinstance(use,str) or not use.strip(): raise ValueError("Use must be explicit text or omitted")
        spaces[i]=(poly(s),use)
    if not spaces: raise ValueError("No space polygons")
    shell=poly(d["shell"]) if "shell" in d else None
    union=unary_union([p for p,_ in spaces.values()])
    metrics=[]; uses={}; warnings=list(d.get("source_warnings",[])); neighbors=[]; overlaps=[]; links=[]
    for i,(p,use) in spaces.items():
        metrics.append({"id":i,"use":use,"area":p.area,"perimeter":p.length,"centroid":list(p.centroid.coords)[0],"compactness_4piA_P2":4*math.pi*p.area/(p.length*p.length)})
        uses[use]=uses.get(use,0)+p.area
        if shell is not None and p.difference(shell).area>tol*tol: warnings.append({"space":i,"outside_shell_area":p.difference(shell).area})
    for (a,(p,_)),(b,(q,_)) in itertools.combinations(spaces.items(),2):
        area=p.intersection(q).area
        shared=p.boundary.intersection(q.boundary).length
        if area>tol*tol: overlaps.append({"ids":[a,b],"area":area})
        if shared>tol: neighbors.append({"ids":[a,b],"shared_boundary":shared,"overlap_area":area})
    door_ids=set()
    for door in d.get("doors",[]):
        i=door["id"]; between=door["between"]
        if not isinstance(i,str) or not i or i in door_ids: raise ValueError("Duplicate or missing door ID")
        door_ids.add(i)
        if len(between)!=2 or between[0]==between[1] or any(x not in spaces for x in between): raise ValueError("Door references two distinct known spaces")
        pts=[point(x) for x in door["segment"]]
        if len(pts)!=2: raise ValueError("Door segment requires two points")
        seg=LineString(pts)
        consistent=seg.length>tol and all(spaces[x][0].boundary.buffer(tol).covers(seg) for x in between)
        result={"id":i,"ids":between,"width":seg.length,"valid_geometry":consistent}
        links.append(result)
        if not consistent: warnings.append({"door":i,"issue":"segment does not lie on both declared space boundaries"})
    result={"units":d["units"],"metres_per_unit":UNITS[d["units"]],"linear_tolerance":tol,"spaces":metrics,"use_area_sum":uses,"space_area_sum":sum(p.area for p,_ in spaces.values()),"union_area":union.area,"shared_boundaries":neighbors,"overlap_pairs":overlaps,"door_links":links,"warnings":warnings,"source_limit":d.get("source_limit")}
    if shell is not None:
        covered=union.intersection(shell).area
        result.update(shell_area=shell.area,covered_shell_area=covered,uncovered_shell_area=shell.difference(union).area,outside_shell_area=union.difference(shell).area,coverage_ratio=covered/shell.area)
    return normalize_report(result)

def normalize_report(r):
    u=r["metres_per_unit"];u2=u*u
    r["metric_si"]={"spaces":[{"id":s["id"],"area_m2":s["area"]*u2,"perimeter_m":s["perimeter"]*u} for s in r["spaces"]],
        "use_area_sum_m2":{k:v*u2 for k,v in r["use_area_sum"].items()},
        "shared_boundaries":[{"ids":x["ids"],"shared_boundary_m":x["shared_boundary"]*u} for x in r["shared_boundaries"]],
        "overlaps":[{"ids":x["ids"],"area_m2":x["area"]*u2} for x in r["overlap_pairs"]],
        "door_links":[{"id":x["id"],"width_m":x["width"]*u,"valid_geometry":x["valid_geometry"]} for x in r["door_links"]]}
    for k in ("space_area_sum","union_area","shell_area","covered_shell_area","uncovered_shell_area","outside_shell_area"):
        if k in r:r["metric_si"][k+"_m2"]=r[k]*u2
    return r

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path);p.add_argument("--output",required=True,type=Path);p.add_argument("--layer-map",type=Path);p.add_argument("--units",choices=UNITS);p.add_argument("--tolerance",type=float,default=1e-6)
    a=p.parse_args(argv)
    try:
        if a.input.resolve()==a.output.resolve(): raise ValueError("Refuse to overwrite input")
        if a.input.suffix.lower()==".dxf":
            if not a.layer_map or not a.units: raise ValueError("DXF requires --layer-map and --units")
            d=from_dxf(a.input,json.loads(a.layer_map.read_text()),a.units)
        else:
            d=json.loads(a.input.read_text())
            if a.units and a.units!=d["units"]: raise ValueError("Units mismatch")
        r=analyze(d,a.tolerance)
        a.output.write_text(json.dumps(r,indent=2),encoding="utf8")
    except Exception as e:
        print("error:",e,file=sys.stderr);return 2
    return 1 if r["warnings"] or r["overlap_pairs"] else 0
if __name__=="__main__":sys.exit(main())
