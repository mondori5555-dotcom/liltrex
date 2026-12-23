#!/usr/bin/env python3
"""Read explicit DXF handles (LINE / closed linear LWPOLYLINE) into plan JSON.

Sidecar declares all construction semantics, dimensions and source units.
No DWG parser, recognition/classification, inferred thickness or heights.
"""
import argparse,sys,json,copy
from pathlib import Path
from collections import Counter
import ezdxf
from axono_core import polygon,finite
def entity(doc,ref,kind):
    if not isinstance(ref,str):raise ValueError("handle must be string")
    e=doc.entitydb.get(ref.upper())
    if e is None or not e.is_alive or e.dxftype()!=kind:raise ValueError(f"{ref}: expected {kind}")
    if e.dxf.owner!=doc.modelspace().layout_key:raise ValueError(f"{ref}: must be direct model-space entity (not block)")
    return e
def polyline(doc,handle,factor):
    e=entity(doc,handle,"LWPOLYLINE")
    if not e.closed:raise ValueError(f"{handle}: closed LWPOLYLINE required")
    if abs(e.dxf.elevation)>1e-7 or tuple(e.dxf.extrusion)!=(0.,0.,1.):raise ValueError(f"{handle}: must use world XY plane")
    pts=e.get_points("xyb")
    if any(abs(b)>1e-9 for _,_,b in pts):raise ValueError(f"{handle}: arc bulge not supported")
    return [list(p) for p in polygon([[x*factor,y*factor] for x,y,b in pts])]
def line(doc,handle,factor):
    e=entity(doc,handle,"LINE")
    a,b=e.dxf.start,e.dxf.end
    if abs(a.z)>1e-7 or abs(b.z)>1e-7:raise ValueError(f"{handle}: must use world XY plane")
    return [a.x*factor,a.y*factor],[b.x*factor,b.y*factor]
def convert(dxf,side):
    doc=ezdxf.readfile(dxf)
    # Explicit units must match header; unitless DXF is rejected.
    units=side.get("dxf_units");factor={"mm":1.,"m":1000.}.get(units)
    if factor is None or doc.units!={"mm":4,"m":6}[units]:raise ValueError("DXF $INSUNITS must match declared mm/m")
    q=copy.deepcopy(side);q.pop("dxf_units")
    if q.get("units")!="mm":raise ValueError("construction sidecar dimensions must be mm")
    refs=[];used=set()
    for group,geom in (("slabs","polygon"),("walls","line"),("furniture","polygon")):
      for row in q[group]:
        h=row.pop("handle").upper()
        if h in used:raise ValueError(f"duplicate entity handle {h}")
        used.add(h);refs.append({"id":row["id"],"handle":h,"kind":group})
        if geom=="polygon":
          if "footprint_mm" in row:raise ValueError("duplicate explicit footprint and handle")
          row["footprint_mm"]=polyline(doc,h,factor)
        else:
          if "start_mm" in row or "end_mm" in row:raise ValueError("duplicate explicit line and handle")
          a,b=line(doc,h,factor);rev=row.pop("reverse_line",False)
          if type(rev)!=bool:raise ValueError("reverse_line must be boolean")
          if rev:a,b=b,a
          row["start_mm"]=a;row["end_mm"]=b
    q["cad_entity_refs"]=refs
    ignored=Counter(e.dxftype() for e in doc.modelspace() if e.dxf.handle not in used)
    q["cad_mapping_summary"]={"source_units":units,"normalized_units":"mm","coordinate_factor_to_mm":factor,"mapped_entity_count":len(used),"ignored_modelspace_entity_count":sum(ignored.values()),"ignored_by_type":dict(ignored),"selection":"explicit handles only; ignored entities not reconstructed"}
    return q
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("dxf");p.add_argument("sidecar");p.add_argument("--out",required=True);a=p.parse_args()
    try:
      out=Path(a.out)
      if out.exists():raise ValueError("output exists")
      output=convert(a.dxf,json.loads(Path(a.sidecar).read_text()))
      out.write_text(json.dumps(output,ensure_ascii=False,indent=2));print(out);return 0
    except Exception as e:print(f"ERROR: {e}",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
