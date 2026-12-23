#!/usr/bin/env python3
"""City footprint extrusion and hidden-line orthographic vector generator."""
from pathlib import Path
import argparse,json,sys,math
from axono_core import *
def require(obj,key):
    if key not in obj:raise ValueError(f"missing {key}")
    return obj[key]
def building_height(row):
    floor_heights=None
    if "floor_heights_m" in row:
      if not isinstance(row["floor_heights_m"],list) or not row["floor_heights_m"]:raise ValueError("nonempty floor_heights_m list required")
      floor_heights=[positive(v,"floor height") for v in row["floor_heights_m"]]
    if "floor_count" in row:
      k=row["floor_count"]
      if type(k)!=int or k<1 or k>1000:raise ValueError("floor_count must be integer 1–1000")
      if floor_heights is not None and len(floor_heights)!=k:raise ValueError("floor_count differs from explicit floor heights")
      if "floor_height_m" in row:
        q=positive(row["floor_height_m"],"uniform floor height")
        if floor_heights is not None and any(abs(v-q)>1e-6 for v in floor_heights):raise ValueError("conflicting explicit uniform/nonuniform floor heights")
        floor_heights=[q]*k
    elif "floor_height_m" in row:raise ValueError("floor_height_m requires floor_count")
    if "height_m" in row:
      h=positive(row["height_m"],"building height")
      if floor_heights is not None and abs(h-sum(floor_heights))>1e-6:raise ValueError("height_m differs from provided floor heights")
    elif floor_heights is not None:h=sum(floor_heights)
    else:raise ValueError("explicit height_m or explicit floor heights required; floor_count alone is insufficient")
    if h>2000:raise ValueError("building height > 2000 m; confirm units")
    return h,floor_heights

def run(input_path,out,wireframe=False):
    data=json.loads(Path(input_path).read_text(encoding="utf-8"))
    if require(data,"units")!="m" or require(data,"coordinate_system")!="local_metric":
      raise ValueError("units m and coordinate_system local_metric required; reproject geographic data before use")
    source_crs=data.get("source_crs","already-local metric XY")
    if not isinstance(source_crs,str) or not source_crs.strip():raise ValueError("source_crs must be descriptive text")
    if any(x in source_crs.lower() for x in ["epsg:4326","epsg:4269","longitude","latlon","wgs84 geographic"]):raise ValueError("geographic coordinates not supported; reproject to metres")
    ox,oy=point(require(data,"origin_m"));oz=finite(require(data,"origin_elevation_m"),"origin_elevation_m")
    scale=positive(require(data,"scale_denominator"),"scale_denominator")
    view=require(data,"view");cam=Camera(require(view,"azimuth_deg"),require(view,"elevation_deg"))
    for option in ("show_floor_lines","show_labels"):
      if option in data and type(data[option])!=bool:raise ValueError(f"{option} must be boolean")
    rows=require(data,"buildings")
    if not isinstance(rows,list) or not 1<=len(rows)<=5000:raise ValueError("1–5000 building objects required")
    faces=[];extras=[];info=[];used=set();roofs=[]
    for row in rows:
      ident=require(row,"id")
      src=require(row,"source");hs=require(row,"height_source")
      if not all(isinstance(v,str) and v.strip() for v in (ident,src,hs)) or ident in used:raise ValueError(f"invalid or duplicate building id/source: {ident}")
      used.add(ident)
      p0=[point(q) for q in require(row,"footprint_m")]
      # Subtract explicit CRS origin before geometry operations, then convert to mm.
      p=polygon([[(q[0]-ox)*1000,(q[1]-oy)*1000] for q in p0])
      if max(abs(v) for q in p for v in q)>100_000_000:raise ValueError(f"{ident}: extent >100 km from origin, check CRS/origin")
      z0=(finite(require(row,"base_elevation_m"),"base elevation")-oz)*1000
      h,levels=building_height(row);z1=z0+h*1000
      faces+=prism(p,z0,z1,"BUILDING",ident,"ROOF")
      if data.get("show_floor_lines",False) and levels is not None:
        z=z0
        for dh in levels[:-1]:
          z+=dh*1000
          for i,a in enumerate(p):
            b=p[(i+1)%len(p)];extras.append(((*a,z),(*b,z),"FLOOR",ident))
      label=row.get("label",ident)
      if not isinstance(label,str):raise ValueError(f"{ident}: label must be string")
      # Try triangle centroids rather than a potentially exterior concave centroid.
      tri=triangulate(p)
      tri.sort(key=lambda t:abs(signed_area(t)),reverse=True)
      roofs.append((ident,label,[cam.project((sum(q[0] for q in t)/3,sum(q[1] for q in t)/3,z1)) for t in tri], [Triangle(tuple(cam.project((*q,z1)) for q in t),ident) for t in tri]))
      info.append({"id":ident,"source":src,"height_source":hs,"cad_handle":row.get("cad_handle"),"height_m":h,"floor_count":row.get("floor_count",len(levels) if levels is not None else None),"floor_heights_m":levels,
                   "base_elevation_m":row["base_elevation_m"],"footprint_area_m2":abs(signed_area(p))/1e6})
    lines,occ,st=project_lines(faces,cam,extra=extras,wireframe=wireframe)
    labels=[];omitted=[];shortened=[];label_boxes=[]
    if data.get("show_labels",True):
      for ident,txt,pts,roof_tris in roofs:
        # Prevent label overlap with already placed labels; no automatic leader lines.
        if not txt:continue
        placed=False
        rb=bbox([p for t in roof_tris for p in t.p])
        # Additional roof samples let a label move away from a concave edge
        # or foreground silhouette. Depth is obtained from explicit roof face.
        center=((rb[0]+rb[2])/2,(rb[1]+rb[3])/2)
        grid=[(rb[0]+(rb[2]-rb[0])*i/10,rb[1]+(rb[3]-rb[1])*j/10) for i in range(1,10) for j in range(1,10)]
        for xy in sorted(grid,key=lambda p:length(sub(p,center))):
          for t in roof_tris:
            if t.area>EPS and t.contains(xy):
              pts.append((*xy,t.depth(xy)));break
        for candidate in dict.fromkeys([txt,ident]):
          for q in pts:
            if not (wireframe or occ.visible_point(q)):continue
            # Conservative approximate width/height in projected model mm.
            box=(q[0]-len(candidate)*1.4*scale/2-.4*scale,q[1]-.7*scale,q[0]+len(candidate)*1.4*scale/2+.4*scale,q[1]+2.6*scale)
            if any(overlap(box,b) for b in label_boxes):continue
            # Keep the approximate full label on visible roof, not just its anchor.
            corners=[(box[0]+(box[2]-box[0])*i/8,box[1]+(box[3]-box[1])*j/4) for i in range(9) for j in range(5)]
            def roof_visible(c):
              for t in roof_tris:
                if t.area>EPS and t.contains(c):
                  return wireframe or occ.visible_point((*c,t.depth(c)))
              return False
            if not all(roof_visible(c) for c in corners):continue
            labels.append((q[:2],candidate));label_boxes.append(box);placed=True
            if candidate!=txt:shortened.append({"id":ident,"requested":txt,"shown":candidate})
            break
          if placed:break
        if not placed:omitted.append(ident)
    title=data.get("title","City axonometric")
    if not isinstance(title,str) or not title.strip():raise ValueError("title must be nonempty text")
    report={"status":"VECTOR_PROJECTION_ONLY","projection":"wireframe" if wireframe else "orthographic_hidden_line","source_crs":source_crs,
            "cad_mapping_summary":data.get("cad_mapping_summary"),"unit_conversion":{"source":"m","projected":"mm","factor":1000},"origin_m":[ox,oy],"origin_elevation_m":oz,"view":view,"buildings":info,"geometry":st,"omitted_labels":omitted,"shortened_labels":shortened,
            "limits":["No georeferencing or height inference. This is a local-metric, millimetre model-plane projection, not a GIS georeferenced export.","Flat roof footprint extrusion; no courtyards/holes, terrain, setbacks, roof slopes, arbitrary building meshes or footprint-Boolean union.","Adjacent/intersecting footprints are not repaired. Review source geometry and drawing; occlusion removes hidden line intervals but is not building topology validation."]}
    return export(lines,labels,scale,title,out,report)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("input");p.add_argument("--out",required=True);p.add_argument("--wireframe",action="store_true")
    a=p.parse_args()
    try:print(json.dumps(run(a.input,a.out,a.wireframe),ensure_ascii=False));return 0
    except Exception as e:print(f"ERROR: {e}",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
