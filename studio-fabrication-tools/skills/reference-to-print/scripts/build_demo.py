"""Build and independently check the folded-wing cradle example."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
SKILLS=HERE.parents[1]

def run(args, output=None):
    r=subprocess.run(args,text=True,capture_output=True)
    if output and r.stdout:
        output.write_text(r.stdout,encoding="utf-8")
    return r

def card(path,width,thickness):
    s=f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 650 275" font-family="sans-serif">
    <rect width="650" height="275" fill="#f6f4ed"/>
    <text x="30" y="42" font-size="27" font-weight="bold" fill="#19392e">Folded wing phone cradle</text>
    <text x="30" y="75" font-size="14">Concept section • not a measured phone or load test</text>
    <path d="M61 220 H377 V207 H61 Z M125 207 L207 108 H218 L335 207 Z M90 207 L100 189 H111 V207 Z" fill="#235a47"/>
    <path d="M119 202 L180 79 L190 83 L129 206 Z" fill="none" stroke="#ad532b" stroke-width="3"/>
    <text x="397" y="135" font-size="15">Two wings support the back.</text>
    <text x="397" y="160" font-size="15">Lips stop sliding; middle stays open.</text>
    <text x="397" y="185" font-size="15">Input width: {width:g} mm</text>
    <text x="397" y="207" font-size="15">Case depth: {thickness:g} mm</text>
    <text x="30" y="253" font-size="13" fill="#19392e">Real STL bounds and checks are recorded separately in JSON.</text></svg>'''
    path.write_text(s,encoding="utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--printer",choices=("a1","h2s"),default="a1")
    p.add_argument("--width",type=float,default=77)
    p.add_argument("--thickness",type=float,default=12)
    a=p.parse_args()
    if (not math.isfinite(a.width) or not math.isfinite(a.thickness) or
        not 55<=a.width<=110 or not 7<=a.thickness<=24):
        p.error("Expected 55–110 mm width and 7–24 mm thickness")
    if a.out.exists():
        p.error("Choose a previously unused output directory")
    scad=shutil.which("openscad")
    audit=SKILLS/"stl-mesh-preflight/scripts/preflight.py"
    pack=SKILLS/"stl-plate-pack/scripts/pack.py"
    if not scad or not audit.is_file() or not pack.is_file():
        p.error("Install OpenSCAD and keep the adjacent mesh and plate skills available")
    a.out.mkdir(parents=True)
    source=a.out/"cradle.scad";stl=a.out/"cradle.stl"
    original=(HERE/"folded_wing.scad").read_text(encoding="utf-8")
    source.write_text(original.replace("phone_width = 77;",f"phone_width = {a.width:g};").replace(
        "case_depth = 12;",f"case_depth = {a.thickness:g};"),encoding="utf-8")
    card(a.out/"concept-section.svg",a.width,a.thickness)
    r=run([scad,"-o",str(stl),str(source)])
    (a.out/"openscad.log").write_text(r.stderr,encoding="utf-8")
    if r.returncode or not stl.exists():
        return 2
    report=a.out/"mesh.json"
    result=run([sys.executable,str(audit),str(stl)],report)
    if result.returncode not in (0,1) or not report.exists():
        p.error("Mesh audit could not run; see output directory")
    mesh=json.loads(report.read_text(encoding="utf-8"))["files"][0]
    # Overhang is a geometric review flag; every structural finding blocks export.
    if any(x["kind"]!="downward_overhang_candidates" for x in mesh["findings"]):
        print("Mesh audit blocked 3MF export; inspect mesh.json.",file=sys.stderr)
        return 1
    r=run([sys.executable,str(pack),"--printer",a.printer,"--output",str(a.out/"plate.3mf"),str(stl)],a.out/"plate.json")
    if r.returncode: print(r.stderr or "Plate did not fit.",file=sys.stderr)
    else: print("CAD checks complete. Inspect mesh.json and slice before use; no physical test.")
    return r.returncode

if __name__=="__main__":sys.exit(main())
