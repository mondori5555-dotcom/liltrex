#!/usr/bin/env python3
"""Audit and export explicit rigid unit placement in a typical floor."""
import argparse, itertools, json, math, sys
from pathlib import Path
from xml.sax.saxutils import escape
from shapely.geometry import Polygon, LineString
from shapely.affinity import rotate,translate
from shapely.ops import unary_union
UNITS={"in":1,"ft":2,"mm":4,"cm":5,"m":6}
def point(p):
    if not isinstance(p,(list,tuple)) or len(p)!=2 or not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in p):raise ValueError("Expected finite 2D coordinate")
    return tuple(p)
def polygon(d):
    p=Polygon([point(v) for v in d["outer"]],[[point(v) for v in h] for h in d.get("holes",[])])
    if not p.is_valid or p.is_empty or p.area<=0:raise ValueError("Invalid or empty polygon")
    return p
def ident(x):
    i=x["id"]
    if not isinstance(i,str) or not i:raise ValueError("ID must be nonempty text")
    return i
def transform(g,origin,angle):
    return translate(rotate(g,angle,origin=(0,0)),*origin)
def assemble(d,tol=1e-6):
    if d["units"] not in UNITS:raise ValueError("Unknown drawing units")
    if not math.isfinite(tol) or tol<=0:raise ValueError("Tolerance must be positive and finite")
    shell=polygon(d["shell"]);regions={};templates={};errors=[];doors=[]
    for kind,key in [("corridor","corridors"),("core","cores")]:
        for x in d.get(key,[]):
            i=ident(x)
            if i in regions:raise ValueError("Duplicate region ID: "+i)
            regions[i]=(kind,polygon(x))
    for t in d["templates"]:
        i=ident(t)
        if i in templates:raise ValueError("Duplicate template ID")
        gp=polygon(t);td=[];seen=set()
        for e in t.get("doors",[]):
            ei=ident(e)
            if ei in seen:raise ValueError("Duplicate template door ID")
            seen.add(ei)
            coords=[point(x) for x in e["segment"]]
            if len(coords)!=2:raise ValueError("Door requires a two-point segment")
            seg=LineString(coords)
            if seg.length<=tol:raise ValueError("Door segment too short")
            if not gp.boundary.buffer(tol).covers(seg):raise ValueError("Template door off unit outline: "+ei)
            td.append((ei,seg,e["connect_to"]))
        templates[i]=(gp,td)
    for x in d["placements"]:
        i=ident(x)
        if i in regions:raise ValueError("Duplicate region/placement ID: "+i)
        if x["template"] not in templates:raise ValueError("Unknown template "+str(x["template"]))
        if x.get("mirror",False) or "scale" in x:raise ValueError("No mirroring or scaling; use an approved separate template")
        o=point(x["origin"]);r=x.get("rotation_deg",0)
        if not isinstance(r,(int,float)) or not math.isfinite(r):raise ValueError("Invalid rotation")
        gp,td=templates[x["template"]]
        regions[i]=("unit",transform(gp,o,r))
        if not td:errors.append({"type":"unverified_entry","ids":[i]})
        for eid,seg,target in td:doors.append((i,eid,transform(seg,o,r),target))
    if not any(k=="unit" for k,p in regions.values()):raise ValueError("No unit placements")
    for i,(k,p) in regions.items():
        area=p.difference(shell).area
        if area>tol*tol:errors.append({"type":"outside_shell","ids":[i],"area":area})
    for (a,(ka,p)),(b,(kb,q)) in itertools.combinations(regions.items(),2):
        overlap=p.intersection(q).area
        if overlap>tol*tol:errors.append({"type":"overlap","ids":[a,b],"area":overlap})
    door_results=[]
    for i,eid,seg,target in doors:
        valid=target in regions and regions[target][0]=="corridor" and regions[target][1].boundary.buffer(tol).covers(seg) and regions[i][1].boundary.buffer(tol).covers(seg)
        door_results.append({"unit":i,"id":eid,"connect_to":target,"segment":[list(p) for p in seg.coords],"valid":valid})
        if not valid:errors.append({"type":"entry_connection","ids":[i,target],"door":eid})
    union=unary_union([p for k,p in regions.values()])
    groups={}
    for k,p in regions.values():groups[k]=groups.get(k,0)+p.area
    report={"units":d["units"],"tolerance":tol,"valid":not errors,"shell_area":shell.area,"covered_area":shell.intersection(union).area,"unassigned_shell_area":shell.difference(union).area,"outside_shell_area":union.difference(shell).area,"region_area_sum_by_kind":groups,"regions":[{"id":i,"kind":k,"area":p.area,"outer":[list(c) for c in p.exterior.coords],"holes":[[list(c) for c in h.coords] for h in p.interiors]} for i,(k,p) in regions.items()],"doors":door_results,"issues":errors}
    return report,shell,regions,doors
def svg(path,shell,regions,doors,report):
    bounds=unary_union([shell]+[p for _,p in regions.values()]).bounds
    x0,y0,x1,y1=bounds; pad=max(x1-x0,y1-y0)*.06;sw=max(x1-x0,y1-y0)*.004
    def pathdata(p):
        return " ".join("M "+" L ".join(f"{x-x0:.16g} {-(y-y0):.16g}" for x,y in ring.coords)+" Z" for ring in [p.exterior,*p.interiors])
    bad={i for e in report["issues"] for i in e["ids"]}
    c={"unit":"#b7d9ef","core":"#d2a7df","corridor":"#e6ce7b"}
    lines=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad} {-(y1-y0)-pad} {x1-x0+2*pad} {y1-y0+2*pad}">',f'<path d="{pathdata(shell)}" fill="none" stroke="black" stroke-width="{sw*2}" fill-rule="evenodd"/>']
    for i,(k,p) in regions.items():
        q=p.representative_point();stroke="#be2525" if i in bad else "#333"
        lines.append(f'<path d="{pathdata(p)}" fill="{c[k]}" fill-opacity=".5" fill-rule="evenodd" stroke="{stroke}" stroke-width="{sw}"/>')
        lines.append(f'<text x="{q.x-x0}" y="{-(q.y-y0)}" font-size="{sw*5}" text-anchor="middle">{escape(i)}</text>')
    for i,eid,s,t in doors:
        a,b=list(s.coords);color="#137b42" if next(x["valid"] for x in report["doors"] if x["unit"]==i and x["id"]==eid) else "#be2525"
        lines.append(f'<line x1="{a[0]-x0}" y1="{-(a[1]-y0)}" x2="{b[0]-x0}" y2="{-(b[1]-y0)}" stroke="{color}" stroke-width="{sw*2}"/>')
    path.write_text("\n".join(lines+["</svg>"]),encoding="utf8")
def dxf(path,shell,regions,doors,report):
    import ezdxf
    doc=ezdxf.new("R2010");doc.units=UNITS[report["units"]];m=doc.modelspace()
    for l,c in [("SHELL",7),("CORE",6),("CORRIDOR",2),("UNIT",4),("ENTRY",3),("ENTRY_INVALID",1),("LABEL",7)]:doc.layers.new(l,dxfattribs={"color":c})
    def outline(p,layer):
        for ring in [p.exterior,*p.interiors]:m.add_lwpolyline(list(ring.coords)[:-1],close=True,dxfattribs={"layer":layer})
    outline(shell,"SHELL")
    for i,(k,p) in regions.items():
        outline(p,k.upper());q=p.representative_point();m.add_text(i,dxfattribs={"layer":"LABEL","insert":(q.x,q.y),"height":max(shell.bounds[2]-shell.bounds[0],shell.bounds[3]-shell.bounds[1])*.012})
    for i,eid,s,t in doors:
        valid=next(x["valid"] for x in report["doors"] if x["unit"]==i and x["id"]==eid)
        m.add_line(*list(s.coords),dxfattribs={"layer":"ENTRY" if valid else "ENTRY_INVALID"})
    doc.saveas(path)
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("input",type=Path);p.add_argument("--output",type=Path,required=True);p.add_argument("--svg",type=Path);p.add_argument("--dxf",type=Path);p.add_argument("--semantic",type=Path);p.add_argument("--allow-invalid-semantic-preview",action="store_true");p.add_argument("--tolerance",type=float,default=1e-6);a=p.parse_args(argv)
    try:
        paths=[x.resolve() for x in [a.input,a.output,a.svg,a.dxf,a.semantic] if x is not None]
        if len(set(paths))!=len(paths):raise ValueError("Input/output paths must be distinct")
        r,s,regions,doors=assemble(json.loads(a.input.read_text()),a.tolerance)
        if a.semantic:
            r["semantic_export"]={"path":str(a.semantic),"status":"valid" if r["valid"] else "invalid-preview" if a.allow_invalid_semantic_preview else "skipped-invalid","previous_file_exists":a.semantic.exists()}
        a.output.write_text(json.dumps(r,indent=2),encoding="utf8")
        if a.svg:svg(a.svg,s,regions,doors,r)
        if a.dxf:dxf(a.dxf,s,regions,doors,r)
        if a.semantic and not r["valid"] and not a.allow_invalid_semantic_preview:
            print("warning: semantic export skipped because assembly invalid; any prior file is not current",file=sys.stderr)
        if a.semantic and (r["valid"] or a.allow_invalid_semantic_preview):
            semantic={"units":r["units"],"shell":{"outer":[list(c) for c in s.exterior.coords],"holes":[[list(c) for c in h.coords] for h in s.interiors]},"spaces":[{"id":x["id"],"use":x["kind"],"outer":x["outer"],"holes":x["holes"]} for x in r["regions"]],"doors":[{"id":x["unit"]+":"+x["id"],"between":[x["unit"],x["connect_to"]],"segment":x["segment"]} for x in r["doors"] if x["valid"]],"source_limit":"Unit labels describe footprints, not rooms. Invalid or unknown entries excluded; inspect assembly audit.","assembly_valid":r["valid"],"source_warnings":[] if r["valid"] else [{"issue":"Input is an explicitly invalid assembly preview; do not treat as validated"}]}
            a.semantic.write_text(json.dumps(semantic,indent=2),encoding="utf8")
    except Exception as e:print("error:",e,file=sys.stderr);return 2
    return 0 if r["valid"] else 1
if __name__=="__main__":sys.exit(main())
