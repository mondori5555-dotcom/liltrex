import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

DEMO = Path(__file__).resolve().parents[1] / "skills/reference-to-print/scripts/build_demo.py"

@unittest.skipUnless(shutil.which("openscad"),"OpenSCAD executable not installed")
class FoldedWingDemo(unittest.TestCase):
    def test_builds_a1_plate_and_clean_mesh(self):
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"out"
            p=subprocess.run([sys.executable,str(DEMO),"--out",str(dest)],text=True,capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr)
            for file in ("cradle.scad","cradle.stl","plate.3mf","concept-section.svg","mesh.json","plate.json"):
                self.assertGreater((dest/file).stat().st_size,0)
            mesh=json.loads((dest/"mesh.json").read_text())["files"][0]
            self.assertEqual(mesh["bounds_xyz_mm"],[87,67,57])
            self.assertEqual(mesh["findings"],[])
            self.assertEqual(len(mesh["shell_triangle_counts"]),1)
            with zipfile.ZipFile(dest/"plate.3mf") as z:
                x=ET.fromstring(z.read("3D/3dmodel.model"))
            self.assertEqual(x.attrib["unit"],"millimeter")
    def test_fits_h2s_with_a_wider_case(self):
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"out"
            p=subprocess.run([sys.executable,str(DEMO),"--out",str(dest),"--printer","h2s",
                              "--width","88","--thickness","16"],text=True,capture_output=True)
            self.assertEqual(p.returncode,0,p.stderr)
            mesh=json.loads((dest/"mesh.json").read_text())["files"][0]
            self.assertEqual(mesh["bounds_xyz_mm"],[98,70,57])
            self.assertIn("case_depth = 16;",(dest/"cradle.scad").read_text())
