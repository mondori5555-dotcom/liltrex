"""Audit STL seams and geometric overhang candidates in input print orientation."""
import argparse
from collections import defaultdict
import math
from pathlib import Path
import re
import struct
import sys
import json

def read_stl(path):
    data=path.read_bytes()
    if len(data)>=84 and len(data)==84+50*struct.unpack_from("<I",data,80)[0]:
        tris=[tuple(tuple(r[i:i+3]) for i in (3,6,9)) for r in struct.iter_unpack("<12fH",data[84:])]
    else:
        s=data.decode("ascii")
        if not re.match(r"\s*solid\b",s,re.I) or not re.search(r"\bendsolid\b",s,re.I):
            raise ValueError("Unknown STL encoding")
        xyz=[tuple(map(float,m.split())) for m in re.findall(r"^\s*vertex\s+(\S+\s+\S+\s+\S+)\s*$",s,re.I|re.M)]
        if len(xyz)%3 or len(re.findall(r"^\s*endfacet\s*$",s,re.I|re.M))*3!=len(xyz):
            raise ValueError("Malformed ASCII STL facets")
        tris=[tuple(xyz[i:i+3]) for i in range(0,len(xyz),3)]
    if not tris or any(not math.isfinite(v) for t in tris for p in t for v in p):
        raise ValueError("No finite triangles")
    return tris

def norm(tri):
    a,b,c=tri
    u=[j-i for i,j in zip(a,b)];v=[j-i for i,j in zip(a,c)]
    n=[u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3] for i in range(3)]
    return n,math.hypot(*n)

def audit(path,a):
    ts=read_stl(path)
    lo=[min(p[i] for t in ts for p in t) for i in range(3)]
    hi=[max(p[i] for t in ts for p in t) for i in range(3)]
    dim=[q-p for p,q in zip(lo,hi)]
    edges=defaultdict(list)
    degenerates=0
    duplicates=0
    canonical=set()
    valid=[]
    for i,t in enumerate(ts):
        key=[tuple(round(x/a.weld_mm) for x in p) for p in t]
        n,m=norm(t)
        if len(set(key))<3 or m<=a.weld_mm**2:
            degenerates+=1
            continue
        signature=tuple(sorted(key))
        if signature in canonical:
            duplicates+=1
            continue
        canonical.add(signature)
        valid.append((i,t,n,m))
        for u,v in zip(key,key[1:]+key[:1]):
            edges[tuple(sorted((u,v)))].append((i,u<v))
    parent={i:i for i,_,_,_ in valid}
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    boundary=nonmanifold=winding=0
    for uses in edges.values():
        boundary+=len(uses)==1; nonmanifold+=len(uses)>2
        winding+=len(uses)==2 and uses[0][1]==uses[1][1]
        first=find(uses[0][0])
        for idx,_ in uses[1:]:
            parent[find(idx)]=first
    groups=defaultdict(list)
    for obj in valid: groups[find(obj[0])].append(obj)
    flags=[]
    for k,v in (("degenerate_triangles",degenerates),("duplicate_triangles",duplicates),
                ("boundary_edges",boundary),("nonmanifold_edges",nonmanifold),
                ("inconsistent_winding_edges",winding),("disconnected_shells",len(groups) if len(groups)>1 else 0)):
        if v:flags.append(dict(kind=k,count=v))
    if not valid:flags.append(dict(kind="no_valid_faces"))
    if a.max_z_mm is not None and dim[2]>a.max_z_mm:flags.append(dict(kind="build_height_exceeded",limit_mm=a.max_z_mm))
    flips=0
    if not (boundary or nonmanifold or winding):
        for fs in groups.values():
            # Shift origin before summing signed volumes to reduce cancellation.
            vol6=sum(sum((p[k]-lo[k])*n[k] for k in range(3)) for _,(p,_,_),n,_ in fs)
            if vol6<-(a.weld_mm**3):flips+=1
    if flips:flags.append(dict(kind="inward_wound_closed_shells",count=flips))
    area=0.;hot=[]
    # Suppress detection when shell orientation is not reliable; report why.
    reliable=bool(valid) and not (boundary or nonmanifold or winding or flips)
    if reliable:
        for i,t,n,m in valid:
            if max(p[2] for p in t)-lo[2]<=a.bed_mm:continue
            degrees=math.degrees(math.asin(min(1,max(0,-n[2]/m))))
            if degrees>a.overhang_deg+1e-7:
                surface=m/2; area+=surface
                hot.append((surface,dict(triangle=i+1,degrees_from_vertical=round(degrees,2),
                      centroid_mm=[round(sum(p[k] for p in t)/3,3) for k in range(3)],area_mm2=round(surface,3))))
        if hot:flags.append(dict(kind="downward_overhang_candidates",count=len(hot)))
    return dict(file=path.name,triangle_count=len(ts),bounds_xyz_mm=[round(d,4) for d in dim],
                shell_triangle_counts=sorted(map(len,groups.values()),reverse=True),findings=flags,
                overhang_evaluated=reliable,overhang_area_mm2=round(area,3) if reliable else None,
                overhang_examples=[r for _,r in sorted(hot,key=lambda v:-v[0])[:a.max_examples]])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stl",nargs="+",type=Path)
    p.add_argument("--overhang-deg",type=float,default=45)
    p.add_argument("--weld-mm",type=float,default=0.001)
    p.add_argument("--bed-mm",type=float,default=0.05)
    p.add_argument("--max-z-mm",type=float)
    p.add_argument("--max-examples",type=int,default=12)
    a=p.parse_args()
    if (not all(map(math.isfinite,[a.overhang_deg,a.weld_mm,a.bed_mm]+([] if a.max_z_mm is None else [a.max_z_mm]))) or
        not 0<=a.overhang_deg<=90 or not 0<a.weld_mm or a.bed_mm<0 or (a.max_z_mm is not None and a.max_z_mm<=0) or
        not 0<=a.max_examples<=100):
        p.error("Invalid threshold or build height")
    try: reports=[audit(f,a) for f in a.stl]
    except (OSError,ValueError,OverflowError) as e:p.error(str(e))
    print(json.dumps({"overhang_degrees_from_vertical":a.overhang_deg,"weld_grid_mm":a.weld_mm,
                      "files":reports},indent=2,ensure_ascii=False))
    return 1 if any(r["findings"] for r in reports) else 0

if __name__=="__main__":sys.exit(main())
