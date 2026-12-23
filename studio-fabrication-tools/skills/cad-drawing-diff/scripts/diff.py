#!/usr/bin/env python3
"""Compare supported planar DXF entities with tolerance-aware matching."""
import argparse, collections, json, math, sys
from pathlib import Path
from xml.sax.saxutils import escape
import ezdxf
UNITS={"in":1,"ft":2,"mm":4,"cm":5,"m":6}
METRES={"in":.0254,"ft":.3048,"mm":.001,"cm":.01,"m":1.0}
SUPPORTED={"LINE","LWPOLYLINE","POLYLINE","ARC","CIRCLE","TEXT","MTEXT"}
def xy(v):return (float(v[0]),float(v[1]))
def flat(v):return abs(float(v[2]))<=1e-9
def fin(v):
    if not math.isfinite(v):raise ValueError("Nonfinite geometry")
    return float(v)
def planar(e):
    return tuple(e.dxf.get("extrusion",(0,0,1)))==(0,0,1)
def norm_angle(v):return float(v)%360
def ang(a,b):return abs((a-b+180)%360-180)
def style(e):
    return [e.dxf.get("color",256),e.dxf.get("linetype","BYLAYER"),e.dxf.get("lineweight",-1),e.dxf.get("true_color",None)]
def entity(e):
    t=e.dxftype();d=e.dxf
    if not planar(e):raise ValueError("non-XY extrusion")
    a={"kind":t,"layer":d.layer,"style":style(e),"handle":d.handle}
    if t=="LINE":
        if not flat(d.start) or not flat(d.end):raise ValueError("nonzero Z")
        a["points"]=[xy(d.start),xy(d.end)]
    elif t in ("LWPOLYLINE","POLYLINE"):
        if t=="LWPOLYLINE":
            v=list(e.get_points("xyseb"));closed=e.closed
            if abs(d.elevation)>1e-9 or any(p[4] for p in v):raise ValueError("elevation/bulges unsupported")
            if d.const_width or any(p[2] or p[3] for p in v):raise ValueError("nonzero polyline widths unsupported")
            pts=[xy(p) for p in v]
        else:
            if not e.is_2d_polyline or abs(d.elevation.z)>1e-9:raise ValueError("3D polyline/elevation")
            v=list(e.vertices);closed=e.is_closed
            if any(p.dxf.bulge or not flat(p.dxf.location) for p in v):raise ValueError("nonplanar/bulges unsupported")
            if d.default_start_width or d.default_end_width or any(p.dxf.start_width or p.dxf.end_width for p in v):raise ValueError("nonzero polyline widths unsupported")
            pts=[xy(p.dxf.location) for p in v]
        if closed and len(pts)>1 and pts[0]==pts[-1]:pts.pop()
        if len(pts)<2:raise ValueError("too few vertices")
        a.update(kind="POLYLINE",points=pts,closed=bool(closed))
    elif t in ("ARC","CIRCLE"):
        if not flat(d.center) or d.radius<=0:raise ValueError("nonplanar/invalid radius")
        a.update(center=xy(d.center),radius=float(d.radius))
        if t=="ARC":a.update(start=norm_angle(d.start_angle),sweep=(d.end_angle-d.start_angle)%360)
    elif t in ("TEXT","MTEXT"):
        if not flat(d.insert):raise ValueError("nonplanar text")
        a.update(points=[xy(d.insert)],text=d.text if t=="TEXT" else e.text,height=float(d.height if t=="TEXT" else d.char_height),rotation=norm_angle(e.get_rotation() if t=="MTEXT" else d.rotation),font=d.style)
        if t=="TEXT":
            ap=d.get("align_point",None)
            if ap is not None:
                if not flat(ap):raise ValueError("nonplanar aligned text")
                a["points"].append(xy(ap))
            a["text_format"]=[d.halign,d.valign,d.width,d.oblique,d.text_generation_flag]
        else:a["text_format"]=[d.attachment_point,d.width,d.line_spacing_factor]
    else:raise ValueError("unsupported")
    def check(v):
        if isinstance(v,(list,tuple)):
            for x in v:check(x)
        elif isinstance(v,(int,float)):fin(v)
    for k,v in a.items():check(v)
    return a
def read(path,units):
    doc=ezdxf.readfile(path);ins=int(doc.header.get("$INSUNITS",0))
    if ins not in (0,UNITS[units]):raise ValueError(f"{path.name}: INSUNITS disagrees with --units")
    arr=[];excluded=collections.Counter()
    if ins==0:excluded["INSUNITS: unitless source, explicit units assumed"]+=1
    for e in doc.modelspace():
        if e.dxftype() not in SUPPORTED:excluded[e.dxftype()+": unsupported"]+=1;continue
        try:arr.append(entity(e))
        except ValueError as err:excluded[e.dxftype()+": "+str(err)]+=1
    return arr,dict(excluded)
def pd(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])
def pairdist(a,b):
    if len(a)!=len(b):return math.inf
    return max((pd(x,y) for x,y in zip(a,b)),default=0)
def dist(a,b):
    t=a["kind"]
    if t!=b["kind"]:return math.inf
    if t in ("LINE","POLYLINE"):
        p=a["points"];q=b["points"]
        if len(p)!=len(q) or a.get("closed")!=b.get("closed"):return math.inf
        if not a.get("closed"):return min(pairdist(p,q),pairdist(p,q[::-1]))
        return min(pairdist(p,v[i:]+v[:i]) for v in [q,q[::-1]] for i in range(len(q)))
    if t in ("ARC","CIRCLE"):
        rr=max(a["radius"],b["radius"]);d=max(pd(a["center"],b["center"]),abs(a["radius"]-b["radius"]))
        if t=="ARC":d=max(d,rr*math.radians(ang(a["start"],b["start"])),rr*math.radians(abs(a["sweep"]-b["sweep"])))
        return d
    return max(pairdist(a["points"],b["points"]),abs(a["height"]-b["height"]),max(a["height"],b["height"])*math.radians(ang(a["rotation"],b["rotation"])))
def attrs(a):
    return (a["layer"].casefold(),)+tuple(a.get(k) for k in ("style","text","font","text_format"))
def key(a):
    return json.dumps({k:v for k,v in a.items() if k!="handle"},sort_keys=True,separators=(",",":"))
def registration(spec,old_units,tol):
    """Fit known-scale planar rigid registration from documented anchor pairs."""
    if not math.isfinite(tol) or tol<=0:raise ValueError("Registration tolerance must be positive")
    nu=spec["new_units"]
    if nu not in METRES:raise ValueError("Unknown registration new_units")
    scale=METRES[nu]/METRES[old_units]
    def pt(v):
        if not isinstance(v,(list,tuple)) or len(v)!=2 or not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in v):raise ValueError("Invalid registration coordinate")
        return tuple(map(float,v))
    def pairs(items):
        return [(pt(x["old"]),tuple(v*scale for v in pt(x["new"]))) for x in items]
    anchors=pairs(spec["anchors"]);checks=pairs(spec["check_points"])
    if len(anchors)<3 or not checks:raise ValueError("Registration requires 3+ non-collinear anchors and independent check point(s)")
    x=[a for a,b in anchors];y=[b for a,b in anchors]
    if len(set(x))!=len(x) or len(set(y))!=len(y):raise ValueError("Duplicate registration anchors")
    if any(a in x or b in y for a,b in checks):raise ValueError("Check points must be distinct from anchors")
    # Select a far baseline and a noncollinear third anchor; reject reflection.
    i=max(range(1,len(y)),key=lambda j:pd(y[0],y[j]))
    def signed(p,q,r):return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    j=max((j for j in range(1,len(y)) if j!=i),key=lambda j:abs(signed(y[0],y[i],y[j])))
    ya=signed(y[0],y[i],y[j]);xa=signed(x[0],x[i],x[j])
    if abs(ya)<=tol*max(pd(y[0],y[i]),tol) or abs(xa)<=tol*max(pd(x[0],x[i]),tol):raise ValueError("Degenerate or nearly collinear registration anchors")
    if xa*ya<=0:raise ValueError("Mirrored anchors are not permitted")
    cx=tuple(sum(p[i] for p in x)/len(x) for i in range(2));cy=tuple(sum(p[i] for p in y)/len(y) for i in range(2))
    dot=0.;cross=0.
    for a,b in zip(x,y):
        ax,ay=a[0]-cx[0],a[1]-cx[1];bx,by=b[0]-cy[0],b[1]-cy[1]
        dot+=bx*ax+by*ay;cross+=bx*ay-by*ax
    angle=math.atan2(cross,dot);co,si=math.cos(angle),math.sin(angle)
    tr=(cx[0]-co*cy[0]+si*cy[1],cx[1]-si*cy[0]-co*cy[1])
    def transformed(p):return (co*p[0]-si*p[1]+tr[0],si*p[0]+co*p[1]+tr[1])
    ar=[pd(a,transformed(b)) for a,b in anchors];cr=[pd(a,transformed(b)) for a,b in checks]
    if max(ar+cr)>tol:raise ValueError("Registration residual exceeds tolerance: "+str(max(ar+cr)))
    return {"new_units":nu,"old_units":old_units,"scale_new_to_old":scale,"rotation_deg":math.degrees(angle),"translation_old_units":tr,"anchor_residuals":ar,"check_residuals":cr,"tolerance_old_units":tol}
def register_entities(arr,reg):
    scale=reg["scale_new_to_old"];angdeg=reg["rotation_deg"];a=math.radians(angdeg);co,si=math.cos(a),math.sin(a);tx,ty=reg["translation_old_units"]
    def trans(p):return (scale*(co*p[0]-si*p[1])+tx,scale*(si*p[0]+co*p[1])+ty)
    out=[]
    for old in arr:
        e=dict(old)
        if "points" in e:e["points"]=[trans(p) for p in e["points"]]
        if "center" in e:e["center"]=trans(e["center"]);e["radius"]*=scale
        if "start" in e:e["start"]=norm_angle(e["start"]+angdeg)
        if "height" in e:e["height"]*=scale;e["rotation"]=norm_angle(e["rotation"]+angdeg)
        if e["kind"]=="MTEXT":
            e["text_format"]=list(e["text_format"]);e["text_format"][1]*=scale
        out.append(e)
    return out
def anchor(a):
    if "center" in a:return a["center"]
    pts=a["points"];return tuple(min(p[i] for p in pts)/2 + max(p[i] for p in pts)/2 for i in range(2))
def cell(p,step):
    return (math.floor(p[0]/step),math.floor(p[1]/step)) if step>0 else tuple(p)
def neighborhood(p,step):
    x,y=cell(p,step)
    if step==0:return [(x,y)]
    # Two cells guard against rounding exactly at bucket boundaries.
    return [(x+i,y+j) for i in range(-2,3) for j in range(-2,3)]
def match(old,new,tol,threshold):
    if not all(math.isfinite(x) and x>=0 for x in (tol,threshold)) or threshold<tol:raise ValueError("Require 0 <= tolerance <= modified-distance")
    old=sorted(old,key=key);new=sorted(new,key=key)
    # Bucket by kind + discrete attributes to avoid comparisons across incompatible geometry.
    bucket=collections.defaultdict(list)
    for j,b in enumerate(new):bucket[(b["kind"],repr(attrs(b)),cell(anchor(b),tol))].append(j)
    edges={}
    for i,a in enumerate(old):
        compatible=[]
        for where in neighborhood(anchor(a),tol):
            for j in bucket[a["kind"],repr(attrs(a)),where]:
                dd=dist(a,new[j])
                if dd<=tol:compatible.append((dd,j))
        edges[i]=[j for dd,j in sorted(compatible)]
    # Iterative augmenting paths avoid recursion depth errors on dense duplicates.
    j_to_i={};i_to_j={}
    for start in range(len(old)):
        queue=collections.deque([start]);seen_i={start};parent_j={};free=None
        while queue and free is None:
            i=queue.popleft()
            for j in edges[i]:
                if j in parent_j:continue
                parent_j[j]=i
                if j not in j_to_i:free=j;break
                owner=j_to_i[j]
                if owner not in seen_i:seen_i.add(owner);queue.append(owner)
        if free is not None:
            j=free
            while j is not None:
                i=parent_j[j];prior=i_to_j.get(i)
                i_to_j[i]=j;j_to_i[j]=i;j=prior
    unchanged=[{"old":old[i],"new":new[j],"distance":dist(old[i],new[j])} for i,j in sorted(i_to_j.items())]
    ai=set(range(len(old)))-set(i_to_j);bj=set(range(len(new)))-set(j_to_i)
    ab=collections.defaultdict(list);ba=collections.defaultdict(list)
    near=collections.defaultdict(list)
    for j in sorted(bj):near[(new[j]["kind"],cell(anchor(new[j]),threshold))].append(j)
    for i in sorted(ai):
        for where in neighborhood(anchor(old[i]),threshold):
            for j in near[old[i]["kind"],where]:
                d=dist(old[i],new[j])
                if d<=threshold:ab[i].append((d,j));ba[j].append((d,i))
    def unique(lst):
        lst=sorted(lst)
        if not lst:return None
        if len(lst)>1 and abs(lst[1][0]-lst[0][0])<=tol:return None
        return lst[0]
    modified=[]
    for i in sorted(ai):
        ci=unique(ab[i])
        if ci is None:continue
        d,j=ci;cj=unique(ba[j])
        if cj is not None and cj[1]==i:
            modified.append({"old":old[i],"new":new[j],"distance":d,"changed_attributes":attrs(old[i])!=attrs(new[j]),"matching":"mutual unique nearest candidate"})
            ai.remove(i);bj.remove(j)
    return {"unchanged":unchanged,"modified":modified,"removed":[old[i] for i in sorted(ai)],"added":[new[j] for j in sorted(bj)]}
def curve_points(e):
    c=e["center"];r=e["radius"];start=e.get("start",0);sweep=e.get("sweep",360);n=max(2,int(abs(sweep)/4)+1)
    return [(c[0]+r*math.cos(math.radians(start+sweep*i/n)),c[1]+r*math.sin(math.radians(start+sweep*i/n))) for i in range(n+1)]
def svg(path,result):
    groups=[("#8a8a8a",[x["new"] for x in result["unchanged"]]),("#bd3030",result["removed"]+[x["old"] for x in result["modified"]]),("#098b45",result["added"]+[x["new"] for x in result["modified"]])]
    def pts(e):return curve_points(e) if e["kind"] in ("ARC","CIRCLE") else e["points"]
    allpts=[p for c,es in groups for e in es for p in pts(e)]
    if not allpts:allpts=[(0,0),(1,1)]
    xx,yy=zip(*allpts);x0,x1=min(xx),max(xx);y0,y1=min(yy),max(yy);span=max(x1-x0,y1-y0,1);pad=span*.06;sw=span*.003
    lines=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad} {-(y1-y0)-pad} {x1-x0+2*pad} {y1-y0+2*pad}">']
    for color,entities in groups:
        for e in entities:
            p=pts(e)
            if e["kind"] in ("TEXT","MTEXT"):
                x,y=p[0];x-=x0;y-=y0;s=escape(e["text"]);h=max(e["height"],sw)
                lines.append(f'<text x="{x}" y="{-y}" font-size="{h}" fill="{color}" transform="rotate({-e["rotation"]} {x} {-y})">{s}</text>')
            else:
                if e.get("closed"):p=p+[p[0]]
                coords=" ".join(f"{x-x0:.16g},{-(y-y0):.16g}" for x,y in p)
                lines.append(f'<polyline points="{coords}" stroke="{color}" stroke-width="{sw}" fill="none"/>')
    path.write_text("\n".join(lines+["</svg>"]),encoding="utf8")
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("old",type=Path);p.add_argument("new",type=Path);p.add_argument("--units",required=True,choices=UNITS);p.add_argument("--tolerance",type=float,default=.01);p.add_argument("--modified-distance",type=float,default=2);p.add_argument("--output",required=True,type=Path);p.add_argument("--svg",type=Path);p.add_argument("--strict",action="store_true");p.add_argument("--registration",type=Path);p.add_argument("--registration-tolerance",type=float)
    a=p.parse_args(argv)
    try:
        ins={a.old.resolve(),a.new.resolve()};ins.update([a.registration.resolve()] if a.registration else []);outs=[x.resolve() for x in [a.output,a.svg] if x]
        if len(set(outs))!=len(outs) or ins.intersection(outs):raise ValueError("Output paths must be distinct from inputs")
        reg=None
        if a.registration:
            reg=registration(json.loads(a.registration.read_text()),a.units,a.registration_tolerance if a.registration_tolerance is not None else a.tolerance)
        elif a.registration_tolerance is not None:raise ValueError("--registration-tolerance requires --registration")
        old,eo=read(a.old,a.units);new,en=read(a.new,reg["new_units"] if reg else a.units)
        if reg:new=register_entities(new,reg)
        if a.strict and (eo or en):raise ValueError("Strict mode: unsupported or excluded entities")
        r=match(old,new,a.tolerance,a.modified_distance);r.update(units=a.units,tolerance=a.tolerance,modified_distance=a.modified_distance,excluded_old=eo,excluded_new=en,registration=reg,counts={k:len(v) for k,v in r.items()})
        a.output.write_text(json.dumps(r,indent=2),encoding="utf8")
        if a.svg:svg(a.svg,r)
    except Exception as e:print("error:",e,file=sys.stderr);return 2
    return 1 if eo or en or any(r[k] for k in ("modified","removed","added")) else 0
if __name__=="__main__":sys.exit(main())
