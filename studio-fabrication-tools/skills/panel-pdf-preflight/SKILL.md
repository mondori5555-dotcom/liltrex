---
name: panel-pdf-preflight
description: Check a PDF submission or architectural presentation panel against expected A-series/custom sheet dimensions, displayed orientation, visual edge clearance, blank pages and upload size. Use for preflight, not editing or certifying PDF/X.
---

Run `scripts/preflight.py` on the exported PDF with the actual brief's size,
orientation and safe margin. Use `--max-mib` only when the limit is in binary
MiB; use `--max-mb` for decimal MB. The script reads the visible crop, never
modifies the source, and returns review flags by page. Set `--safe-mm 0` for
intentional full bleed or pass the stated margin. Review the rendered document
as well: edge ink is not proof of accidental clipping, and raster checks cannot
prove print fidelity, font embedding, colors, image DPI or PDF/X compliance.
