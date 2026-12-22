#!/usr/bin/env python3
"""Serial Bambu Studio CLI slice comparison; no printer access; never disables checks.

Explicit complete presets only; native configured 3MF may omit presets.
Returns measured slicer metadata, not a final physical readiness claim.
"""
import argparse,json,os,subprocess,sys
from pathlib import Path
from audit_3mf import audit

def run(args):
    src=Path(args.plan).resolve();data=json.loads(src.read_text());root=src.parent
    out=Path(args.out).resolve()
    if out.exists() and any(out.iterdir()):raise ValueError("output folder must be empty")
    out.mkdir(parents=True,exist_ok=True)
    exe=Path(args.slicer).resolve()
    if not exe.is_file():raise ValueError("slicer executable not found")
    env=os.environ.copy()
    if exe.name=="AppRun":env["APPDIR"]=str(exe.parent)
    results=[];seen=set()
    for c in data["cases"]:
        label=c["id"]
        if label in seen or not label.replace("_","").replace("-","").isalnum():raise ValueError("duplicate/invalid case id")
        seen.add(label)
        if "expected_count" not in c or c["expected_count"]<1:raise ValueError("explicit expected part count required")
        if c.get("printer") not in ("h2s","a1"):raise ValueError("explicit h2s/a1 printer required")
        infile=(root/c["project"]).resolve()
        if not infile.is_file():raise ValueError(f"missing input {infile}")
        candidate=out/f"{label}.sliced.3mf"; log=out/f"{label}.log"
        cmd=[str(exe),"--orient","0","--arrange","0"]
        # For geometry-only 3MF/individual STL provide complete machine/process/filament presets exported by GUI.
        keys=("machine","process","filament")
        supplied=[k in c for k in keys]
        if any(supplied) and not all(supplied):raise ValueError("all three complete preset files required together")
        if all(supplied):
          cfg={k:(root/c[k]).resolve() for k in keys}
          for k,p in cfg.items():
            if not p.is_file():raise ValueError(f"missing {k} preset")
            if not isinstance(json.loads(p.read_text()),dict):raise ValueError(f"{k} preset not JSON object")
          cmd.extend(["--load-settings",f"{cfg['machine']};{cfg['process']}","--load-filaments",str(cfg["filament"])])
        if c.get("bed_type"):cmd.extend(["--curr-bed-type",c["bed_type"]])
        cmd.extend(["--slice","0","--debug","2","--export-3mf",str(candidate),str(infile)])
        try:
          with log.open("w") as f:
            proc=subprocess.run(cmd,env=env,cwd=out,stdout=f,stderr=subprocess.STDOUT,timeout=args.timeout,check=False)
          rc=proc.returncode
        except subprocess.TimeoutExpired:rc=-999
        if rc!=0 or not candidate.is_file():r={"status":"SLICER_FAILED","error_code":rc,"file":str(candidate),"errors":["CLI failure/no new slice"]}
        else:r=audit(candidate,c["expected_count"],c.get("max_hours"),c["printer"],c.get("expected_names"))
        r["case"]=label;r["log"]=str(log);r["preview_status"]="REQUIRED"
        r["log_messages"]=[line.strip() for line in log.read_text(errors="replace").splitlines() if "[warning]" in line or "[error]" in line][-30:] if log.is_file() else []
        results.append(r)
        (out/"slice_comparison.json").write_text(json.dumps(results,indent=2,ensure_ascii=False))
    valid=[r for r in results if r["status"]=="PASS_METADATA_ONLY"]
    ranked=sorted(valid,key=lambda r:(r["total_g"],r["total_hours"]))
    print(json.dumps({"cases":len(results),"valid_metadata_only":[{"case":r["case"],"g":r["total_g"],"hours":r["total_hours"]} for r in ranked],"note":"Not a release recommendation. Preview, support and mechanical checks are mandatory."},ensure_ascii=False))
    return int(len(valid)==0)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan");p.add_argument("--slicer",required=True);p.add_argument("--out",required=True);p.add_argument("--timeout",type=int,default=900)
    try:return run(p.parse_args())
    except Exception as e:print(f"BLOCKED: {e}",file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
