"""Inspect visible panel size, rotation, edge content and upload size without editing PDF."""
import argparse
import json
import math
from pathlib import Path
import sys

try:
    import pymupdf as fitz
except ImportError:
    raise SystemExit("Install PyMuPDF: python -m pip install 'PyMuPDF>=1.24,<2'")

PT_TO_MM = 25.4 / 72.0
SIZES = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594),
         "A3": (297, 420), "A4": (210, 297), "A5": (148, 210)}

def ink_bounds(page, dpi, threshold):
    # Render the rotated crop box without form annotations. Sample grayscale
    # against white; pale artwork and isolated antialiasing can be missed.
    pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, alpha=False, annots=False)
    w, h = pix.width, pix.height
    rows = pix.samples
    # One compiled translation per call keeps scanning bounded by sheet pixels.
    lut = bytes(1 if x <= threshold else 0 for x in range(256))
    minx, miny, maxx, maxy, ink = w, h, -1, -1, 0
    for y in range(h):
        line = rows[y*w:(y+1)*w].translate(lut)
        count = line.count(b'\x01')
        if count:
            ink += count
            miny, maxy = min(miny, y), y
            minx, maxx = min(minx, line.find(b'\x01')), max(maxx, line.rfind(b'\x01'))
    if not ink:
        return None, 0.0
    # Derive from actual pixmap extent, not nominal pixels, to account for edge rounding.
    sx, sy = page.rect.width * PT_TO_MM / w, page.rect.height * PT_TO_MM / h
    return [minx*sx, miny*sy, (w-maxx-1)*sx, (h-maxy-1)*sy], ink/(w*h)

def measure(path, opts):
    expected = SIZES.get(opts.paper) if opts.paper else opts.size_mm
    report = {"file":path.name,"bytes":path.stat().st_size,"settings":{
        "expected_sheet_mm":expected,"orientation":opts.orientation,"dimension_tolerance_mm":opts.tolerance_mm,
        "safe_margin_mm":opts.safe_mm,"ink_threshold":opts.ink_threshold,"requested_scan_dpi":opts.scan_dpi,
    },"findings":[],"pages":[]}
    max_bytes = opts.max_mib * 1024**2 if opts.max_mib else (opts.max_mb * 1000**2 if opts.max_mb else None)
    if max_bytes is not None and report["bytes"] > max_bytes:
        report["findings"].append({"kind":"file_too_large","limit_bytes":int(max_bytes)})
    with fitz.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass or not len(doc):
            raise ValueError("Supply a readable, unencrypted PDF with at least one page.")
        if len(doc)!=opts.pages and opts.pages is not None:
            report["findings"].append({"kind":"page_count_mismatch","expected":opts.pages,"actual":len(doc)})
        if doc.is_repaired:
            report["findings"].append({"kind":"pdf_parser_repaired_document"})
        for p in doc:
            w,h = p.rect.width*PT_TO_MM,p.rect.height*PT_TO_MM
            if min(w,h)<=0 or not all(map(math.isfinite,(w,h))):
                raise ValueError(f"Invalid visible dimensions on page {p.number+1}")
            index=p.number+1
            issues=[]
            if expected and any(abs(a-b)>opts.tolerance_mm for a,b in zip(sorted((w,h)),sorted(expected))):
                issues.append({"kind":"sheet_size_mismatch"})
            orient="square" if abs(w-h)<0.1 else ("landscape" if w>h else "portrait")
            if opts.orientation!="any" and orient!=opts.orientation:
                issues.append({"kind":"orientation_mismatch","expected":opts.orientation})
            # Keep the raster under ~9 million pixels even for unexpectedly large outputs.
            effective=max(1,min(opts.scan_dpi,int(25.4*math.sqrt(9_000_000/(w*h)))))
            if max(w,h)*effective/25.4>12000 or w*h*effective**2/25.4**2>9_500_000:
                raise ValueError(f"Page {index} too large to scan safely")
            margins, coverage=ink_bounds(p,effective,opts.ink_threshold)
            if margins is None:
                issues.append({"kind":"no_detectable_ink"})
            else:
                # Give one sampled pixel of tolerance.
                pad=25.4/effective
                sides=[s for s,m in zip(("left","top","right","bottom"),margins) if m+pad<opts.safe_mm]
                if sides:issues.append({"kind":"ink_inside_safe_margin","sides":sides})
            result={"page":index,"visible_mm":[round(w,3),round(h,3)],"rotation_degrees":p.rotation,
                "orientation":orient,"scan_dpi":effective,"ink_fraction":round(coverage,6),
                "visible_ink_margins_ltrb_mm":[round(m,2) for m in margins] if margins else None,"findings":issues}
            report["pages"].append(result)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    paper=p.add_mutually_exclusive_group()
    paper.add_argument("--paper",choices=SIZES)
    paper.add_argument("--size-mm",nargs=2,type=float,metavar=("WIDTH","HEIGHT"))
    p.add_argument("--orientation",choices=("any","portrait","landscape","square"),default="any")
    p.add_argument("--safe-mm",type=float,default=5)
    p.add_argument("--tolerance-mm",type=float,default=1)
    p.add_argument("--pages",type=int)
    p.add_argument("--scan-dpi",type=int,default=90)
    p.add_argument("--ink-threshold",type=int,default=240)
    limit=p.add_mutually_exclusive_group()
    limit.add_argument("--max-mib",type=float)
    limit.add_argument("--max-mb",type=float)
    a=p.parse_args()
    all_vals=[a.safe_mm,a.tolerance_mm]+list(a.size_mm or [])+[x for x in (a.max_mib,a.max_mb) if x is not None]
    if (not all(map(math.isfinite, all_vals)) or min(a.safe_mm,a.tolerance_mm)<0 or
        (a.size_mm and min(a.size_mm)<=0) or (a.pages is not None and a.pages<1) or
        (a.max_mib is not None and a.max_mib<=0) or (a.max_mb is not None and a.max_mb<=0) or
        not 36<=a.scan_dpi<=180 or not 0<=a.ink_threshold<255):
        p.error("Invalid sizes, limit, resolution or threshold")
    try:
        out=measure(a.file,a)
    except (OSError,ValueError,RuntimeError) as e:
        p.error(str(e))
    print(json.dumps(out,indent=2,ensure_ascii=False))
    return 1 if out["findings"] or any(x["findings"] for x in out["pages"]) else 0

if __name__=="__main__":sys.exit(main())
