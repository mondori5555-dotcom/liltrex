# PLA settings and failure reduction (0.4 mm nozzle)

These are starting experiments, not manufacturer's guaranteed presets. Start from the installed machine/filament/process profile; change one variable at a time. All values below are engineering starting points unless labelled official. For thin features check the actual toolpaths: Arachne variable-width walls can differ from nominal line count. Record bed type, nozzle, material lot, layer, profile version, test and measured result.

| Setting | Starting point / decision |
|---|---|
| Layer | 0.16 mm detailed/mating surfaces, 0.20 mm general, 0.24 mm draft/large coarse shells if compatible; inspect curved faces and fit |
| Walls | 2–3 decorative shells, 3–4 general structural, 4+ locally critical bosses/shafts as needed; not a strength certification |
| Infill | 8–12% non-load-bearing shells, 12–20% ordinary parts, local modifier where compression/torsion requires it. Compare gyroid/cubic and non-crossing patterns if nozzle knock/travel an issue |
| Top/bottom | keep physical thickness generally ~0.8–1.2 mm starting; more where spans/loads demand it, not fixed layer count when layer height changes |
| Line width | use profile, often ~0.42–0.45 mm for 0.4 nozzle; avoid single fragile lines on mechanical tabs. Inspect every narrow web |
| Same PLA tree support interface | start stock; e.g. top Z gap 0.20–0.24 mm at 0.16/0.20 layers as removal-first experiment, XY separation 0.35–0.50 mm, interface 2–3 layers, spacing 0.25–0.45 mm; actual quantization/version matters |
| Overhang | inspect ≥45° self-supporting convention relative to horizontal; slicers use differing angle conventions, verify via preview. Broad horizontal roofs can need support |
| Adhesion | no brim preference: broad clean base, lower risk orientation; if tall/slender or tiny supports unstable, use mouse ears/brim only when appropriate and user accepts change |
| Temps/flow | use official PLA profile/filament packaging as baseline, calibrated max volumetric flow and cooling. Do not globally exceed material limits; draft setting does not imply good layer adhesion |

Support removal: organic trees concentrate contacts and often peel off easily; increase top Z gap or XY gap gradually to ease release but sag, rough underside and dimensional error rise. Dense interface improves underside while making removal harder. Thin branches save plastic but can fail; use more stable tree/normal supports for large flat surfaces if necessary. Supports only from plate are safe only after confirming all required islands and upper overhangs. No support inside threads or narrow channels unless it can be extracted. Use separate part orientation or accessible sacrificial feature where preferable.

Troubleshooting:
- Spaghetti: halt actual failed print, find first detached layer, loose support or island; inspect support stability and adhesion, bed cleaning and nozzle state. Make tall assembly lower/stable, avoid tight layout; print affected pieces only.
- Stringing: check dryness and profile temp, retract/travel/cooling; avoid random aggressive retraction; test temperature tower/flow based on filament.
- First layer detach/lift: clean per bed manufacturer, inspect warping and first layer; no brim is a preference, not a reliability guarantee.
- Holes too tight: measure pin and hole; orient as needed, use local compensation only after coupon/known calibration; never scale entire mechanism to adjust one hole.
- Stuck support: alter interface clearance, shell orientation or part splitting; safety glasses and appropriate tool when prying; do not lever on fragile fit surfaces.
- Weak layers/cracks: address temperature/flow/layer directions, fillets/walls/root section; local strengthening not blanket 100% infill.
- Long print: compare lower Z height, fewer support contacts and travel, larger compatible layer height, reduced low-stress volume and local infill. No blind speed multiplier.
- A1 bed motion: high center of mass and long thin supports can be susceptible; distribute masses and evaluate travel/acceleration using actual profile.

## Research (official or project-maintainer sources verified December 2026)
- [Prusa Knowledge Base: Support material](https://help.prusa3d.com/article/support-material_1698) — orient/split first; organic support removability; top Z contact gap and XY separation affect finish vs release. Prusa suggests 50–75% layer height in its own slicer; don't directly transpose to Bambu.
- [Prusa: Organic Supports](https://help.prusa3d.com/article/organic-supports_480131) — smaller tip/branch distance improves support density but can impede removal.
- [Prusa: Infill](https://help.prusa3d.com/article/infill_42) and [Layers/perimeters](https://help.prusa3d.com/article/layers-and-perimeters_1748) — wall/perimeter count often dominates strength; increased layer height speeds printing with coarser surface; internal pattern tradeoffs and physical shell thickness.
- [Prusa: Modifiers](https://help.prusa3d.com/article/modifiers_1767) — local rigidity settings rather than global material increase.
- [Prusa: Failing supports](https://help.prusa3d.com/article/failing-supports_1807) — orientation/splitting and tree branch density when support fails.
- [OrcaSlicer: Advanced support settings](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_advanced), [Tree support](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_tree), [Walls](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_walls) — semantics for spacing/branch/XY/Z/walls in Orca; labels and defaults may differ from Bambu.
- [Bambu Lab H2S official announcement](https://blog.bambulab.com/h2s-the-ultimate-single-nozzle-3d-printer-now-bigger-than-ever/) — nominal 340×320×340 mm.
- [Bambu Lab A1 manufacturer quick-start PDF](https://cdn1.bambulab.com/documentation/quick-start-b5f1a684f77/A1%20Combo%20Quick%20Start_V0%28EN%29.pdf#page=30) — nominal 256×256×256 mm; follow actual profile for exclusion zones and current materials.
- [Bambu Lab official video: Adjust the Models to Be Printable](https://www.youtube.com/watch?v=3MYKsbd7k0c) — manufacturer tutorial on choosing supports, setting supports, and cutting oversized models.
- [Prusa official article/video: PrusaSlicer 2.6 Organic Supports](https://blog.prusa3d.com/prusaslicer-2-6-is-here-organic-supports-text-embossing-new-cut-tool-and-more_79322/) — organic branches and automatic support painting; concepts transfer, not setting names.
- [CNC Kitchen experimental report: Layer Height vs Strength of FDM Prints](https://www.cnckitchen.com/blog/the-influence-of-layer-height-on-the-strength-of-fdm-3d-prints) — physical hook testing of 0.4 mm nozzle PLA across height and orientation; strength dropped at coarse layers in this setup. For load-bearing PLA, favor 0.16–0.20 mm unless actual part-specific results justify thicker.
- [CNC Kitchen experimental report: 45° print orientations](https://cnckitchen.com/blog/stop-printing-flat-the-45-secret-for-stronger-parts) — original tension and hook testing with several angles; some samples benefited while the test hook did not. This supports evaluating load-oriented geometry, not a universal 45° rule.
- [CNC Kitchen physical tests: Gradient infill](https://www.cnckitchen.com/blog/gradient-infill-for-3d-prints) — bending/hook test experiments motivate locally placed material. Do not copy arbitrary G-code modification methods; use slicer-native modifiers and compare actual parts.
