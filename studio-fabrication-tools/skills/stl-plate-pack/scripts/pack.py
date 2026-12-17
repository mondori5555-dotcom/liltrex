"""Build a single-plate generic 3MF from STL files. Assumes mm."""
import argparse
from dataclasses import dataclass
import itertools
import json
import math
from pathlib import Path
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile

PRESETS = {"a1": (256,256,256), "h2s": (340,320,340)}
EPS = 1e-8

def read_stl(path):
    data = path.read_bytes()
    if len(data)>=84 and 84+50*struct.unpack_from("<I",data,80)[0]==len(data):
        tris = [tuple(tuple(t[i:i+3]) for i in (3,6,9))
                for t in struct.iter_unpack("<12fH",data[84:])]
    else:
        s=data.decode("ascii")
        if not re.match(r"\s*solid\b",s,re.I) or not re.search(r"\bendsolid\b",s,re.I):
            raise ValueError("Not a recognized ASCII or binary STL")
        verts=[tuple(map(float,m.split())) for m in re.findall(r"^\s*vertex\s+(\S+\s+\S+\s+\S+)\s*$",s,re.I|re.M)]
        if len(verts)%3 or len(re.findall(r"^\s*endfacet\s*$",s,re.I|re.M))*3!=len(verts):
            raise ValueError("Malformed STL facets")
        tris=[tuple(verts[i:i+3]) for i in range(0,len(verts),3)]
    if not tris or not all(math.isfinite(x) for t in tris for p in t for x in p):
        raise ValueError("Empty or nonfinite STL")
    return tris

def orient(tris, angle):
    s,c=math.sin(math.radians(angle)),math.cos(math.radians(angle))
    vertices={}
    faces=[]
    for t in tris:
        ids=[]
        for p in t:
            if p not in vertices:
                vertices[p]=len(vertices)
            ids.append(vertices[p])
        if len(set(ids))==3:
            faces.append(tuple(ids))
    if not faces:
        raise ValueError("STL has no triangles with distinct vertices")
    used=sorted(set(itertools.chain.from_iterable(faces)))
    index={old:new for new,old in enumerate(used)}
    original=list(vertices)
    points=[(original[i][0]*c-original[i][1]*s,original[i][0]*s+original[i][1]*c,original[i][2]) for i in used]
    faces=[tuple(index[i] for i in f) for f in faces]
    lo=[min(v[i] for v in points) for i in range(3)]
    sizes=tuple(max(v[i] for v in points)-lo[i] for i in range(3))
    return [tuple(x-lo[i] for i,x in enumerate(v)) for v in points],faces,sizes

def sizes(tris, angle):
    s,c=math.sin(math.radians(angle)),math.cos(math.radians(angle))
    xy=[(x*c-y*s,x*s+y*c) for t in tris for x,y,z in t]
    return tuple(max(col)-min(col) for col in zip(*xy))

@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float
    @property
    def right(self): return self.x+self.w
    @property
    def top(self): return self.y+self.h
    def overlaps(self,o):
        return min(self.right,o.right)-max(self.x,o.x)>EPS and min(self.top,o.top)-max(self.y,o.y)>EPS
    def contains(self,o):
        return self.x<=o.x+EPS and self.y<=o.y+EPS and self.right>=o.right-EPS and self.top>=o.top-EPS

def subtract(spaces, used):
    out=[]
    for r in spaces:
        if not r.overlaps(used):
            out.append(r)
            continue
        if used.x>r.x+EPS: out.append(Rect(r.x,r.y,used.x-r.x,r.h))
        if used.right<r.right-EPS: out.append(Rect(used.right,r.y,r.right-used.right,r.h))
        if used.y>r.y+EPS: out.append(Rect(r.x,r.y,r.w,used.y-r.y))
        if used.top<r.top-EPS: out.append(Rect(r.x,used.top,r.w,r.top-used.top))
    out=list(dict.fromkeys(out))
    return [r for i,r in enumerate(out) if not any(s.contains(r) for j,s in enumerate(out) if i!=j)]

def solve(variants, w, h, gap):
    ids=list(range(len(variants)))
    opts=[i for i in ids if variants[i]]
    orders=[opts]+[sorted(opts,key=lambda i,key=key:
            (key(min(variants[i],key=lambda v:v[1]*v[2])),-i),reverse=True)
            for key in (lambda v:v[1]*v[2],lambda v:max(v[1:]),lambda v:min(v[1:]),lambda v:v[1]+v[2])]
    orders+= [list(reversed(o)) for o in orders[1:]]
    results=[]
    for order in orders:
        for mode in range(3):
            free=[Rect(0,0,w+gap,h+gap)]
            placed={}
            for i in order:
                best=None
                for r in free:
                    for a,x,y in variants[i]:
                        dx,dy=r.w-x-gap,r.h-y-gap
                        if min(dx,dy)<-EPS: continue
                        criteria=[(min(dx,dy),max(dx,dy)),
                                  (r.w*r.h-(x+gap)*(y+gap),min(dx,dy)),
                                  (r.y+y,r.x)]
                        key=(*criteria[mode],r.y,r.x,a)
                        if best is None or key<best[0]:
                            best=(key,a,Rect(r.x,r.y,x,y))
                if best:
                    _,angle,r=best
                    placed[i]=(angle,r)
                    free=subtract(free,Rect(r.x,r.y,r.w+gap,r.h+gap))
            rects=[r for _,r in placed.values()]
            footprint=max((r.right for r in rects),default=0)*max((r.top for r in rects),default=0)
            results.append(((len(rects),-footprint,-sum(r.w*r.h for r in rects)),placed))
    return max(results,key=lambda r:r[0])[1]

def write_3mf(path, positions, tris, names, margin):
    ns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    model=ET.Element("model",{"xmlns":ns,"unit":"millimeter"})
    res=ET.SubElement(model,"resources")
    build=ET.SubElement(model,"build")
    for n,(idx,(angle,r)) in enumerate(sorted(positions.items()),1):
        obj=ET.SubElement(res,"object",id=str(n),type="model",name=names[idx])
        mesh=ET.SubElement(obj,"mesh")
        vs=ET.SubElement(mesh,"vertices")
        ts=ET.SubElement(mesh,"triangles")
        points,faces,_=orient(tris[idx],angle)
        for v in points:
            ET.SubElement(vs,"vertex",dict(zip(("x","y","z"),map(str,v))))
        for f in faces:
            ET.SubElement(ts,"triangle",dict(zip(("v1","v2","v3"),map(str,f))))
        ET.SubElement(build,"item",objectid=str(n),transform=f"1 0 0 0 1 0 0 0 1 {margin+r.x} {margin+r.y} 0")
    with zipfile.ZipFile(path,"x",zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr("_rels/.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr("3D/3dmodel.model",ET.tostring(model,encoding="utf-8",xml_declaration=True))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    bed=p.add_mutually_exclusive_group(required=True)
    bed.add_argument("--printer",choices=sorted(PRESETS))
    bed.add_argument("--volume",nargs=3,type=float,metavar=("X","Y","Z"))
    p.add_argument("--gap",type=float,default=4)
    p.add_argument("--margin",type=float,default=8)
    p.add_argument("--angle-step",type=int,choices=(15,30,45,90),default=90)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-partial",action="store_true")
    p.add_argument("parts",nargs="+",type=Path)
    a=p.parse_args()
    w,h,z=PRESETS[a.printer] if a.printer else a.volume
    if (not all(map(math.isfinite,(w,h,z,a.margin,a.gap))) or
        min(w,h)<=2*a.margin or z<=0 or min(a.gap,a.margin)<0):
        p.error("Invalid volume, margin or gap")
    if a.output.suffix.lower()!=".3mf" or a.output.exists():
        p.error("Choose a new .3mf path")
    tris=[]
    for path in a.parts:
        try:
            tris.append(read_stl(path))
        except (OSError,ValueError) as e:
            p.error(f"{path.name}: {e}")
    dims=[orient(t,0)[2] for t in tris]
    variants=[[(angle,*sizes(t,angle)) for angle in range(0,180,a.angle_step)]
              if min(d)>EPS and d[2]<=z+EPS else [] for t,d in zip(tris,dims)]
    placed=solve(variants,w-2*a.margin,h-2*a.margin,a.gap)
    unplaced=[dict(part=i+1,name=path.name, original_xyz=dims[i],
                   reason="height_or_degenerate" if not variants[i] else "not_placed")
              for i,path in enumerate(a.parts) if i not in placed]
    for i,(_,r) in placed.items():
        if (r.x<-EPS or r.y<-EPS or r.right>w-2*a.margin+EPS or r.top>h-2*a.margin+EPS):
            raise RuntimeError("Internal error: outside usable envelope")
        for j,(_,s) in placed.items():
            if j>i and Rect(r.x,r.y,r.w+a.gap,r.h+a.gap).overlaps(Rect(s.x,s.y,s.w+a.gap,s.h+a.gap)):
                raise RuntimeError("Internal error: spacing check failed")
    write = bool(placed and (not unplaced or a.allow_partial))
    if write:
        write_3mf(a.output,placed,tris,[p.stem for p in a.parts],a.margin)
    print(json.dumps(dict(volume=[w,h,z],gap=a.gap,margin=a.margin,
        output=str(a.output) if write else None,
        placed=[dict(part=i+1,name=a.parts[i].name,xy=[r.x+a.margin,r.y+a.margin],angle=angle,xy_size=[r.w,r.h]) for i,(angle,r) in sorted(placed.items())],
        unplaced=unplaced),indent=2,ensure_ascii=False))
    return 1 if unplaced else 0

if __name__=="__main__":
    sys.exit(main())
