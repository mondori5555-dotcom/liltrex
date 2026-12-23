import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from assemble import assemble,svg,dxf,main
def rect(x,y,w,h):return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
def base():
 return {"units":"m","shell":{"outer":rect(0,0,12,8)},"corridors":[{"id":"hall","outer":rect(0,3,12,2)}],"cores":[{"id":"stair","outer":rect(10,5,2,3)}],"templates":[{"id":"u","outer":rect(0,0,4,3),"doors":[{"id":"entry","segment":[[1,3],[2,3]],"connect_to":"hall"}]}],"placements":[{"id":"A","template":"u","origin":[0,0]},{"id":"B","template":"u","origin":[4,8],"rotation_deg":180}]}
class Tests(unittest.TestCase):
 def test_rigid_and_export(self):
  r,s,g,doors=assemble(base());self.assertTrue(r["valid"],r["issues"]);self.assertEqual(r["covered_area"],54);self.assertEqual(r["unassigned_shell_area"],42);self.assertTrue(r["doors"][1]["valid"])
  import ezdxf
  with tempfile.TemporaryDirectory() as t:
   a=Path(t)/"a.svg";b=Path(t)/"a.dxf";svg(a,s,g,doors,r);dxf(b,s,g,doors,r);self.assertIn("<svg",a.read_text());dd=ezdxf.readfile(b);self.assertEqual(dd.units,6);self.assertEqual(len(dd.modelspace().query("LINE")),2)
 def test_overlap_outside_invalid_entry(self):
  d=base();d["placements"][1]["origin"]=[1,1];d["placements"][1]["rotation_deg"]=0
  r,*_=assemble(d);self.assertFalse(r["valid"]);self.assertIn("overlap",{x["type"] for x in r["issues"]});self.assertIn("entry_connection",{x["type"] for x in r["issues"]})
  d["placements"][1]["origin"]=[11,6];r,*_=assemble(d);self.assertIn("outside_shell",{x["type"] for x in r["issues"]})
 def test_duplicates_and_bad_input(self):
  d=base();d["placements"][1]["id"]="A"
  with self.assertRaises(ValueError):assemble(d)
  d=base();d["templates"][0]["outer"]=[[0,0],[2,2],[0,2],[2,0]]
  with self.assertRaises(ValueError):assemble(d)
 def test_cli_semantic_export(self):
  import json
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/"input.json").write_text(json.dumps(base()));args=[str(p/"input.json"),"--output",str(p/"audit.json"),"--semantic",str(p/"semantic.json"),"--svg",str(p/"model.svg"),"--dxf",str(p/"model.dxf")]
   self.assertEqual(main(args),0);d=json.loads((p/"semantic.json").read_text());self.assertEqual(len(d["spaces"]),4);self.assertEqual(len(d["doors"]),2);self.assertEqual({x["use"] for x in d["spaces"]},{"unit","core","corridor"})
 def test_invalid_export_rejected_and_red(self):
  import json,ezdxf
  d=base();d["placements"][1]["origin"]=[1,1];d["placements"][1]["rotation_deg"]=0
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/"input.json").write_text(json.dumps(d));args=[str(p/"input.json"),"--output",str(p/"audit.json"),"--semantic",str(p/"semantic.json"),"--svg",str(p/"model.svg"),"--dxf",str(p/"model.dxf")];self.assertEqual(main(args),1);self.assertFalse((p/"semantic.json").exists());self.assertIn("#be2525",(p/"model.svg").read_text());doc=ezdxf.readfile(p/"model.dxf");self.assertEqual(len([e for e in doc.modelspace().query("LINE") if e.dxf.layer=="ENTRY_INVALID"]),1)
 def test_core_corridor_collision(self):
  d=base();d["cores"][0]["outer"]=rect(10,4,2,3)
  r,*_=assemble(d);self.assertTrue(any(x["type"]=="overlap" and set(x["ids"])=={"hall","stair"} for x in r["issues"]))
if __name__=="__main__":unittest.main()
