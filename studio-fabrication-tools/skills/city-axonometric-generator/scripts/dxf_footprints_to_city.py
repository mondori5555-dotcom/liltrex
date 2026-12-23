#!/usr/bin/env python3
"""Map explicit building LWPOLYLINE handles in metres DXF to city JSON."""
import argparse,sys,copy,json
from pathlib import Path
from collections import Counter
import ezdxf
def convert(dxf,side):
    doc=ezdxf.readfile(dxf)
    if doc.units!=6 or side.get("units")!="m" or side.get("coordinate_system")!="local_metric":
      raise ValueError("DXF $INSUNITS must be metres; sidecar units m, coordinate_system local_metric")
    q=copy.deepcopy(side);seen=set()
    for row in q["buildings"]:
      h=row.pop("handle").upper()
      if h in seen:raise ValueError(f"duplicate footprint handle {h}")
      seen.add(h)
      if "footprint_m" in row:raise ValueError("duplicate footprint and DXF handle")
      e=doc.entitydb.get(h)
      if e is None or not e.is_alive or e.dxftype()!="LWPOLYLINE" or not e.closed or e.dxf.owner!=doc.modelspace().layout_key:
        raise ValueError(f"{h}: direct closed LWPOLYLINE model-space entity required")
      if abs(e.dxf.elevation)>1e-7 or tuple(e.dxf.extrusion)!=(0.,0.,1.):raise ValueError(f"{h}: not world XY plane")
      pts=e.get_points("xyb")
      if any(abs(b)>1e-9 for _,_,b in pts):raise ValueError(f"{h}: bulged edges unsupported")
      row["footprint_m"]=[[float(x),float(y)] for x,y,b in pts]
      row["cad_handle"]=h
    ignored=Counter(e.dxftype() for e in doc.modelspace() if e.dxf.handle not in seen)
    q["cad_mapping_summary"]={"source_units":"m","normalized_units":"m","projection_factor_to_mm":1000,"mapped_entity_count":len(seen),"ignored_modelspace_entity_count":sum(ignored.values()),"ignored_by_type":dict(ignored),"selection":"explicit handles only; ignored entities not reconstructed"}
    return q
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("dxf");p.add_argument("sidecar");p.add_argument("--out",required=True);a=p.parse_args()
    try:
      out=Path(a.out)
      if out.exists():raise ValueError("output exists")
      q=convert(a.dxf,json.loads(Path(a.sidecar).read_text()))
      out.write_text(json.dumps(q,indent=2,ensure_ascii=False));print(out);return 0
    except Exception as e:print(f"ERROR: {e}",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
