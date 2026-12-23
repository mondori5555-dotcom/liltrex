#!/usr/bin/env python3
"""Convert semantic typology/assembly JSON + explicit construction sidecar to plan schema."""
import argparse,sys,json,copy
from pathlib import Path
from axono_core import point,sub,length,dot,mul,polygon,EPS,finite

def adapt(typology,sidecar):
    if typology.get("units")!="m":raise ValueError("typology units must explicitly be m")
    if not isinstance(typology.get("shell"),dict) or "outer" not in typology["shell"]:raise ValueError("typology shell.outer required")
    if typology["shell"].get("holes"):raise ValueError("shell holes unsupported; provide explicit split slab geometry in direct plan input")
    shell=polygon(typology["shell"]["outer"])
    # Rooms and door topology are metadata, never used to infer building solids.
    spaces=typology.get("spaces")
    doors=typology.get("doors")
    if not isinstance(spaces,list) or not isinstance(doors,list):raise ValueError("typology spaces and doors lists required")
    ids=set()
    for r in spaces:
      if not isinstance(r["id"],str) or r["id"] in ids or not r.get("use"):raise ValueError("invalid/duplicate semantic space")
      ids.add(r["id"]);polygon(r["outer"])
      for h in r.get("holes",[]):polygon(h)
    if sidecar.get("units")!="mm":raise ValueError("sidecar construction units explicitly mm")
    output=copy.deepcopy(sidecar)
    slab=output.pop("shell_slab")
    output["slabs"]=[{"id":slab["id"],"footprint_mm":[[q[0]*1000,q[1]*1000] for q in shell],"base_mm":slab["base_mm"],"top_mm":slab["top_mm"]}]+output.get("slabs",[])
    mapping=output.pop("door_map")
    if not isinstance(mapping,dict):raise ValueError("door_map object required")
    walls={}
    for w in output["walls"]:
      if w["id"] in walls:raise ValueError("duplicate wall id")
      walls[w["id"]]=w
    seen=set()
    for d in doors:
      ident=d["id"]
      if not isinstance(ident,str) or ident in seen:raise ValueError("invalid/duplicate semantic door")
      seen.add(ident)
      if ident not in mapping:raise ValueError(f"semantic door {ident} missing construction mapping")
      m=mapping[ident]
      w=walls[m["wall_id"]]
      a=point(w["start_mm"]);b=point(w["end_mm"]);delta=sub(b,a);L=length(delta)
      if L<EPS:raise ValueError("zero-length wall")
      u=mul(delta,1/L)
      seg=d["segment"]
      if len(seg)!=2:raise ValueError("semantic door segment must have two endpoints")
      q=[mul(point(v),1000) for v in seg]
      ts=[]
      for p in q:
        v=sub(p,a);t=dot(v,u);err=length(sub(v,mul(u,t)))
        if err>0.1:raise ValueError(f"{ident}: mapped door segment is not on wall centerline; provide verified geometry")
        ts.append(t)
      if not 0<=min(ts)<max(ts)<=L:raise ValueError(f"{ident}: door segment crosses mapped wall")
      w["openings"].append({"id":ident,"kind":"door","start_mm":min(ts),"end_mm":max(ts),"sill_mm":finite(m["sill_mm"]),"head_mm":finite(m["head_mm"])})
    if set(mapping)!=seen:raise ValueError("door_map has unknown door ids")
    output["semantic_conversion"]={"source_units":"m","normalized_units":"mm","shell_and_door_coordinate_factor":1000,"walls_and_furniture":"explicit sidecar in mm"}
    output["semantic_space_references"]=[{"id":r["id"],"use":r["use"]} for r in spaces]
    output["semantic_door_references"]=[{"id":d["id"],"between":d.get("between")} for d in doors]
    return output

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("typology");p.add_argument("sidecar");p.add_argument("--out",required=True);a=p.parse_args()
    try:
      out=Path(a.out)
      if out.exists():raise ValueError("output already exists")
      result=adapt(json.loads(Path(a.typology).read_text()),json.loads(Path(a.sidecar).read_text()))
      out.write_text(json.dumps(result,indent=2,ensure_ascii=False));print(out);return 0
    except Exception as e:print(f"ERROR: {e}",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
