#!/usr/bin/env python3
import unittest, tempfile, json, copy, sys, subprocess, math
from pathlib import Path
from xml.etree import ElementTree as ET
import ezdxf
from axono_core import *
from plan_to_axono import run, wall_faces, wall_cut_union
from dxf_to_plan_geometry import convert
from adapt_typology import adapt
HERE=Path(__file__).resolve().parent;EX=HERE.parent/"examples"

def dxf_lines(path):
    d=ezdxf.readfile(path)
    assert d.units==4 and not d.audit().errors
    return [((float(e.dxf.start.x),float(e.dxf.start.y)),(float(e.dxf.end.x),float(e.dxf.end.y)),e.dxf.layer) for e in d.modelspace().query("LINE")]
def canonical(lines,reflect=False):
    p=[((-v[0] if reflect else v[0]),v[1]) for a,b,c in lines for v in [a,b]]
    x=min(v[0] for v in p);y=min(v[1] for v in p)
    return sorted((c,*sorted((tuple(round(z,4) for z in (p[i][0]-x,p[i][1]-y)),tuple(round(z,4) for z in (p[i+1][0]-x,p[i+1][1]-y))))) for i,(_,_,c) in zip(range(0,len(p),2),lines))

class Tests(unittest.TestCase):
 def setUp(self):
    self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.a=json.loads((EX/"unit.json").read_text());self.idx=0
 def tearDown(self):self.t.cleanup()
 def process(self,a=None,wire=False):
    self.idx+=1; f=self.p/f"{self.idx}.json";out=self.p/f"out{self.idx}";f.write_text(json.dumps(a or self.a));r=run(f,out,wire);return r,out
 def test_vector_files_and_dxf(self):
    r,p=self.process();lines=dxf_lines(p/"axonometric.dxf")
    svg=ET.parse(p/"axonometric.svg");self.assertEqual(len(svg.findall(".//{*}line")),len(lines));self.assertEqual(len(lines),r["geometry"]["projected_segments"]);self.assertIn("CUT",r["line_classes"])
    self.assertGreater(r["geometry"]["hidden_edges"],0);self.assertGreater(r["geometry"]["clipped_edges"],0)
 def test_cut_geometry_and_door(self):
    w=self.a["walls"][0];f,r=wall_faces(w,w["id"],1600,lambda p:p,set())
    self.assertTrue(all(v[2]<=1600+1e-6 for x in f for v in x.vertices))
    # no solid face crosses actual door interior near midpoint x=1050,z=900
    for face_obj in f:
      vx=[v[0] for v in face_obj.vertices];vz=[v[2] for v in face_obj.vertices]
      self.assertFalse(min(vx)<1050<max(vx) and min(vz)<900<max(vz))
    r,_=self.process();cab=next(v for v in r["inventory"] if v["id"]=="cabinet");self.assertEqual(cab["visible_top_mm"],1600)
 def test_translation_rotation_reflection(self):
    _,p=self.process();L=dxf_lines(p/"axonometric.dxf")
    b=copy.deepcopy(self.a);b["transform"]={"translation_mm":[25000,-35000]}
    _,p2=self.process(b);self.assertEqual(canonical(L),canonical(dxf_lines(p2/"axonometric.dxf")))
    b=copy.deepcopy(self.a);b["transform"]={"rotation_deg":90};b["view"]["azimuth_deg"]+=90
    _,p3=self.process(b);self.assertEqual(canonical(L),canonical(dxf_lines(p3/"axonometric.dxf")))
    b=copy.deepcopy(self.a);b["transform"]={"mirror_x":True};b["view"]["azimuth_deg"]*=-1
    _,p4=self.process(b);self.assertEqual(canonical(L,True),canonical(dxf_lines(p4/"axonometric.dxf")))
 def test_scale_and_floor(self):
    r,p=self.process();a=copy.deepcopy(self.a);a["scale_denominator"]*=2;a["floor_id"]="L03";a["floor_elevation_mm"]+=3200
    r2,p2=self.process(a)
    self.assertEqual(canonical(dxf_lines(p/"axonometric.dxf")),canonical(dxf_lines(p2/"axonometric.dxf")))
    self.assertAlmostEqual(r["svg_paper_mm"][0]-16,2*(r2["svg_paper_mm"][0]-16),places=3)
    self.assertEqual(r2["floor_id"],"L03")
 def test_missing_height_scale_and_invalid_openings(self):
    for mutate in (lambda a:a.pop("scale_denominator"),lambda a:a["walls"][0].pop("top_mm"),lambda a:a["walls"][0]["openings"][0].update({"start_mm":0}),lambda a:a["walls"][0]["openings"][0].update({"end_mm":8000}),lambda a:a["furniture"][0].update({"id":"south"}),lambda a:a.update({"transform":{"mirror_x":"yes"}}),lambda a:a["slabs"][0].update({"footprint_mm":[[0,0],[10,10],[0,10],[10,0]]})):
      a=copy.deepcopy(self.a);mutate(a)
      with self.assertRaises((ValueError,KeyError)):self.process(a)
 def test_cli_invalid_parser_then_existing_output(self):
    malformed=self.p/"bad.json";malformed.write_text("{not json");out=self.p/"badout"
    c=subprocess.run([sys.executable,str(HERE/"plan_to_axono.py"),str(malformed),"--out",str(out)],capture_output=True)
    self.assertEqual(c.returncode,2);self.assertFalse(out.exists())
    _,out=self.process()
    c=subprocess.run([sys.executable,str(HERE/"plan_to_axono.py"),str(EX/"unit.json"),"--out",str(out)],capture_output=True)
    self.assertEqual(c.returncode,2)
 def test_analytic_depth_clipping(self):
    t=Triangle([(0,0,2),(10,0,2),(0,10,2)],"wall")
    a=(-1,1,0);b=(11,1,0);lo,hi=t.covered_interval(a,b,"behind")
    self.assertAlmostEqual(lo,1/12);self.assertAlmostEqual(hi,10/12)
    self.assertIsNone(t.covered_interval((-1,1,3),(11,1,3),"in-front"))
 def test_adapter(self):
    typ=json.loads((EX/"typology.json").read_text());side=json.loads((EX/"construction-sidecar.json").read_text())
    q=adapt(typ,side);r,p=self.process(q);self.assertEqual(len(r["semantic_space_references"]),2)
    self.assertIn("entry",next(x for x in r["inventory"] if x["id"]=="south")["opening_ids"])
    typ["doors"][0]["segment"][0][1]=1
    with self.assertRaises(ValueError):adapt(typ,side)
 def test_wall_cut_union_corner_and_overlap(self):
    a=face([(0,0,100),(10,0,100),(10,2,100),(0,2,100)],"CUT","a")
    b=face([(8,2,100),(10,2,100),(10,10,100),(8,10,100)],"CUT","b")
    bound,r=wall_cut_union([a,b],{"a","b"},100)
    self.assertEqual(r["cut_overlap_area_mm2"],0)
    # Joined interface x=[8,10],y=2 must not survive; external boundary y=2 below x=8 remains.
    self.assertFalse(any(abs(p[1]-2)<1e-6 and abs(q[1]-2)<1e-6 and min(p[0],q[0])>=8 for p,q,c,src in bound))
    self.assertTrue(any(abs(p[1]-2)<1e-6 and abs(q[1]-2)<1e-6 and max(p[0],q[0])<=8 for p,q,c,src in bound))
    b=face([(8,0,100),(10,0,100),(10,10,100),(8,10,100)],"CUT","b")
    _,r=wall_cut_union([a,b],{"a","b"},100);self.assertAlmostEqual(r["cut_overlap_area_mm2"],4)
 def test_dxf_handle_adapter(self):
    d=ezdxf.new("R2010");d.units=4;m=d.modelspace();side=copy.deepcopy(self.a);side["dxf_units"]="mm"
    for group in ("slabs","walls","furniture"):
      for row in side[group]:
        if group=="walls":e=m.add_line(row.pop("start_mm"),row.pop("end_mm"))
        else:e=m.add_lwpolyline(row.pop("footprint_mm"),close=True)
        row["handle"]=e.dxf.handle
    m.add_text("ignored", dxfattribs={"insert":(1,1)})
    p=self.p/"source.dxf";d.saveas(p);z=convert(p,side)
    expected,_=self.process();actual,_=self.process(z)
    self.assertEqual(actual["geometry"],expected["geometry"]);self.assertEqual(len(actual["cad_entity_refs"]),9);self.assertEqual(actual["cad_mapping_summary"]["ignored_by_type"],{"TEXT":1})
    side["dxf_units"]="m"
    with self.assertRaises(ValueError):convert(p,side)
 def test_wireframe_explicit(self):
    r,_=self.process();w,_=self.process(wire=True)
    self.assertEqual(w["projection"],"wireframe");self.assertGreater(w["geometry"]["projected_segments"],r["geometry"]["projected_segments"])

if __name__=="__main__":unittest.main(verbosity=2)
