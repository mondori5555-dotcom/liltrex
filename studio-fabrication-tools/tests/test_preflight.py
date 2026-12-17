import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import pymupdf as fitz

ROOT=Path(__file__).resolve().parents[1]
PT=72/25.4
def run(mode,*args):
    tool=ROOT/"skills"/mode/"scripts/preflight.py"
    return subprocess.run([sys.executable,str(tool),*map(str,args)],capture_output=True,text=True)

def voxels(path,cells,drop=False,invert=False):
    c=set(cells)
    directions=[((-1,0,0),(0,4,6,2)),((1,0,0),(1,3,7,5)),((0,-1,0),(0,1,5,4)),
                ((0,1,0),(2,6,7,3)),((0,0,-1),(0,2,3,1)),((0,0,1),(4,5,7,6))]
    faces=[]
    for x,y,z in sorted(c):
        pts=[(x+i,y+j,z+k) for k in (0,1) for j in (0,1) for i in (0,1)]
        for (dx,dy,dz),(a,b,h,d) in directions:
            if (x+dx,y+dy,z+dz) not in c:
                faces.extend(((pts[a],pts[b],pts[h]),(pts[a],pts[h],pts[d])))
    if drop:faces.pop()
    with path.open("wb") as f:
        f.write(bytes(80)+struct.pack("<I",len(faces)))
        for t in faces:
            f.write(struct.pack("<12fH",0,0,0,*(v for p in (t[::-1] if invert else t) for v in p),0))

class PreflightTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d=Path(d.name)
    def make_pdf(self,edge=False,rotated=False,second=False):
        file=self.d/"panel.pdf"
        doc=fitz.open()
        p=doc.new_page(width=297*PT,height=420*PT)
        p.draw_rect(fitz.Rect((1 if edge else 14)*PT,20*PT,110*PT,150*PT),fill=(0,0,0))
        if rotated:p.set_rotation(90)
        if second:doc.new_page(width=595,height=842)
        doc.save(file)
        return file
    def test_panel_checks_display_rotation(self):
        f=self.make_pdf(rotated=True)
        r=run("panel-pdf-preflight",f,"--paper","A3","--orientation","landscape","--pages",1)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["pages"][0]["rotation_degrees"],90)
    def test_panel_finds_edge_blank_and_wrong_size(self):
        f=self.make_pdf(edge=True,second=True)
        r=run("panel-pdf-preflight",f,"--paper","A3","--safe-mm",5,"--pages",1,"--max-mb",0.0001)
        self.assertEqual(r.returncode,1,r.stderr)
        j=json.loads(r.stdout)
        self.assertEqual({o["kind"] for o in j["findings"]},{"file_too_large","page_count_mismatch"})
        self.assertIn("left",j["pages"][0]["findings"][0]["sides"])
        self.assertEqual({o["kind"] for o in j["pages"][1]["findings"]},{"sheet_size_mismatch","no_detectable_ink"})
    def test_closed_cube_is_clean_and_keeps_original(self):
        f=self.d/"cube.stl";voxels(f,[(0,0,0)])
        before=f.read_bytes();r=run("stl-mesh-preflight",f)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertTrue(json.loads(r.stdout)["files"][0]["overhang_evaluated"])
        self.assertEqual(f.read_bytes(),before)
    def test_mesh_reports_overhang_where_it_leaves_bed(self):
        f=self.d/"canopy.stl";voxels(f,[(0,0,0),(0,0,1),(1,0,1)])
        r=run("stl-mesh-preflight",f,"--max-z-mm",1.9)
        self.assertEqual(r.returncode,1,r.stderr)
        j=json.loads(r.stdout)["files"][0]
        self.assertEqual({o["kind"] for o in j["findings"]},{"build_height_exceeded","downward_overhang_candidates"})
        self.assertAlmostEqual(j["overhang_area_mm2"],1.0)
        self.assertTrue(all(x["centroid_mm"][2]==1 for x in j["overhang_examples"]))
    def test_open_mesh_skips_normal_based_overhang(self):
        f=self.d/"open.stl";voxels(f,[(0,0,0)],drop=True)
        r=run("stl-mesh-preflight",f)
        self.assertEqual(r.returncode,1,r.stderr)
        j=json.loads(r.stdout)["files"][0]
        self.assertEqual(j["findings"],[dict(kind="boundary_edges",count=3)])
        self.assertFalse(j["overhang_evaluated"])
    def test_reversed_shell_detected(self):
        f=self.d/"flipped.stl";voxels(f,[(0,0,0)],invert=True)
        r=run("stl-mesh-preflight",f)
        self.assertEqual(r.returncode,1,r.stderr)
        j=json.loads(r.stdout)["files"][0]
        self.assertEqual(j["findings"],[dict(kind="inward_wound_closed_shells",count=1)])
