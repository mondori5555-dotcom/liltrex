import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from diff import read,match,svg,main,registration,register_entities
import ezdxf
def make(path,lines=(),polys=(),arcs=(),texts=(),bulge=False,units=4):
 d=ezdxf.new();d.units=units;m=d.modelspace()
 for a,b in lines:m.add_line(a,b)
 for points in polys:m.add_lwpolyline(points,close=True)
 for c,r,a,b in arcs:m.add_arc(c,r,a,b)
 for s,pt in texts:m.add_text(s,dxfattribs={"insert":pt})
 if bulge:m.add_lwpolyline([(0,0,1),(1,0,0)],format="xyb")
 d.saveas(path)
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.a=Path(self.tmp.name)/"a.dxf";self.b=Path(self.tmp.name)/"b.dxf"
 def tearDown(self):self.tmp.cleanup()
 def test_reorder_reverse_rotate_wrap(self):
  p=[(0,0),(10,0),(10,10),(0,10)]
  make(self.a,[((0,0),(5,0)),((0,3),(5,3))],[p],[((20,20),3,350,10)])
  make(self.b,[((5,3),(0,3)),((5,0),(0,0))],[list(reversed(p[1:]+p[:1]))],[((20,20),3,-10,10)])
  r=match(read(self.a,"mm")[0],read(self.b,"mm")[0],.01,2);self.assertEqual(len(r["unchanged"]),4);self.assertFalse(r["modified"])
 def test_modified_added_removed_text(self):
  make(self.a,[((0,0),(5,0)),((80,0),(90,0))],texts=[("old",(10,10))])
  make(self.b,[((0,.2),(5,.2)),((180,0),(190,0))],texts=[("new",(10,10))])
  r=match(read(self.a,"mm")[0],read(self.b,"mm")[0],.01,.5);self.assertEqual([len(r[k]) for k in ["modified","removed","added"]],[2,1,1])
  out=Path(self.tmp.name)/"a.svg";svg(out,r);self.assertIn("#bd3030",out.read_text());self.assertIn("#098b45",out.read_text())
 def test_ambiguous_does_not_guess(self):
  make(self.a,[((0,0),(5,0))]);make(self.b,[((0,1),(5,1)),((0,-1),(5,-1))])
  r=match(read(self.a,"mm")[0],read(self.b,"mm")[0],.01,2);self.assertEqual(len(r["modified"]),0);self.assertEqual(len(r["added"]),2)
 def test_duplicate_count_and_excluded_and_units(self):
  lines=[((0,0),(5,0))];make(self.a,lines*2);make(self.b,lines,bulge=True)
  a,ea=read(self.a,"mm");b,eb=read(self.b,"mm");r=match(a,b,.01,2);self.assertEqual(len(r["unchanged"]),1);self.assertEqual(len(r["removed"]),1);self.assertTrue(eb)
  with self.assertRaises(ValueError):read(self.b,"m")
  self.assertEqual(main([str(self.a),str(self.b),"--units","mm","--output",str(Path(self.tmp.name)/"out.json"),"--strict"]),2)
 def test_unitless_input_is_flagged(self):
  make(self.a,units=0);make(self.b,units=4)
  _,excluded=read(self.a,"mm");self.assertTrue(any("unitless" in x for x in excluded));self.assertEqual(main([str(self.a),str(self.b),"--units","mm","--output",str(Path(self.tmp.name)/"out.json")]),1)
 def test_spatial_boundary_and_augmenting_match(self):
  make(self.a,[((0,0),(1,0)),((0,.015),(1,.015))]);make(self.b,[((0,.006),(1,.006)),((0,-.009),(1,-.009))]);r=match(read(self.a,"mm")[0],read(self.b,"mm")[0],.01,.02);self.assertEqual(len(r["unchanged"]),2)
 def test_1000_sparse_entities(self):
  lines=[((i*10,0),(i*10+5,0)) for i in range(1000)]
  make(self.a,lines);make(self.b,[(b,a) for a,b in reversed(lines)]);r=match(read(self.a,"mm")[0],read(self.b,"mm")[0],.01,2);self.assertEqual(len(r["unchanged"]),1000)
 def test_explicit_registration_and_revision(self):
  make(self.a,[((1000,2000),(1000,3000)),((1000,3000),(0,3000))]);make(self.b,[((1,1),(1,0)),((1,0),(0,0))],units=6)
  spec={"new_units":"m","anchors":[{"old":[1000,2000],"new":[0,0]},{"old":[1000,3000],"new":[1,0]},{"old":[0,2000],"new":[0,1]}],"check_points":[{"old":[0,3000],"new":[1,1]}]}
  reg=registration(spec,"mm",.001);a=read(self.a,"mm")[0];b=register_entities(read(self.b,"m")[0],reg);self.assertEqual(len(match(a,b,.001,120)["unchanged"]),2)
  make(self.b,[((1,.9),(1,0)),((1,0),(0,0))],units=6);r=match(a,register_entities(read(self.b,"m")[0],reg),.001,120);self.assertEqual(len(r["modified"]),1);self.assertAlmostEqual(r["modified"][0]["distance"],100)
  spec["anchors"][2]["old"]=[2000,2000]
  with self.assertRaises(ValueError):registration(spec,"mm",.001)
 def test_parse_failure(self):
  self.a.write_text("not a dxf");make(self.b)
  self.assertEqual(main([str(self.a),str(self.b),"--units","mm","--output",str(Path(self.tmp.name)/"out.json")]),2)
if __name__=="__main__":unittest.main()
