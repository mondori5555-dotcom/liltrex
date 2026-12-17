import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from samples import generate

ROOT=Path(__file__).resolve().parents[1]
def run(tool,*args):
    name={"cad":"dxf-review/scripts/review.py","pack":"stl-plate-pack/scripts/pack.py"}[tool]
    return subprocess.run([sys.executable,str(ROOT/"skills"/name),*map(str,args)],text=True,capture_output=True)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)/"samples"
        generate(self.folder)

    def test_clean_dxf_ignores_hatch_island(self):
        r=run("cad",self.folder/"clean.dxf","--config",self.folder/"checks.json")
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["findings"],[])

    def test_dxf_catches_known_defects(self):
        r=run("cad",self.folder/"findings.dxf","--config",self.folder/"checks.json")
        self.assertEqual(r.returncode,1,r.stderr)
        f=json.loads(r.stdout)["findings"]
        self.assertEqual({v["check"] for v in f},{"duplicate_line","hatch_in_door","missing_core","unexpected_core"})
        self.assertEqual(next(v["overlap_area"] for v in f if v["check"]=="hatch_in_door"),50.0)

    def test_3mf_keeps_four_distinct_objects(self):
        f=self.folder/"plate.3mf"
        r=run("pack","--printer","a1","--gap",5,"--output",f,*sorted(self.folder.glob("part*.stl")))
        self.assertEqual(r.returncode,0,r.stderr)
        placed=json.loads(r.stdout)["placed"]
        self.assertEqual(len(placed),4)
        with zipfile.ZipFile(f) as z:
            ns={"m":"http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
            model=ET.fromstring(z.read("3D/3dmodel.model"))
        self.assertEqual(model.attrib["unit"],"millimeter")
        objects=model.findall(".//m:object",ns)
        items=model.findall(".//m:item",ns)
        self.assertEqual(len(objects),4)
        self.assertEqual(len(items),4)
        for item,obj,d in zip(items,objects,placed):
            self.assertEqual(item.attrib["objectid"],obj.attrib["id"])
            self.assertEqual(list(map(float,item.attrib["transform"].split()[-3:])),d["xy"]+[0.])
            pts=[[float(e.attrib[k]) for k in "xyz"] for e in obj.findall(".//m:vertex",ns)]
            for j in range(2):
                self.assertAlmostEqual(max(v[j] for v in pts)-min(v[j] for v in pts),d["xy_size"][j])

    def test_unplaced_prevents_accidental_partial_plate(self):
        f=self.folder/"plate.3mf"
        args=("--printer","a1","--output",f,self.folder/"part1.stl",self.folder/"tall.stl")
        r=run("pack",*args)
        self.assertEqual(r.returncode,1,r.stderr)
        self.assertFalse(f.exists())
        self.assertEqual(json.loads(r.stdout)["unplaced"][0]["name"],"tall.stl")
        r=run("pack","--allow-partial",*args)
        self.assertEqual(r.returncode,1,r.stderr)
        self.assertTrue(f.exists())

if __name__=="__main__":
    unittest.main()
