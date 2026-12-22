#!/usr/bin/env python3
"""Audit actual slicer metadata, not physics or toolpath quality (stdlib only)."""
import argparse, hashlib, json, re, sys, tempfile, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from collections import Counter

def geometry_audit(z,names,issues,warnings):
    entries="3D/3dmodel.model"
    if entries not in names:issues.append("missing model geometry entry");return
    cache={}
    def read_model(path):
      if path in cache:return cache[path]
      if path not in names:
        issues.append(f"missing component file {path}");return {},[]
      doc=ET.fromstring(z.read(path)); res={}
      for ob in doc.findall("./{*}resources/{*}object"):
        mid=ob.get("id"); m=ob.find("./{*}mesh")
        vc=len(m.findall("./{*}vertices/{*}vertex")) if m is not None else 0
        tc=len(m.findall("./{*}triangles/{*}triangle")) if m is not None else 0
        comps=[]
        for cp in ob.findall("./{*}components/{*}component"):
          dest=next((v for k,v in cp.attrib.items() if k.endswith("}path") or k=="path"),path).lstrip("/")
          comps.append((dest,cp.get("objectid")))
        if mid in res:issues.append(f"duplicate geometry id {path}:{mid}")
        res[mid]=(vc,tc,comps)
      build=[(item.get("objectid"),item.get("printable","1")) for item in doc.findall("./{*}build/{*}item")]
      cache[path]=(res,build);return res,build
    checked=set()
    def visit(path,mid,stack):
      if (path,mid) in stack:issues.append(f"cyclic component {path}:{mid}");return
      if (path,mid) in checked:return
      objects,_=read_model(path)
      if mid not in objects:issues.append(f"missing referenced object {path}:{mid}");return
      v,t,c=objects[mid]
      if not ((v>0 and t>0) or c):issues.append(f"empty mesh/component {path}:{mid}")
      for dest,no in c:visit(dest,no,stack|{(path,mid)})
      checked.add((path,mid))
    objects,build=read_model(entries)
    if not build:issues.append("empty build list")
    for mid,printable in build:
      if printable=="0":warnings.append(f"object {mid} marked non-printable")
      visit(entries,mid,set())

def audit(path, expected_count=None, max_hours=None, printer=None, expected_names=None):
    issues=[]; warnings=[]; rows=[]
    try:
      with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):issues.append("duplicate archive member names")
        geometry_audit(z,names,issues,warnings)
        if "Metadata/slice_info.config" not in names:
          return {"file":str(path),"status":"UNSLICED_OR_UNRECOGNIZED","errors":issues+["missing slice_info.config"],"warnings":warnings,"plates":rows}
        root=ET.fromstring(z.read("Metadata/slice_info.config"))
        cfg={}
        if "Metadata/project_settings.config" in names:
          try:cfg=json.loads(z.read("Metadata/project_settings.config"))
          except (ValueError,TypeError):warnings.append("project_settings.config not readable JSON")
        else:warnings.append("project settings unavailable")
        identity=" ".join(str(cfg.get(k,"")) for k in ("printer_settings_id","printer_model","printer_model_id"))
        def finite_float(v,tag):
          try:
            n=float(v); assert n>0 and n<float("inf");return n
          except (ValueError,TypeError,AssertionError):issues.append(f"invalid/missing {tag}: {v}");return None
        indices=set(); allnames=[]
        for plate in root.findall(".//plate"):
          md={m.attrib.get("key"):m.attrib.get("value") for m in plate.findall("metadata")}
          no=md.get("index")
          if not no or not no.isdigit() or no in indices:
            issues.append(f"invalid/duplicate plate index {no}")
          indices.add(no)
          if md.get("outside")!="false":issues.append(f"plate {no}: outside={md.get('outside')}")
          item=plate.findall("object")
          skipped=[o.attrib.get("name","?") for o in item if o.attrib.get("skipped")!="false"]
          if skipped:issues.append(f"plate {no}: skipped/unknown {skipped}")
          if not item:issues.append(f"plate {no}: no sliced object metadata")
          objnames=[o.attrib.get("name","") for o in item];allnames+=objnames
          gc=f"Metadata/plate_{no}.gcode"
          gcode_size=z.getinfo(gc).file_size if gc in names else 0
          if not gcode_size:issues.append(f"plate {no}: no G-code")
          elif gc+".md5" in names:
            md5=hashlib.md5()
            with z.open(gc) as f:
              for chunk in iter(lambda:f.read(1024*1024),b""):md5.update(chunk)
            expected=z.read(gc+".md5").decode("ascii").strip().lower()
            if md5.hexdigest()!=expected:issues.append(f"plate {no}: G-code checksum mismatch")
          else:warnings.append(f"plate {no}: G-code checksum not supplied")
          g=finite_float(md.get("weight"),f"plate {no} weight(g)")
          seconds=finite_float(md.get("prediction"),f"plate {no} prediction(s)")
          if max_hours and seconds is not None and seconds>max_hours*3600:issues.append(f"plate {no}: exceeds {max_hours} h cap")
          nozzle=md.get("nozzle_diameters","")
          if not nozzle:warnings.append(f"plate {no}: unknown nozzle")
          elif any(x not in ("0.4","0.40") for x in re.split(r"[,; ]+",nozzle) if x):warnings.append(f"plate {no}: nozzle {nozzle} not 0.4 mm")
          if md.get("support_used") not in ("true","false"):warnings.append(f"plate {no}: support metadata unknown")
          rows.append({"index":no,"weight_g":g,"time_s":seconds,"hours":round(seconds/3600,3) if seconds is not None else None,
                      "outside":md.get("outside"),"support_used":md.get("support_used"),"count":len(item),"names":objnames,"gcode_size":gcode_size,
                      "filament": [{"type":f.attrib.get("type"),"used_g":f.attrib.get("used_g")} for f in plate.findall("filament")],
                      "printer_model_id":md.get("printer_model_id"),"nozzle":nozzle})
        if not rows:issues.append("no sliced plates")
        actual=sum(p["count"] for p in rows)
        if expected_count is not None and actual!=expected_count:issues.append(f"count expected {expected_count}, found {actual}")
        if expected_names is not None and Counter(allnames)!=Counter(expected_names):issues.append("exact part-name multiplicity differs from expected")
        if printer:
          info=(identity+" "+" ".join(p["printer_model_id"] or "" for p in rows)).lower()
          # Match exact named machine signature, not H2D/A1 mini or other similarly named model.
          if printer=="a1":
            match=bool(re.search(r"\b(?:bambu lab )?a1\b",info)) and not re.search(r"a1[ _-]?mini",info)
          else:match=bool(re.search(r"\b(?:bambu lab )?h2s\b",info))
          if not match:issues.append(f"printer profile not confirmed as {printer}: {info.strip() or 'missing'}")
        if any(any(f["type"] not in ("PLA","PLA+") for f in p["filament"] if f["type"]) for p in rows):warnings.append("non-PLA filament recorded; verify request")
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,ET.ParseError) as e:
        issues.append(f"unreadable archive: {e}")
    return {"file":str(path),"status":"FAILED_METADATA_AUDIT" if issues else "PASS_METADATA_ONLY",
            "errors":issues,"warnings":warnings,"plates":rows,
            "total_g":round(sum(p["weight_g"] or 0 for p in rows),2),"total_hours":round(sum(p["time_s"] or 0 for p in rows)/3600,3),
            "scope":"Slice metadata only. Requires geometry review, support/first-layer/travel preview, fit/strength validation."}

def self_test():
    with tempfile.TemporaryDirectory() as d:
      p=Path(d)/"test.3mf"
      def make(outside="false",skipped="false",gcode=True, count=2):
        x='<config><plate><metadata key="index" value="1"/><metadata key="weight" value="10.0"/><metadata key="prediction" value="500"/><metadata key="outside" value="'+outside+'"/><metadata key="support_used" value="true"/><metadata key="nozzle_diameters" value="0.4"/>'+''.join(f'<object name="x{i}" skipped="{skipped}"/>' for i in range(count))+'</plate></config>'
        with zipfile.ZipFile(p,"w") as z:
          z.writestr("3D/3dmodel.model",'<model><resources><object id="1"><mesh><vertices><vertex x="0" y="0" z="0"/></vertices><triangles><triangle v1="0" v2="0" v3="0"/></triangles></mesh></object></resources><build><item objectid="1"/></build></model>')
          z.writestr("Metadata/slice_info.config",x);z.writestr("Metadata/project_settings.config",json.dumps({"printer_model":"Bambu Lab A1"}))
          if gcode:z.writestr("Metadata/plate_1.gcode","G90")
      make();assert audit(p,2,1,"a1",["x0","x1"])["status"]=="PASS_METADATA_ONLY"
      assert audit(p,2,.01,"a1")["status"]=="FAILED_METADATA_AUDIT"
      assert audit(p,3,1,"a1")["status"]=="FAILED_METADATA_AUDIT"
      assert audit(p,2,1,"h2s")["status"]=="FAILED_METADATA_AUDIT"
      make(outside="true");assert audit(p)["status"]=="FAILED_METADATA_AUDIT"
      make(skipped="true");assert audit(p)["status"]=="FAILED_METADATA_AUDIT"
      make(gcode=False);assert audit(p)["status"]=="FAILED_METADATA_AUDIT"
      make();assert audit(p,expected_names=["x0","other"])["status"]=="FAILED_METADATA_AUDIT"
    print("audit self-test: 8 checks passed")

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("paths",nargs="*");p.add_argument("--expected-count",type=int);p.add_argument("--expected-names",help="JSON list of exact names");p.add_argument("--max-hours",type=float);p.add_argument("--printer",choices=["h2s","a1"]);p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test:self_test();return 0
    if not a.paths:p.error("provide archive path")
    names=json.loads(Path(a.expected_names).read_text()) if a.expected_names else None
    if len(a.paths)>1 and (a.expected_count is not None or names is not None):p.error("provide per-file expected count/names on individual audits")
    r=[audit(q,a.expected_count,a.max_hours,a.printer,names) for q in a.paths]
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return int(any(x["status"]!="PASS_METADATA_ONLY" for x in r))
if __name__=="__main__":sys.exit(main())
