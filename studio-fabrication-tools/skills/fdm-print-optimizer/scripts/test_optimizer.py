#!/usr/bin/env python3
"""Synthetic smoke tests for geometry, mixed-bed packing and refusal behavior."""
import json, tempfile, zipfile
from pathlib import Path
import numpy as np
from xml.etree import ElementTree as ET
from optimize_stl import preflight,read_stl,run
from types import SimpleNamespace
# Consistent outward face winding for cuboid.
F=np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],
            [1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]])
def make_cube(p,dim,broken=False):
    x,y,z=dim;v=np.array([[0,0,0],[x,0,0],[x,y,0],[0,y,0],[0,0,z],[x,0,z],[x,y,z],[0,y,z]])
    faces=F[:-1] if broken else F
    with p.open("w") as f:
      f.write("solid fixture\n")
      for t in faces:
        f.write("facet normal 0 0 0\nouter loop\n")
        for i in t:f.write("vertex %s %s %s\n"%tuple(v[i]))
        f.write("endloop\nendfacet\n")
      f.write("endsolid fixture\n")
def trial(root,tag,rows,beds):
    p=root/f"{tag}.json";p.write_text(json.dumps({"parts":rows}));out=root/tag
    code=run(SimpleNamespace(manifest=str(p),out=str(out),beds=beds,printer="h2s",margin=5,grid=1.0,angles=[0,90],attempts=3))
    return code,json.loads((out/"report.json").read_text()),out
def main():
  with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    make_cube(root/"normal.stl",(70,50,10));make_cube(root/"large.stl",(290,170,15));make_cube(root/"bad.stl",(30,30,30),True)
    info=preflight(read_stl(root/"normal.stl"))[2];assert info["signed_volume_mm3"]==35000 and info["boundary_edges"]==0
    assert preflight(read_stl(root/"bad.stl"))[2]["boundary_edges"]==3
    rows=[{"id":"box","path":"normal.stl","qty":5,"role":"structure","orientations":["z+"],"support":False},{"id":"large","path":"large.stl","qty":1,"role":"structure","orientations":["z+"],"support":False}]
    code,r,out=trial(root,"good",rows,"h2s,a1")
    assert code==0 and sum(p["object_count"] for p in r["plates"])==6
    assert len(r["unplaced"])==0
    for plate in r["plates"]:
      if plate["object_count"]:
        z=zipfile.ZipFile(out/f"plate_{plate['plate']:02d}_{plate['printer']}_UNSLICED.3mf")
        model=ET.fromstring(z.read("3D/3dmodel.model"));assert len(model.findall(".//{*}build/{*}item"))==plate["object_count"];z.close()
    rows=[{"id":"big","path":"large.stl","qty":4,"support":False}]
    code,r,out=trial(root,"no_fit",rows,"h2s")
    assert code!=0 and r["unplaced"] and not list(out.glob("*.3mf"))
    rows=[{"id":"broken","path":"bad.stl","qty":1,"support":False}]
    code,r,out=trial(root,"broken",rows,"h2s")
    assert code!=0 and r["errors"] and not list(out.glob("*.3mf"))
    print("optimizer self-test: manifold/closed mesh, mixed beds, complete count, valid generic 3MF, impossible pack refusal, broken mesh refusal passed")
if __name__=="__main__":main()
