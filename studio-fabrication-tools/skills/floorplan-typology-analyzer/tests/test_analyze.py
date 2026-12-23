import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from analyze import analyze,from_dxf
def rect(x,y,w,h):return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
class Tests(unittest.TestCase):
 def test_spaces_and_access(self):
  d={"units":"m","shell":{"outer":rect(0,0,10,6)},"spaces":[{"id":"a","use":"living","outer":rect(0,0,5,6)},{"id":"b","outer":rect(5,0,5,6)}],"doors":[{"id":"d","between":["a","b"],"segment":[[5,2],[5,3]]}]}
  r=analyze(d);self.assertAlmostEqual(r["coverage_ratio"],1);self.assertEqual(r["use_area_sum"],{"living":30,"unknown":30});self.assertEqual(r["shared_boundaries"][0]["shared_boundary"],6);self.assertTrue(r["door_links"][0]["valid_geometry"])
  d["doors"][0]["segment"]=[[4,2],[4,3]]
  self.assertFalse(analyze(d)["door_links"][0]["valid_geometry"])
 def test_overlap_outside(self):
  d={"units":"m","shell":{"outer":rect(0,0,5,5)},"spaces":[{"id":"a","outer":rect(0,0,4,4)},{"id":"b","outer":rect(3,3,3,3)}]}
  r=analyze(d);self.assertEqual(r["overlap_pairs"][0]["area"],1);self.assertEqual(r["outside_shell_area"],5)
 def test_si_normalization(self):
  r=analyze({"units":"mm","spaces":[{"id":"x","outer":rect(0,0,4000,6000)}]});self.assertAlmostEqual(r["metric_si"]["space_area_sum_m2"],24);self.assertAlmostEqual(r["metric_si"]["spaces"][0]["perimeter_m"],20)
 def test_invalid_polygon(self):
  with self.assertRaises(ValueError):analyze({"units":"m","spaces":[{"id":"a","outer":[[0,0],[2,2],[0,2],[2,0]]}]})
 def test_dxf(self):
  import ezdxf
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"a.dxf";doc=ezdxf.new();doc.units=6;doc.layers.new("ROOM");doc.modelspace().add_lwpolyline(rect(0,0,5,6),close=True,dxfattribs={"layer":"ROOM"});doc.saveas(p)
   self.assertEqual(analyze(from_dxf(p,{"ROOM":"room"},"m"))["space_area_sum"],30)
if __name__=="__main__":unittest.main()
