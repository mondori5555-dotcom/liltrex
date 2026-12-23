"""Orthographic vector projection and hidden-line clipping for planar-faced solids.

Standard library geometry. DXF export additionally needs ezdxf. Primitives
must be explicitly defined, simple, closed and planar. No B-rep Boolean union.
"""
from dataclasses import dataclass
from pathlib import Path
from collections import defaultdict
import math, json, html
EPS=1e-7
def finite(v,name="value"):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):
        raise ValueError(f"{name}: finite numeric value required")
    return float(v)
def positive(v,name):
    v=finite(v,name)
    if v<=0:raise ValueError(f"{name}: positive value required")
    return v
def point(v,n=2):
    if not isinstance(v,(list,tuple)) or len(v)!=n:raise ValueError(f"expected {n}-coordinate point")
    return tuple(finite(x,"coordinate") for x in v)
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def length(a):return math.sqrt(dot(a,a))
def cross2(a,b):return a[0]*b[1]-a[1]*b[0]
def orient(a,b,c):return cross2(sub(b,a),sub(c,a))
def signed_area(poly):return sum(cross2(poly[i],poly[(i+1)%len(poly)]) for i in range(len(poly)))/2
def same(a,b):return length(sub(a,b))<EPS
def key(p):return tuple(round(v,7) for v in p)
def intersects(a,b,c,d):
    def between(p,q,r):
        return min(p[0],q[0])-EPS<=r[0]<=max(p[0],q[0])+EPS and min(p[1],q[1])-EPS<=r[1]<=max(p[1],q[1])+EPS
    o1,o2,o3,o4=orient(a,b,c),orient(a,b,d),orient(c,d,a),orient(c,d,b)
    if o1*o2<0 and o3*o4<0:return True
    return any(abs(o)<=EPS and between(p,q,r) for o,p,q,r in ((o1,a,b,c),(o2,a,b,d),(o3,c,d,a),(o4,c,d,b)))
def polygon(poly):
    if not isinstance(poly,list):raise ValueError("polygon list required")
    p=[point(x) for x in poly]
    if len(p)>2 and same(p[0],p[-1]):p.pop()
    if len(p)<3 or len(p)>500:raise ValueError("3–500 vertices per polygon required")
    if len(set(map(key,p)))!=len(p):raise ValueError("repeated polygon vertex")
    # Simplify collinear middle points; rejects backtracking/non-simple shapes.
    again=True
    while again and len(p)>3:
      again=False
      for i,b in enumerate(p):
        a,c=p[i-1],p[(i+1)%len(p)]
        if abs(orient(a,b,c))<EPS and dot(sub(b,a),sub(c,b))>0:
          del p[i];again=True;break
    for i in range(len(p)):
      for j in range(i+1,len(p)):
        if j==i+1 or (i==0 and j==len(p)-1):continue
        if intersects(p[i],p[(i+1)%len(p)],p[j],p[(j+1)%len(p)]):raise ValueError("self-intersecting footprint")
    ar=signed_area(p)
    if abs(ar)<EPS:raise ValueError("degenerate footprint")
    return p if ar>0 else p[::-1]
def intri(p,a,b,c):
    return orient(a,b,p)>=-EPS and orient(b,c,p)>=-EPS and orient(c,a,p)>=-EPS
def triangulate(poly):
    """Simple CCW polygon, concave allowed; ear-clipping, no holes."""
    p=polygon(list(poly)); idx=list(range(len(p))); out=[]
    while len(idx)>3:
      for i,b in enumerate(idx):
        a,c=idx[i-1],idx[(i+1)%len(idx)]
        if orient(p[a],p[b],p[c])<=EPS:continue
        if any(intri(p[j],p[a],p[b],p[c]) for j in idx if j not in (a,b,c)):continue
        out.append((p[a],p[b],p[c]));idx.pop(i);break
      else:raise ValueError("polygon triangulation failed")
    out.append(tuple(p[i] for i in idx))
    return out
@dataclass(frozen=True)
class Camera:
    azimuth:float
    elevation:float
    def __post_init__(self):
      finite(self.azimuth,"azimuth");finite(self.elevation,"elevation")
      if not 5<=self.elevation<=85:raise ValueError("elevation must be 5–85 degrees")
    def project(self,p):
      a,e=math.radians(self.azimuth),math.radians(self.elevation)
      u=(math.cos(a),math.sin(a),0)
      depth=(math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e))
      v=cross(depth,u)
      return dot(p,u),dot(p,v),dot(p,depth)
@dataclass
class Face:
    vertices:list
    triangles:list
    cls:str
    source:str
    normal:tuple

def face(vs,cls,source,triangles=None):
    v=[tuple(x) for x in vs]
    n=cross(sub(v[1],v[0]),sub(v[2],v[0]))
    if length(n)<EPS:raise ValueError("degenerate face")
    n=mul(n,1/length(n))
    if any(abs(dot(sub(p,v[0]),n))>EPS for p in v):raise ValueError("nonplanar face")
    if triangles is None:triangles=[(v[0],v[i],v[i+1]) for i in range(1,len(v)-1)]
    return Face(v,list(triangles),cls,source,n)

def prism(poly,z0,z1,cls,source,top_cls=None):
    p=polygon(list(poly)); z0=finite(z0); z1=finite(z1)
    if z1-z0<EPS:raise ValueError("zero or negative solid height")
    tr=triangulate(p);bot=[(*q,z0) for q in p];top=[(*q,z1) for q in p]
    faces=[face(bot,cls,source,[tuple((*q,z0) for q in t) for t in tr]),
           face(top,top_cls or cls,source,[tuple((*q,z1) for q in t) for t in tr])]
    for i in range(len(p)):
      j=(i+1)%len(p);faces.append(face([bot[i],bot[j],top[j],top[i]],cls,source))
    return faces

# Higher number takes priority on a shared longitudinal edge.
PRIORITY={"CUT":5,"OUTLINE":4,"WALL":3,"OPENING":3,"SLAB":3,"ROOF":3,"BUILDING":3,"FURNITURE":2,"FLOOR":1,"DETAIL":1}
def edges(faces,extra=()):
    groups=defaultdict(list)
    for f in faces:
      for i,a in enumerate(f.vertices):
        b=f.vertices[(i+1)%len(f.vertices)]
        if not same(a,b):groups[(f.source,*sorted((key(a),key(b))))].append((a,b,f))
    out=[]
    for g in groups.values():
      a,b,f=g[0]
      if len(g)>1 and all(abs(dot(f.normal,k.normal))>1-EPS and f.cls==k.cls for _,_,k in g[1:]):
        continue # artificial coplanar subdivision seam
      cls=max((k.cls for _,_,k in g),key=lambda c:PRIORITY.get(c,0))
      out.append((a,b,cls,f.source))
    out.extend(extra)
    # Identical 3D edges even across separate solids: preserve the stronger class.
    ans={}
    for a,b,c,src in out:
      k=tuple(sorted((key(a),key(b))))
      if k not in ans or PRIORITY.get(c,0)>PRIORITY.get(ans[k][2],0):ans[k]=(a,b,c,src)
    return list(ans.values())

def bbox(ps):return min(p[0] for p in ps),min(p[1] for p in ps),max(p[0] for p in ps),max(p[1] for p in ps)
def overlap(a,b):return a[0]<=b[2]+EPS and b[0]<=a[2]+EPS and a[1]<=b[3]+EPS and b[1]<=a[3]+EPS
class Triangle:
    def __init__(self,p,source=None):
      self.source=source
      a,b,c=p
      if orient(a,b,c)<0:b,c=c,b
      self.p=(a,b,c);self.box=bbox(self.p);self.area=orient(a,b,c)
    def depth(self,p):
      a,b,c=self.p
      wa=orient(b,c,p)/self.area;wb=orient(c,a,p)/self.area
      return wa*a[2]+wb*b[2]+(1-wa-wb)*c[2]
    def contains(self,p):
      return all(orient(self.p[i],self.p[(i+1)%3],p)>=-EPS for i in range(3))
    def covered_interval(self,a,b,edge_source):
      lo,hi=0.,1.
      d0=self.depth(a)-a[2];d1=self.depth(b)-b[2]
      coplanar_other=self.source!=edge_source and abs(d0)<=1e-5 and abs(d1)<=1e-5
      # When independent faces overlap on the same plane, erase only the
      # edge portions strictly in another face interior. Shared perimeter
      # boundaries and intentionally separate touching solids retain lines.
      # Tiny triangle-boundary tolerance avoids deleting a touching seam.
      inset=1e-8 if coplanar_other else 0.
      # Clip the 2D edge to the projected triangle (three linear halfplanes).
      for i,p in enumerate(self.p):
        q=self.p[(i+1)%3]
        s0=orient(p,q,a)-inset;s1=orient(p,q,b)-inset;ds=s1-s0
        if abs(ds)<EPS:
          if s0<0 if coplanar_other else s0<-EPS:return None
        else:
          t=-s0/ds
          if ds>0:lo=max(lo,t)
          else:hi=min(hi,t)
          if lo>=hi-EPS:return None
      # The triangle and segment depths are affine in t. Only strictly closer
      # surfaces hide a segment; equal-depth/coplanar faces don't erase edges.
      if coplanar_other:return max(0.,lo),min(1.,hi)
      dd=d1-d0
      depth_tol=1e-5
      if abs(dd)<EPS:
        if d0<=depth_tol:return None
      else:
        t=(depth_tol-d0)/dd
        if dd>0:lo=max(lo,t)
        else:hi=min(hi,t)
      if lo<hi-EPS:return max(0.,lo),min(1.,hi)
      return None

class Occluder:
    def __init__(self,faces,cam):
      tris=[Triangle(tuple(cam.project(v) for v in t),f.source) for f in faces for t in f.triangles]
      self.tris=[t for t in tris if t.area>EPS]
      if len(self.tris)>40000:raise ValueError("40,000 projected triangle limit; split drawing extent")
      self.bounds=bbox([p for t in self.tris for p in t.p]) if self.tris else (0,0,1,1)
      self.n=max(1,min(100,math.ceil(math.sqrt(len(self.tris)/4))))
      self.dx=max(EPS,(self.bounds[2]-self.bounds[0])/self.n);self.dy=max(EPS,(self.bounds[3]-self.bounds[1])/self.n);self.grid=defaultdict(list)
      for k,t in enumerate(self.tris):
        for cell in self.cells(t.box):self.grid[cell].append(k)
    def cells(self,bb):
      x0=max(0,min(self.n-1,math.floor((bb[0]-self.bounds[0])/self.dx)))
      y0=max(0,min(self.n-1,math.floor((bb[1]-self.bounds[1])/self.dy)))
      x1=max(0,min(self.n-1,math.floor((bb[2]-self.bounds[0])/self.dx)))
      y1=max(0,min(self.n-1,math.floor((bb[3]-self.bounds[1])/self.dy)))
      return ((i,j) for i in range(x0,x1+1) for j in range(y0,y1+1))
    def candidates(self,bb):
      ids={i for c in self.cells(bb) for i in self.grid[c]}
      return (self.tris[i] for i in sorted(ids) if overlap(bb,self.tris[i].box))
    def visible_point(self,p):
      bb=(p[0],p[1],p[0],p[1])
      return not any(t.contains(p) and t.depth(p)>p[2]+1e-5 for t in self.candidates(bb))
    def visible_intervals(self,a,b,source=None):
      hide=[]
      for t in self.candidates(bbox([a,b])):
        iv=t.covered_interval(a,b,source)
        if iv:hide.append(iv)
      pos=0.;visible=[]
      for lo,hi in sorted(hide):
        if lo>pos+EPS:visible.append((pos,lo))
        pos=max(pos,hi)
      if pos<1-EPS:visible.append((pos,1.))
      return visible

def project_lines(faces,cam,extra=(),wireframe=False,exclude_3d_edge=None):
    raw=edges(faces)
    if exclude_3d_edge is not None:raw=[e for e in raw if not exclude_3d_edge(*e)]
    raw.extend(extra); occ=Occluder(faces,cam); result=[];hidden=0;split=0
    for a,b,cls,src in raw:
      a,b=cam.project(a),cam.project(b)
      if math.hypot(b[0]-a[0],b[1]-a[1])<EPS:continue
      iv=[(0.,1.)] if wireframe else occ.visible_intervals(a,b,src)
      if not iv:hidden+=1
      if iv and (len(iv)>1 or iv[0]!=(0.,1.)):split+=1
      for lo,hi in iv:
        p=add(a,mul(sub(b,a),lo));q=add(a,mul(sub(b,a),hi))
        if length(sub(p[:2],q[:2]))>EPS: result.append((p[:2],q[:2],cls,src))
    # Dedup exact projected intervals, not arbitrary collinear overlaps.
    dedup={}
    for a,b,c,s in result:
      k=tuple(sorted((key(a),key(b))))
      if k not in dedup or PRIORITY.get(c,0)>PRIORITY.get(dedup[k][2],0):dedup[k]=(a,b,c,s)
    return list(dedup.values()),occ,{"input_edges":len(raw),"hidden_edges":hidden,"clipped_edges":split,"projected_segments":len(dedup),"occluding_triangles":len(occ.tris)}

STYLE={"CUT":(0.45,"#111111"),"OUTLINE":(0.34,"#111111"),"WALL":(0.26,"#222222"),"OPENING":(0.23,"#555555"),"SLAB":(0.26,"#333333"),"ROOF":(0.30,"#222222"),"BUILDING":(0.25,"#444444"),"FURNITURE":(0.16,"#777777"),"FLOOR":(0.13,"#777777"),"DETAIL":(0.13,"#777777")}
def export(lines,labels,scale,title,out,report):
    """SVG physically dimensioned at declared scale; DXF coordinates in projected mm."""
    import ezdxf
    scale=positive(scale,"scale denominator")
    if not lines:raise ValueError("no projected geometry")
    pts=[p for a,b,_,_ in lines for p in (a,b)] + [p for p,_ in labels]
    xmin,ymin,xmax,ymax=bbox(pts);margin=8.;w=(xmax-xmin)/scale+2*margin;h=(ymax-ymin)/scale+2*margin+8
    if max(w,h)>5000:raise ValueError("paper dimensions exceed 5000 mm; check units or scale")
    def paper(p):return (p[0]-xmin)/scale+margin,(ymax-p[1])/scale+margin
    esc=lambda s:html.escape(str(s),quote=True)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}mm" height="{h:.3f}mm" viewBox="0 0 {w:.6f} {h:.6f}"><title>{esc(title)}</title><rect width="100%" height="100%" fill="white"/>']
    for c in sorted({l[2] for l in lines},key=lambda k:PRIORITY.get(k,0)):
      width,color=STYLE.get(c,STYLE["DETAIL"])
      svg.append(f'<g id="{esc(c)}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round">')
      for a,b,cl,src in lines:
        if cl!=c:continue
        x,y=paper(a);u,v=paper(b);svg.append(f'<line x1="{x:.6f}" y1="{y:.6f}" x2="{u:.6f}" y2="{v:.6f}" data-source="{esc(src)}"/>')
      svg.append("</g>")
    for p,txt in labels:
      x,y=paper(p);svg.append(f'<text x="{x:.4f}" y="{y:.4f}" font-size="2.4" text-anchor="middle" fill="#222222" stroke="white" stroke-width="0.35" paint-order="stroke">{esc(txt)}</text>')
    svg.append(f'<text x="{margin}" y="{h-3:.4f}" font-size="2.4">{esc(title)} | orthographic 1:{scale:g}</text></svg>')
    doc=ezdxf.new("R2010");doc.units=4;msp=doc.modelspace()
    for c in sorted({l[2] for l in lines}):
      width,_=STYLE.get(c,STYLE["DETAIL"]);lw=min((13,15,18,20,25,30,35,40,45,50),key=lambda a:abs(a-width*100))
      doc.layers.new(c,dxfattribs={"color":7,"lineweight":lw})
    for a,b,c,s in lines:msp.add_line(a,b,dxfattribs={"layer":c})
    if labels:
      doc.layers.new("LABEL",dxfattribs={"color":7,"lineweight":13})
      for p,txt in labels:msp.add_text(str(txt),dxfattribs={"height":2.4*scale,"layer":"LABEL","insert":p})
    out=Path(out)
    if out.exists() and any(out.iterdir()):raise ValueError("output directory must be empty")
    out.mkdir(parents=True,exist_ok=True)
    (out/"axonometric.svg").write_text("\n".join(svg),encoding="utf-8");doc.saveas(out/"axonometric.dxf")
    report.update({"svg_paper_mm":[round(w,4),round(h,4)],"scale_denominator":scale,"dxf_units":"millimeter projected model coordinates","line_classes":{c:sum(l[2]==c for l in lines) for c in sorted({l[2] for l in lines})}})
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return report
