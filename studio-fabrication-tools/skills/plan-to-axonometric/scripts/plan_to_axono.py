#!/usr/bin/env python3
"""Semantic orthographic plan-to-axonometric exporter (normalized JSON)."""
from pathlib import Path
import argparse,json,math,sys
from axono_core import *
def require(obj,key):
    if key not in obj:raise ValueError(f"missing {key}")
    return obj[key]
def count_id(obj,used):
    ident=require(obj,"id")
    if not isinstance(ident,str) or not ident.strip() or ident in used:raise ValueError(f"invalid/duplicate id: {ident}")
    used.add(ident);return ident
def transform(spec):
    if not isinstance(spec,dict) or set(spec)-{"rotation_deg","mirror_x","translation_mm"}:raise ValueError("unknown transform field")
    ang=math.radians(finite(spec.get("rotation_deg",0),"rotation_deg"))
    mirror=spec.get("mirror_x",False)
    if type(mirror)!=bool:raise ValueError("mirror_x must be explicit boolean")
    tr=point(spec.get("translation_mm",[0,0]))
    def apply(p):
      x,y=p
      if mirror:x=-x
      return (math.cos(ang)*x-math.sin(ang)*y+tr[0],math.sin(ang)*x+math.cos(ang)*y+tr[1])
    return apply
def wall_faces(w,ident,cut,xy,used):
    p0=xy(point(require(w,"start_mm")));p1=xy(point(require(w,"end_mm")))
    d=sub(p1,p0);L=positive(length(d),"wall length")
    width=positive(require(w,"thickness_mm"),"wall thickness")
    z0=finite(require(w,"base_mm"),"wall base");end_z=finite(require(w,"top_mm"),"wall top")
    if end_z-z0<=EPS:raise ValueError(f"{ident}: nonpositive wall height")
    if end_z>100000 or width>L:raise ValueError(f"{ident}: unusual/invalid wall dimensions; check mm")
    if cut<=z0:raise ValueError(f"{ident}: wall base above cut; omit deliberately in source")
    z1=min(cut,end_z);u=mul(d,1/L);n=(-u[1],u[0])
    openings=[]
    for o in require(w,"openings"):
      name=count_id(o,used);kind=require(o,"kind")
      if kind not in ("door","window","void"):raise ValueError(f"{name}: unsupported opening kind")
      a=finite(require(o,"start_mm"),"opening start");b=finite(require(o,"end_mm"),"opening end")
      s=finite(require(o,"sill_mm"),"opening sill");h=finite(require(o,"head_mm"),"opening head")
      # Do not permit openings to cross or exactly occupy a wall corner;
      # half a thickness is a conservative junction clear-zone.
      if not (width/2-EPS<=a<b<=L-width/2+EPS):raise ValueError(f"{name}: opening crosses wall extent/corner zone")
      if not z0-EPS<=s<h<=end_z+EPS:raise ValueError(f"{name}: opening vertical extent crosses wall")
      if kind=="door" and abs(s-z0)>EPS:raise ValueError(f"{name}: door sill must match wall base; use void for raised opening")
      for c,d,e,f,_ in openings:
        if min(b,d)>max(a,c)+EPS and min(h,f)>max(s,e)+EPS:raise ValueError(f"{name}: opening overlaps another")
      openings.append((a,b,s,h,name))
    xs=sorted({0.,L,*[v for a,b,_,_,_ in openings for v in (a,b)]})
    zs=sorted({z0,z1,*[v for _,_,s,h,_ in openings for v in (s,h) if z0<v<z1]})
    def inside(i,j):
      if not (0<=i<len(xs)-1 and 0<=j<len(zs)-1):return False
      x=(xs[i]+xs[i+1])/2;z=(zs[j]+zs[j+1])/2
      return not any(a<x<b and s<z<h for a,b,s,h,_ in openings)
    def v(x,y,z):return (*add(add(p0,mul(u,x)),mul(n,y)),z)
    out=[];k=width/2
    for i,(a,b) in enumerate(zip(xs,xs[1:])):
      for j,(s,h) in enumerate(zip(zs,zs[1:])):
        if not inside(i,j):continue
        A=v(a,-k,s);B=v(b,-k,s);C=v(b,k,s);D=v(a,k,s)
        E=v(a,-k,h);F=v(b,-k,h);G=v(b,k,h);H=v(a,k,h)
        out.extend([face([A,B,F,E],"WALL",ident),face([D,C,G,H],"WALL",ident)])
        if not inside(i-1,j):out.append(face([A,D,H,E],"OPENING" if i>0 else "WALL",ident))
        if not inside(i+1,j):out.append(face([B,C,G,F],"OPENING" if i<len(xs)-2 else "WALL",ident))
        if not inside(i,j-1):out.append(face([A,B,C,D],"OPENING" if j>0 else "WALL",ident))
        if not inside(i,j+1):
          cls="CUT" if abs(h-cut)<EPS and cut<end_z-EPS else ("OPENING" if j<len(zs)-2 else "WALL")
          out.append(face([E,F,G,H],cls,ident))
    return out,{"id":ident,"length_mm":L,"thickness_mm":width,"base_mm":z0,"top_mm":end_z,"visible_top_mm":z1,"opening_ids":[o[-1] for o in openings]}

def inside_polygon(q,p):
    # Ray crossing. Query points are offset from candidate edges, not boundary.
    inside=False;x,y=q
    for i,a in enumerate(p):
      b=p[(i+1)%len(p)]
      if (a[1]>y)!=(b[1]>y):
        if x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:inside=not inside
    return inside

def split_parameters(a,b,c,d):
    r=sub(b,a);s=sub(d,c);den=cross2(r,s);ca=sub(c,a)
    if abs(den)<1e-8:
      if abs(cross2(ca,r))>1e-5:return []
      rr=dot(r,r)
      return [max(0.,min(1.,dot(sub(q,a),r)/rr)) for q in [c,d] if -EPS<=dot(sub(q,a),r)/rr<=1+EPS]
    t=cross2(ca,s)/den;u=cross2(ca,r)/den
    return [max(0.,min(1.,t))] if -EPS<=t<=1+EPS and -EPS<=u<=1+EPS else []

def wall_cut_union(faces,wall_ids,cut):
    """Union boundary for horizontal CUT wall-face drawing only, not a solid boolean.

    Split all input edges at every crossing and collinear endpoint; retain
    interval precisely when one side of the XY union belongs to cut walls.
    Furniture and roof classes are intentionally not included.
    """
    polys=[polygon([list(v[:2]) for v in f.vertices]) for f in faces if f.source in wall_ids and f.cls=="CUT" and all(abs(v[2]-cut)<EPS for v in f.vertices)]
    if not polys:return [],{"cut_faces":0,"cut_union_boundary_segments":0,"cut_overlap_area_mm2":0,"removed_or_merged_subsegments":0}
    raw=[(a,p[(i+1)%len(p)]) for p in polys for i,a in enumerate(p)]
    if len(raw)>4000:raise ValueError("too many wall CUT edges for planar union; divide into unit drawings")
    boxed=[(a,b,bbox([a,b])) for a,b in raw]; pb=[(p,bbox(p)) for p in polys]
    def member(q):
      return any(bb[0]-EPS<=q[0]<=bb[2]+EPS and bb[1]-EPS<=q[1]<=bb[3]+EPS and inside_polygon(q,p) for p,bb in pb)
    result={};removed=0
    for a,b,bb in boxed:
      cuts={0.,1.}
      for c,d,db in boxed:
        if overlap(bb,db):cuts.update(round(x,12) for x in split_parameters(a,b,c,d))
      d=sub(b,a);L=length(d)
      cuts=sorted(cuts)
      for lo,hi in zip(cuts,cuts[1:]):
        if (hi-lo)*L<EPS:continue
        p=add(a,mul(d,lo));q=add(a,mul(d,hi));m=mul(add(p,q),.5)
        # Interior-side probe much smaller than normal building construction
        # geometry. Does not alter model geometry or output dimensions.
        delta=min(.001,length(sub(q,p))*.01)
        normal=mul((-d[1],d[0]),delta/L)
        left=member(add(m,normal));right=member(sub(m,normal))
        if left==right:removed+=1;continue
        if not left:p,q=q,p
        k=tuple(sorted((key(p),key(q))))
        if k in result:removed+=1
        result[k]=(p,q)
    union_area=sum(cross2(a,b)/2 for a,b in result.values())
    source_area=sum(abs(signed_area(p)) for p in polys)
    if union_area< -EPS or union_area>source_area+max(.01,source_area*1e-7):
      raise ValueError("CUT boundary union failed area consistency; inspect wall joints")
    bound=[((*a,cut),(*b,cut),"CUT","cut-walls") for a,b in result.values()]
    return bound,{"cut_faces":len(polys),"cut_union_boundary_segments":len(bound),"cut_overlap_area_mm2":round(max(0.,source_area-union_area),3),"removed_or_merged_subsegments":removed}

def run(input_path,out,wireframe=False):
    data=json.loads(Path(input_path).read_text(encoding="utf-8"))
    if require(data,"units")!="mm":raise ValueError("plan units must be explicit mm")
    floor_id=require(data,"floor_id");source=require(data,"source")
    if not all(isinstance(v,str) and v.strip() for v in (floor_id,source)):raise ValueError("floor_id and source must be nonempty strings")
    elevation=finite(require(data,"floor_elevation_mm"),"floor_elevation_mm")
    scale=positive(require(data,"scale_denominator"),"scale_denominator")
    cut=positive(require(data,"cut_height_mm"),"cut height relative to floor")
    view=require(data,"view");cam=Camera(require(view,"azimuth_deg"),require(view,"elevation_deg"))
    xform=data.get("transform",{});xy=transform(xform);used=set();faces=[];inventory=[];wall_ids=set()
    for group in ("slabs","walls","furniture"):
      if not isinstance(require(data,group),list):raise ValueError(f"{group} list required")
    for slab in require(data,"slabs"):
      ident=count_id(slab,used);p=[xy(v) for v in polygon(require(slab,"footprint_mm"))]
      z0=finite(require(slab,"base_mm"));z1=finite(require(slab,"top_mm"))
      if z1<=z0 or cut<=z0:raise ValueError(f"{ident}: invalid slab vertical bounds")
      faces+=prism(p,z0,min(z1,cut),"SLAB",ident,"CUT" if z1>cut else None)
      inventory.append({"id":ident,"kind":"slab","base_mm":z0,"top_mm":z1})
    for w in require(data,"walls"):
      ident=count_id(w,used);wall_ids.add(ident);f,r=wall_faces(w,ident,cut,xy,used);faces+=f;inventory.append({"kind":"wall",**r})
    for furniture in require(data,"furniture"):
      ident=count_id(furniture,used);p=[xy(v) for v in polygon(require(furniture,"footprint_mm"))]
      base=finite(require(furniture,"base_mm"));height=positive(require(furniture,"height_mm"),"furniture height")
      if base>=cut:raise ValueError(f"{ident}: furniture above cut; omit deliberately")
      faces+=prism(p,base,min(base+height,cut),"FURNITURE",ident,"CUT" if base+height>cut else None)
      inventory.append({"id":ident,"kind":"furniture","base_mm":base,"height_mm":height,"visible_top_mm":min(base+height,cut)})
    if not faces:raise ValueError("no geometry")
    bound,joint=wall_cut_union(faces,wall_ids,cut)
    def replace_cut_line(a,b,cls,src):
      return bool(bound) and cls=="CUT" and src in wall_ids and abs(a[2]-cut)<EPS and abs(b[2]-cut)<EPS
    lines,occ,st=project_lines(faces,cam,extra=bound,wireframe=wireframe,exclude_3d_edge=replace_cut_line)
    report={"status":"VECTOR_PROJECTION_ONLY","projection":"wireframe" if wireframe else "orthographic_hidden_line","source":source,"floor_id":floor_id,
      "floor_elevation_mm":elevation,"cut_height_mm":cut,"view":view,"transform":xform,"inventory":inventory,"geometry":st,"wall_cut_joints":joint,
      "cad_entity_refs":data.get("cad_entity_refs",[]),"cad_mapping_summary":data.get("cad_mapping_summary"),"semantic_conversion":data.get("semantic_conversion"),"semantic_space_references":data.get("semantic_space_references",[]),"semantic_door_references":data.get("semantic_door_references",[]),
      "limits":["Source heights/openings/furniture are explicit, not extracted or verified against references.","Horizontal wall CUT linework is union-boundary merged. Remaining vertical wall surfaces are independent strips and not solid Boolean-unioned; overlaps or vertical seams may remain. The reported CUT overlap area is a drawing diagnostic, not topology repair.","No arbitrary DWG import, curves, stairs, void slabs, door swing arcs, or glass inference. DXF is a projected 2D line drawing in model-space mm."]}
    return export(lines,[],scale,f"Floor {floor_id}",out,report)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("input");p.add_argument("--out",required=True);p.add_argument("--wireframe",action="store_true")
    a=p.parse_args()
    try:
      report=run(a.input,a.out,a.wireframe);print(json.dumps(report,ensure_ascii=False));return 0
    except Exception as e:print(f"ERROR: {e}",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
