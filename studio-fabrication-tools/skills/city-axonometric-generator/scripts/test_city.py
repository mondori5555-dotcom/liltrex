#!/usr/bin/env python3
import unittest,tempfile,copy,json,sys,subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
import ezdxf
from axono_core import *
from city_axono import run
from dxf_footprints_to_city import convert
HERE=Path(__file__).resolve().parent;EX=HERE.parent/"examples"
def geom(p):
    doc=ezdxf.readfile(p/"axonometric.dxf")
    assert doc.units==4 and not doc.audit().errors
    return sorted((e.dxf.layer, tuple(round(v,6) for v in e.dxf.start),tuple(round(v,6) for v in e.dxf.end)) for e in doc.modelspace().query("LINE"))
class Tests(unittest.TestCase):
 def setUp(self):
    self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.a=json.loads((EX/"city.json").read_text());self.i=0
 def tearDown(self):self.t.cleanup()
 def process(self,a=None,wire=False):
    self.i+=1;f=self.p/f"{self.i}.json";out=self.p/f"out{self.i}";f.write_text(json.dumps(a or self.a));r=run(f,out,wire);return r,out
 def test_city_actual_output(self):
    r,p=self.process();L=geom(p);svg=ET.parse(p/"axonometric.svg")
    self.assertEqual(len(L),len(svg.findall(".//{*}line")));self.assertEqual(len(L),r["geometry"]["projected_segments"])
    self.assertEqual([b["height_m"] for b in r["buildings"]],[4.,12.,7.]);self.assertEqual(r["buildings"][0]["footprint_area_m2"],100)
    self.assertGreater(r["geometry"]["hidden_edges"],0)
    self.assertIn("FLOOR",r["line_classes"])
 def test_large_origin_invariance(self):
    r,p=self.process();a=copy.deepcopy(self.a)
    for b in a["buildings"]:
      b["footprint_m"]=[[q[0]+1234567,q[1]-2222222] for q in b["footprint_m"]]
      b["base_elevation_m"]+=1000
    a["origin_m"]=[a["origin_m"][0]+1234567,a["origin_m"][1]-2222222];a["origin_elevation_m"]+=1000
    r2,p2=self.process(a);self.assertEqual(geom(p),geom(p2));self.assertEqual(r["svg_paper_mm"],r2["svg_paper_mm"])
 def test_adjacent_footprints_and_wireframe(self):
    a=copy.deepcopy(self.a);a["buildings"]=a["buildings"][:2]
    r,_=self.process(a);w,_=self.process(a,wire=True)
    self.assertEqual(len(r["buildings"]),2);self.assertLess(r["geometry"]["projected_segments"],w["geometry"]["projected_segments"]);self.assertEqual(w["geometry"]["hidden_edges"],0)
 def test_reflected_winding_concave(self):
    p=[[0,0],[4,0],[4,1],[1,1],[1,4],[0,4]]
    tr=triangulate(p);self.assertAlmostEqual(sum(abs(signed_area(t)) for t in tr),7)
    tr=triangulate(p[::-1]);self.assertAlmostEqual(sum(abs(signed_area(t)) for t in tr),7)
 def test_invalid_missing_and_geo(self):
    mutations=[lambda a:a.pop("scale_denominator"),lambda a:a["buildings"][0].pop("height_m"),lambda a:a["buildings"][1].pop("floor_height_m"),lambda a:a["buildings"][1].update({"height_m":10}),lambda a:a["buildings"][1].update({"id":"A"}),lambda a:a.update({"units":"degrees"}),lambda a:a.update({"source_crs":"EPSG:4326"}),lambda a:a["buildings"][0].update({"footprint_m":[[0,0],[10,10],[0,10],[10,0]]}),lambda a:a["view"].update({"elevation_deg":0})]
    for m in mutations:
      a=copy.deepcopy(self.a);m(a)
      with self.assertRaises((ValueError,KeyError)):self.process(a)
 def test_dxf_footprint_adapter(self):
    d=ezdxf.new("R2010");d.units=6;m=d.modelspace();side=copy.deepcopy(self.a)
    for row in side["buildings"]:
      e=m.add_lwpolyline(row.pop("footprint_m"),close=True);row["handle"]=e.dxf.handle
    m.add_text("ignored",dxfattribs={"insert":(1,1)})
    p=self.p/"source.dxf";d.saveas(p);q=convert(p,side)
    r1,p1=self.process();r2,p2=self.process(q);self.assertEqual(geom(p1),geom(p2));self.assertTrue(all(x["cad_handle"] for x in r2["buildings"]));self.assertEqual(r2["cad_mapping_summary"]["ignored_by_type"],{"TEXT":1})
    side["buildings"][1]["handle"]=side["buildings"][0]["handle"]
    with self.assertRaises(ValueError):convert(p,side)
 def test_roof_label_fallback(self):
    r,_=self.process()
    self.assertEqual(r["shortened_labels"],[{"id":"C","requested":"C / L shape","shown":"C"}]);self.assertFalse(r["omitted_labels"])
 def test_bad_json_no_output(self):
    f=self.p/"bad.json";f.write_text("[]");out=self.p/"badout"
    c=subprocess.run([sys.executable,str(HERE/"city_axono.py"),str(f),"--out",str(out)],capture_output=True)
    self.assertEqual(c.returncode,2);self.assertFalse(out.exists())
 def test_analytic_depth_partial_occlusion(self):
    # Orthographic screen-space segment partially obscured, with depth crossing.
    t=Triangle([(0,0,1),(10,0,1),(0,10,1)],"front")
    x=t.covered_interval((-1,1,0),(11,1,0),"back")
    self.assertAlmostEqual(x[0],1/12);self.assertAlmostEqual(x[1],10/12)
    x=t.covered_interval((0,1,0),(8,1,2),"back")
    self.assertAlmostEqual(x[1],0.5,places=4)

if __name__=="__main__":unittest.main(verbosity=2)
