#!/usr/bin/env python3
"""Conservative FDM geometry preflight, orientation ranking and silhouette pack.

Python 3, numpy, Pillow, scipy (no network). Writes generic geometry-only 3MFs.
Not a slicer, support solver, FEA, or proof of optimal packing.
"""
import argparse, json, math, re, struct, sys, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation
from scipy.signal import fftconvolve

DIMS = {"h2s": (340,320,340), "a1": (256,256,256)}
ROT = {"z+":np.eye(3),"z-":np.diag([1,-1,-1]),
       "x+":np.array([[0,0,-1],[0,1,0],[1,0,0]]),
       "x-":np.array([[0,0,1],[0,1,0],[-1,0,0]]),
       "y+":np.array([[1,0,0],[0,0,-1],[0,1,0]]),
       "y-":np.array([[1,0,0],[0,0,1],[0,-1,0]])}
NS="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
def read_stl(path):
    b=path.read_bytes()
    if len(b)>=84 and len(b)==84+50*struct.unpack_from("<I",b,80)[0]:
        dt=np.dtype([("normal","<f4",(3,)),("verts","<f4",(3,3)),("attr","<u2")])
        tris=np.frombuffer(b,dtype=dt,offset=84)["verts"].astype(float)
    else:
        s=b.decode("ascii")
        v=re.findall(r"\bvertex\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)",s,re.I)
        tris=np.array(v,float).reshape(-1,3,3)
    if not len(tris) or not np.isfinite(tris).all(): raise ValueError("empty or nonfinite STL")
    return tris

def preflight(t):
    v,idx=np.unique(np.round(t.reshape(-1,3),6),axis=0,return_inverse=True)
    f=idx.reshape(-1,3); tri=v[f]
    n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    areas=np.linalg.norm(n,axis=1)/2
    directed=np.vstack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
    ed,inv,cnt=np.unique(np.sort(directed,axis=1),axis=0,return_inverse=True,return_counts=True)
    balance=np.bincount(inv,weights=np.where(directed[:,0]<directed[:,1],1,-1),minlength=len(ed))
    volume=float(np.einsum("ij,ij->i",tri[:,0]-v.mean(0),n).sum()/6)
    return v,f,{"triangles":len(f),"vertices":len(v),"dims_mm":np.ptp(v,axis=0).tolist(),
      "boundary_edges":int((cnt==1).sum()),"nonmanifold_edges":int((cnt>2).sum()),
      "winding_edge_issues":int(((cnt==2)&(balance!=0)).sum()),
      "degenerate_faces":int((areas<=1e-10).sum()),"signed_volume_mm3":volume,
      "solid_equivalent_g_PLA_1_24":round(max(0,volume)*.00124,3),
      "duplicate_faces":len(f)-len(np.unique(np.sort(f,axis=1),axis=0))}
def orientation(v,f,name):
    q=v@ROT[name].T; q-=q.min(0)
    t=q[f]; nt=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); a=np.linalg.norm(nt,axis=1)/2
    down=nt[:,2]/np.maximum(2*a,1e-12)
    base=(t[:,:,2].max(1)<.001)
    over=(down<-.7071)&~base
    dims=np.ptp(q,axis=0); basearea=float(a[base].sum())
    # Overhang area is only geometric exposure; this counts some naturally supported bridges.
    return q,{"orientation":name,"dims":dims.tolist(),"base_area_mm2":basearea,
     "overhang_area_mm2":float(a[over].sum()),"area_mm2":float(a.sum()),
     "score":float(a[over].sum()+dims[2]*.3-max(0,basearea)*.012)}
def mask_option(q,f,name,angle,pad,grid):
    r=math.radians(angle)
    M=np.array([[math.cos(r),-math.sin(r),0],[math.sin(r),math.cos(r),0],[0,0,1]])
    q=q@M.T; q-=q.min(0); dims=np.ptp(q,axis=0)
    p=math.ceil(pad/grid)+2
    w=math.ceil(dims[0]/grid)+2*p+2; h=math.ceil(dims[1]/grid)+2*p+2
    if w*h>2_000_000: return None
    im=Image.new("1",(w,h),0); dr=ImageDraw.Draw(im); xy=q[:,:2]/grid+p
    for t in f: dr.polygon([tuple(xy[i]) for i in t],fill=1)
    yy,xx=np.ogrid[-p+1:p,-p+1:p]
    m=binary_dilation(np.asarray(im,dtype=bool), structure=xx*xx+yy*yy<=(p-1)**2)
    return {"q":q,"face":f,"m":m,"h":h,"w":w,"p":p,"angle":angle,"orientation":name,"pad_mm":pad,"dims":dims.tolist()}
def new_plate(printer,margin,grid):
    x,y,z=DIMS[printer]
    return {"printer":printer,"occ":np.zeros((int((y-2*margin)//grid),int((x-2*margin)//grid)),bool),"z":z,
            "parts":[],"mx":0,"my":0,"area":0}
def candidates(occ,o):
    h,w=o["m"].shape; H,W=occ.shape
    if h>H or w>W:return np.empty((0,2),int)
    if not occ.any(): return np.array([[0,0]])
    conv=fftconvolve(occ.astype(np.float32),o["m"][::-1,::-1].astype(np.float32),mode="valid")
    return np.argwhere(conv<.25)
def pack(items,printers,margin,grid,mode,cap_open):
    plates=[new_plate(p,margin,grid) for p in printers] if cap_open else []
    # Diversify ordering across plate area / height / longest edge.
    sorters=[lambda i:(-i["mask_area"],-i["long"]),
             lambda i:(-i["long"],-i["mask_area"]),
             lambda i:(-i["height"],-i["mask_area"])]
    missing=[]
    for item in sorted(items,key=sorters[mode]):
        best=None
        for j,pl in enumerate(plates):
            for o in item["options"]:
                if o["dims"][2]>pl["z"]:continue
                pts=candidates(pl["occ"],o)
                if not len(pts):continue
                ys,xs=pts[:,0],pts[:,1]; mx=np.maximum(pl["mx"],xs+o["w"]); my=np.maximum(pl["my"],ys+o["h"])
                scores=mx*my+.3*mx+my+ys*.03+xs*.01
                # Prefer filling smaller compatible plate before consuming oversized capacity.
                scores=scores+pl["occ"].size*.025+o.get("orientation_penalty",0)
                k=int(scores.argmin()); x,y=int(xs[k]),int(ys[k])
                cand=(float(scores[k]),j,x,y,o)
                if best is None or cand[0]<best[0]:
                    if not np.any(pl["occ"][y:y+o["h"],x:x+o["w"]]&o["m"]):best=cand
        if best is None and not cap_open:
            pl=new_plate(printers[0],margin,grid)
            opts=[o for o in item["options"] if o["w"]<=pl["occ"].shape[1] and o["h"]<=pl["occ"].shape[0] and o["dims"][2]<=pl["z"]]
            if opts:
                o=min(opts,key=lambda d:d["w"]*d["h"]+d.get("orientation_penalty",0));plates.append(pl);best=(0,len(plates)-1,0,0,o)
        if best is None:
            missing.append(item["id"]);continue
        _,j,x,y,o=best; pl=plates[j]; h,w=o["h"],o["w"]
        target=pl["occ"][y:y+h,x:x+w]
        if np.any(target&o["m"]):raise RuntimeError("packing overlap")
        target|=o["m"];pl["mx"]=max(pl["mx"],x+w);pl["my"]=max(pl["my"],y+h)
        pl["area"]+=int(o["m"].sum())
        pl["parts"].append({"item":item,"opt":o,"x":x,"y":y})
    return plates,missing

def export_3mf(parts,path,margin,grid):
    model=ET.Element("model",{"xmlns":NS,"unit":"millimeter","xml:lang":"en-US"})
    res=ET.SubElement(model,"resources");build=ET.SubElement(model,"build")
    for i,r in enumerate(parts,1):
        o=r["opt"]; v=o["q"]+np.array([(r["x"]+o["p"])*grid+margin,(r["y"]+o["p"])*grid+margin,0])
        ob=ET.SubElement(res,"object",{"id":str(i),"type":"model","name":r["item"]["id"]})
        mesh=ET.SubElement(ob,"mesh");vv=ET.SubElement(mesh,"vertices"); ff=ET.SubElement(mesh,"triangles")
        for x,y,z in v: ET.SubElement(vv,"vertex",dict(zip("xyz",[f"{x:.6f}",f"{y:.6f}",f"{z:.6f}"])))
        for a,b,c in o["face"]:ET.SubElement(ff,"triangle",{"v1":str(a),"v2":str(b),"v3":str(c)})
        ET.SubElement(build,"item",{"objectid":str(i)})
    ct='<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rel='<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",ct);z.writestr("_rels/.rels",rel);z.writestr("3D/3dmodel.model",ET.tostring(model,encoding="utf-8",xml_declaration=True))

def run(args):
    src=Path(args.manifest); data=json.loads(src.read_text());out=Path(args.out)
    if out.exists() and any(out.iterdir()):raise ValueError("output folder must be empty")
    out.mkdir(parents=True,exist_ok=True)
    pre=[]; items=[]; errors=[]; used=set()
    printers=args.beds.split(",") if args.beds else [args.printer]
    if any(p not in DIMS for p in printers):raise ValueError("invalid bed name")
    if args.grid<.5 or args.grid>3 or args.margin<2:raise ValueError("grid .5–3 mm; margin ≥2 mm")
    for row in data["parts"]:
        ident=row["id"]; qty=int(row.get("qty",1))
        if ident in used or qty<1:raise ValueError("duplicate id/nonpositive qty")
        used.add(ident); path=src.parent/row["path"]
        v,f,info=preflight(read_stl(path))
        fail=any(info[k] for k in ("boundary_edges","nonmanifold_edges","winding_edge_issues","degenerate_faces","duplicate_faces")) or info["signed_volume_mm3"]<=0
        if fail: errors.append(ident+": invalid closed mesh or winding")
        options=row.get("orientations",["z+"])
        if options==["auto"]:
            if row.get("role")!="decorative":raise ValueError("auto 3D orientations only for decorative role; specify authorized faces")
            options=list(ROT)
        os=[orientation(v,f,n) for n in options]
        os.sort(key=lambda o:o[1]["score"])
        pre.append({"id":ident,**info,"orientation_candidates":[r for _,r in os]})
        if fail:continue
        opts=[]
        for q,r in os:
            support=row.get("support",r["overhang_area_mm2"]>0)
            pad=float(row.get("pad_mm",max(8,min(15,r["dims"][2]/4)) if support else 3))
            if pad< (5 if support else 2):raise ValueError("pad below conservative minimum")
            for ang in args.angles:
                o=mask_option(q,f,r["orientation"],float(ang),pad,args.grid)
                if o:
                    o["orientation_penalty"]=max(0,r["score"]-os[0][1]["score"])*.5/args.grid**2
                    opts.append(o)
        opts=[o for o in opts if any(o["w"]*args.grid<=DIMS[p][0]-2*args.margin and o["h"]*args.grid<=DIMS[p][1]-2*args.margin and o["dims"][2]<=DIMS[p][2] for p in printers)]
        if not opts:errors.append(ident+": no valid orientation fits margin/bed");continue
        for i in range(qty):
            items.append({"id":f"{ident}__{i+1:03d}","options":opts,"mask_area":min(o["m"].sum() for o in opts),"long":max(max(o["dims"][:2]) for o in opts),"height":min(o["dims"][2] for o in opts)})
    result={"status":"GEOMETRY_ONLY_NOT_SLICED","expected_count":sum(int(r.get("qty",1)) for r in data["parts"]),"errors":errors,"preflight":pre,"margin_mm":args.margin,"grid_mm":args.grid}
    if not errors:
        possibilities=[pack(items,printers,args.margin,args.grid,i,bool(args.beds)) for i in range(args.attempts)]
        plates,missing=min(possibilities,key=lambda p:(len(p[1]),sum(bool(b["parts"]) for b in p[0]),sum(b["mx"]*b["my"] for b in p[0])))
        result["unplaced"]=missing
        result["area_bound"]={"minimum_padded_footprint_mm2":float(sum(i["mask_area"] for i in items)*args.grid**2),"available_bed_area_mm2":float(sum(p["occ"].size for p in plates)*args.grid**2),"note":"Area is a lower bound, not a packing feasibility proof."}
        result["plates"]=[]
        for j,pl in enumerate(plates,1):
            persons=[]
            for r in pl["parts"]:
                o=r["opt"]; persons.append({"id":r["item"]["id"],"orientation":o["orientation"],"angle":o["angle"],"dims_mm":o["dims"],"pad_mm":o["pad_mm"],"origin_mm":[(r["x"]+o["p"])*args.grid+args.margin,(r["y"]+o["p"])*args.grid+args.margin]})
            result["plates"].append({"plate":j,"printer":pl["printer"],"object_count":len(persons),"padded_utilization":round(pl["area"]/pl["occ"].size,4),"parts":persons})
            if not missing and persons:
                export_3mf(pl["parts"],out/f"plate_{j:02d}_{pl['printer']}_UNSLICED.3mf",args.margin,args.grid)
                Image.fromarray((pl["occ"]*255).astype(np.uint8)).save(out/f"plate_{j:02d}_padded_mask.png")
        if missing:result["status"]="FAILED_PACK_NO_3MF_EXPORTED"
    else:result["status"]="FAILED_PREFLIGHT_NO_3MF_EXPORTED"
    (out/"report.json").write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print(json.dumps({"status":result["status"],"expected_count":result["expected_count"],"errors":errors,"unplaced":result.get("unplaced",[]),"plates":len(result.get("plates",[]))},ensure_ascii=False))
    return int(result["status"].startswith("FAILED"))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("manifest");p.add_argument("--out",required=True);p.add_argument("--printer",choices=DIMS,default="h2s")
    p.add_argument("--beds",help="fixed mixed bed list: h2s,h2s,h2s,a1; no extra plates")
    p.add_argument("--grid",type=float,default=1.0);p.add_argument("--margin",type=float,default=5);p.add_argument("--angles",type=float,nargs="+",default=[0,45,90,135]);p.add_argument("--attempts",type=int,choices=[1,2,3],default=3)
    try:return run(p.parse_args())
    except Exception as e:print(f"BLOCKED: {e}",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
