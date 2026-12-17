"""Synthetic fixtures; no customer data or third-party assets."""
from pathlib import Path
import json
import struct
import sys

import ezdxf

def cuboid(path,x,y,z):
    pts=[(i*x,j*y,k*z) for k in (0,1) for j in (0,1) for i in (0,1)]
    faces=((0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5))
    with path.open("wb") as f:
        f.write(bytes(80)+struct.pack("<I",12))
        for a,b,c,d in faces:
            for t in ((a,b,c),(a,c,d)):
                f.write(struct.pack("<12fH",0.,0.,0.,*(v for i in t for v in pts[i]),0))

def rectangle(x1,y1,x2,y2):
    return [(x1,y1),(x2,y1),(x2,y2),(x1,y2)]

def generate(folder):
    folder.mkdir(parents=True,exist_ok=False)
    for label,bad in (("clean",False),("findings",True)):
        d=ezdxf.new()
        d.units=4
        m=d.modelspace()
        for layer in ("WALL_FILL","CORE_GUIDE"):
            d.layers.new(layer)
        m.add_line((0,0),(20,0))
        if bad:
            m.add_line((20,0.02),(0,0.02))
        m.add_lwpolyline(rectangle(50,50,90 if bad else 100,100),close=True,dxfattribs={"layer":"CORE_GUIDE"})
        h=m.add_hatch(dxfattribs={"layer":"WALL_FILL"})
        h.paths.add_polyline_path(rectangle(0,0,30,30),is_closed=True,flags=1)
        h.paths.add_polyline_path(rectangle(9,9,21 if not bad else 15,21),is_closed=True,flags=0)
        d.saveas(folder/(label+".dxf"))
    (folder/"checks.json").write_text(json.dumps({
        "hatch_layers":["WALL_FILL"],"core_layers":["CORE_GUIDE"],
        "doors":{"D01":[10,10,20,20]},"cores":{"C01":[50,50,100,100]}
    },indent=2),encoding="utf8")
    for i,dims in enumerate(((88,78,10),(169,35,22),(63,97,12),(70,51,9))):
        cuboid(folder/f"part{i+1}.stl",*dims)
    cuboid(folder/"tall.stl",5,5,300)

if __name__=="__main__":
    generate(Path(sys.argv[1]))
