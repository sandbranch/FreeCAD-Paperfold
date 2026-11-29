# PaperFold: Project Scope

## What this is

**PaperFold** is a FreeCAD workbench for generating parametric structural
paper/board packaging (folding cartons, corrugated cases, trays, sleeves,
and point-of-sale displays) from industry-standard style conventions
(FEFCO for corrugated, ECMA for folding carton).

It exists because no free/open-source tool currently does FEFCO/ECMA-aware
parametric dieline generation inside a real CAD kernel. Commercial tools
that do this (ArtiosCAD, EngView, KASEMAKE, Cimex) are enterprise-priced
and quote-gated. PaperFold is meant to close that specific gap, not to
be a general packaging suite.

## Explicitly out of scope

- **Plastics packaging** (snap fits, living hinges, bottle-neck finishes,
  blister/clamshell thermoforming). This is a deliberately separate
  problem: different geometry paradigm (solid mechanics / stress-strain
  validation vs. flat-pattern generation), and largely already covered by
  free calculators elsewhere (SABIC Engineering Tools, Fictiv, RD8). If a
  plastics tool gets built later, it should be its own macro or addon,
  not folded into this codebase.
- **Graphic design / print artwork.** PaperFold generates structural
  dielines (cut/crease/perforation geometry), not branding, color
  separations, or print-ready artwork layout. That's Inkscape's job.
- **3D visualization/rendering for client presentation.** That's Blender's
  job. PaperFold's 3D fold-preview is for structural validation, not
  photoreal mockups.
- **Being a general parts library.** Unlike Gears/Fasteners, there is no
  open, redistributable FEFCO/ECMA geometry data file to import; the
  codes are a published *numbering and convention standard*, not
  licensed CAD data. Every style generator here is an original
  implementation of the published proportions, written from first
  principles (see Copyright/IP note below).

## Architecture

Two layers, kept separate on purpose:

1. **Geometry core** (`paperfold/core/`): pure Python, no FreeCAD GUI
   dependency. Implements the actual panel/flap/crease math per box
   style: given L/W/H, board thickness, and flute/board-grade
   compensation, return a flat-pattern description (list of panels,
   fold lines, cut lines, glue tabs, with their own geometry).
   This should be testable and importable standalone (unit tests should
   not require a running FreeCAD instance).

2. **Workbench layer** (`paperfold/gui/`): thin FreeCAD integration:
   - Task panel: box-style selector (dropdown of implemented FEFCO/ECMA
     codes), dimension fields (L/W/H, board thickness, board grade),
     live parameter editing.
   - Takes core-layer output and builds a FreeCAD Sketch (or TechDraw
     page) with correct line-style semantics: cut lines, crease
     (mountain/valley) lines, perforation lines, bleed/safe-area guides.
   - 3D fold-preview: fold the flat pattern in Part Design for structural
     sanity-checking before export.
   - Export: DXF and SVG, matching what die-cutting tables and print
     production actually consume.

Rationale for the split: the geometry math has real value independent of
FreeCAD (could be reused in a CLI tool, a web tool, etc. later); the GUI
layer should stay replaceable/thin.

## Standards being implemented (the actual "spec" to work from)

- **FEFCO code**: corrugated board style catalogue (~200 styles, 4-digit
  codes e.g. 0201, 0427). Public PDF from FEFCO. Defines panel naming,
  standardized cut/crease/perforation line notation, and proportional
  relationships between the box's internal dimensions and each panel.
- **ECMA code**: folding carton style catalogue from the European Carton
  Makers Association. Public PDF. Uses A (long base dimension), B (short
  base dimension), H (height) convention; styles grouped by closure type.

Reference books (Roth & Wybenga's *Packaging Designer's Book of
Patterns*, etc.) are useful for **learning** panel logic but are
copyrighted; do not transcribe, trace, or algorithmically reproduce
plates from these books. Implementations must be derived from the FEFCO/
ECMA public specs and first-principles geometry, the same way Boxes.py's
generators were written from joinery first-principles rather than copied
from a commercial pattern book.

## Build order (suggested milestones)

1. Core geometry module: single style first, **FEFCO 0201** (RSC, the
   most common corrugated case), as the reference implementation that
   proves the panel/flap/glue-tab math and the line-type model.
   Standalone, unit-tested, no FreeCAD dependency yet.
2. Minimal FreeCAD integration: hardcoded style, dimension inputs via
   Python console or a bare macro, Sketch output. Prove the FreeCAD
   object model works before building UI polish.
3. Second style, **ECMA reverse tuck-top carton**, to prove the
   architecture generalizes across FEFCO and ECMA conventions, not just
   within one.
4. Task panel UI, style dropdown, live parameter editing.
5. DXF/SVG export.
6. 3D fold-preview in Part Design.
7. Addon Manager packaging (package.xml, icons, submission to the
   FreeCAD addon catalog), only once the above is stable and you intend
   this to be publicly distributed/discoverable.

Do not front-load workbench GUI scaffolding before step 1 is solid:
the geometry core is where the actual value lives; the GUI is
comparatively mechanical once the math is right.

## Naming / conventions

- Workbench name: **PaperFold**.
- Python package: `freecad.paperfold` (namespace-package convention, per
  FreeCAD's current addon template, not the deprecated
  `workbench_starterkit` cookiecutter).
- Style generator modules named by code, not nickname:
  `styles/fefco_0201.py`, `styles/ecma_reverse_tuck.py`, etc. Keep the
  standard's own naming as the source of truth, since that's what a user
  or future contributor will search for.
- Each style module should expose a consistent interface (e.g. a
  `generate(length, width, height, board_thickness, **kwargs)` function
  returning a common `FlatPattern` data structure) so new styles are
  additive, not bespoke.

## Open questions to resolve early

- Exact `FlatPattern` data structure (panels + line-typed edges +
  metadata): get this right before writing a second style generator,
  since every downstream consumer (Sketch builder, DXF exporter, fold
  preview) depends on it.
- Board-thickness / flute-profile compensation formulas: confirm against
  the FEFCO PDF's own guidance rather than assuming a fixed offset;
  corrugated flute types (A/B/C/E flute) have different thickness
  conventions.
- Whether crease lines need to carry a mountain/valley direction
  attribute now or can be inferred later from fold-preview logic.

## Status

- 2026-11-28: milestone 1 done. `freecad/paperfold/core/` (pure Python):
  `FlatPattern` data model (panels, cut/crease/perforation edges, creases
  carry valley/mountain + angle + joined panels, edge roles map to FEFCO
  CL/SC/CI/CO/PL, drawn viewed from inside as FEFCO does) and
  `styles/fefco_0201.py`. Defaults: allowances T/T/2T (two converter
  tables agree), joint gap 3 mm and flap gap rules from PMMI B155-TR2.1;
  slot width, glue flap width and tab taper are unconfirmed parameters
  (see README). Quick SVG preview in `core/svg.py`. 29 pytest tests pass.
  Next: milestone 2 (FreeCAD Sketch output).
- 2026-11-28: milestones 2 and 3 done.
  M3: `core/styles/ecma_a20_20_03_01.py`, ECMA A20.20.03.01 reverse tuck
  end (former code A2120), verified against the official ECMA Code PDF
  (rev. Sept 2009, "ECMA Codes EN 2022" on ecma.org; local copy in
  `.refs/`, gitignored, ECMA asserts copyright so it is not committed).
  Confirmed there: A x B x H crease centre to crease centre (p. 6), A
  parallel to the lid hinge, H between the side flap creases (p. 7), drawn
  printed side up, i.e. outside (p. 8), panels numbered from the glue seam,
  3rd/4th digit pairs = panel carrying the bottom/top tuck (p. 17), layout
  topology (p. 25). So this pattern has `viewed_from="outside"` and all
  inward folds are MOUNTAIN. Clearances (T), lid depth (B - T) and lid
  crease offset (T) are first-principles geometry; tuck length, corner
  radius, dust flap length/taper, glue flap width/taper and joint gap are
  unconfirmed parameters (README table). `FlatPattern` extended
  additively: `Edge.center`/`clockwise` make an edge a circular arc,
  `Edge.ecma_code()` (CL/FL/PL), `FlatPattern.outline_area()` (exact, with
  arcs), `cut_loop_edges()`; panel polygons sample arcs. SVG preview draws
  arcs. 0201 untouched, its 29 tests unchanged.
  M2: `freecad/paperfold/fc/` (App level, runs in FreeCADCmd; the task
  panel will go in `gui/`). `make_box(style, L, W, H, T, **kw)` builds one
  `App::Part` with one Sketch per line class (Cut, CreaseInward,
  CreaseOutward, Perforation) because Sketcher has no per-edge line type;
  each sketch keeps `EdgeIndex` back to the pattern, the Part keeps
  `PatternJSON`. Bare macro `macros/PaperFold_MakeBox.FCMacro` appends the
  checkout to `freecad.__path__` (FreeCAD's `freecad` is a regular package
  whose `__path__` FreeCAD extends for installed Mods). Verified:
  `tests/freecad_headless_check.py` (geometry counts per class match the
  pattern, sketches solve, cut sketch is one closed wire whose face area
  equals `outline_area()`, save + reopen) and
  `tests/freecad_gui_screenshot.py` (runs the macro in the GUI, checks
  DrawStyle/colour, saves PNGs). 61 pytest tests pass.
  Gotchas: Qt offscreen has no GL context in the flatpak ("No valid GL
  context found!", saveImage hangs); use `xvfb-run -a` with
  `--env=QT_QPA_PLATFORM=xcb` instead. `SendMsgToActiveView("ViewFit")`
  is unknown in 1.1.4, use `view.fitAll()`, after a few `updateGui()`
  calls (one run saved a blank image without them).
  Next: milestone 4 (task panel). Open: slit lock / tongue features for
  the tuck, grain direction (ECMA shows MD/CD), whether crease sketches
  should also split by fold angle once non-90 degree styles exist.
- 2026-11-28: milestones 4 and 5 done.
  M4: workbench (`freecad/paperfold/init_gui.py`, found by FreeCAD's
  `freecad.*` init_gui scan; verified loading from a `Mod/PaperFold` link
  with a throwaway `FREECAD_USER_DATA`), commands New box / Edit box /
  Export dieline (`gui/commands.py`), task panel (`gui/task_panel.py`).
  Fields come from a declared schema per style (`core/params.py`,
  `SCHEMA` in each style module, `SCHEMAS`/`get_schema` in the registry):
  labels, tooltips, auto rules, unconfirmed flags, `main=True` for the
  ECMA dimensions mode. `tests/test_params.py` checks each schema against
  `inspect.signature(generate)`. Generators now also report
  `metadata["params"]` (every kwarg resolved), which the panel and the Box
  show for auto fields. `FlatPattern.from_dict()` added.
  Parametric object (`fc/feature.py`): `Part::FeaturePython` Box (shape =
  blank face) + four `Sketcher::SketchObjectPython` children, one per line
  class, created once at creation (never during recompute; all four even
  if empty, since a style switch can change which classes exist). Each
  child links to the Box and rebuilds its own geometry in execute(), then
  returns False so Sketcher's own execute still solves and builds the
  Shape (verified: without it the Shape is invalid). The Box claims them
  via the view provider, not a Group (that would be a dependency cycle).
  Child Placement bound by expression to the Box's. Shapes built at the
  origin, so Mortise's placement-in-execute gotcha does not apply.
  Gotchas found: (1) `InList` lists an object once per reference (link +
  expression), dedupe. (2) Adding/removing dynamic properties inside an
  undo transaction does not roll back cleanly, so the Box carries the
  union of every style's option properties and only hides the unused ones.
  (3) Never reset values in onChanged(Style): undo restores Style, lands
  in onChanged, and a reset clobbers what undo just restored; use
  `set_style()` / `write_kwargs()`. (4) PySide6 enums are not ints
  (`getStandardButtons` needs `.value`). (5) Box face at 30 % transparency
  greyed the crease colours; 60 % via `ShapeAppearance` keeps them.
  The panel validates by running the generator first and only pushes valid
  values (150 ms debounce); Cancel restores a snapshot (edit) or removes
  the Box (new) and aborts the transaction.
  M5: `core/export.py`, pure Python. DXF R12 ASCII (LTYPE + LAYER tables,
  LINE + true ARC, `$INSUNITS` 4) and SVG (mm, Inkscape layers, cut loops
  as one closed path). Layers CUT / CREASE_VALLEY / CREASE_MOUNTAIN /
  PERF, configurable (`layers=` map or `"simple"` preset). Research: no
  layer naming standard; CFF2/DDES use numbered line types (Kodak docs,
  fetched via search results only, the site's TLS cert failed to verify),
  shops remap per table. Valley/mountain relative to the drawn face
  (stated in the files); `face=` mirrors. Verified: ezdxf 1.4.5 audit
  clean (in gitignored `.venv`), FreeCAD 1.1.4 importDXF reads it back
  (57 entities, 4 arcs, layers kept, same length), Inkscape renders both.
  Tests: 89 pytest (85 + 1 skipped without ezdxf),
  `tests/freecad_feature_check.py` (PAPERFOLD-FEATURE-OK),
  `tests/freecad_gui_taskpanel.py` (PAPERFOLD-TASKPANEL-OK, screenshots
  `renders/panel_*.png`), old checks still pass. `tests/run_freecad.sh`
  wraps runs in the memory cap.
  Open: which face die makers want the file drawn from (not checked;
  ask a converter before changing the `face` default);
  whether to add CFF2 export (numbered line types) since that is what die
  shops actually exchange; the Box label keeps its first style's code
  after a style switch; QDoubleSpinBox used instead of
  Gui::QuantitySpinBox (mm only, no imperial display or expressions in the
  panel; the properties themselves take expressions).
  Next: milestone 6 (3D fold preview); the Box's face and the creases'
  `panels`/`angle` are the inputs.
- 2026-11-28: milestone 6 done (3D fold preview, structural check).
  Core `core/fold.py` (pure Python): crease graph -> BFS spanning tree
  from a base panel (first wall); loop creases are checked for agreement
  once folded (`conflicts` issue), unknown/unreached panels reported. Each
  crease turns its child by fraction x angle about the crease line; valley
  lifts towards the drawn face, mountain away, so FEFCO (inside, valleys)
  and ECMA (outside, mountains) both fold inward. `Rigid` transforms,
  composed down the tree. Thickness: creases hinge the mid-planes (what
  both dimension conventions assume); slabs offset by `layer x T` towards
  the outside at the folded state (FEFCO inner flaps -1/2, outer +1/2 from
  the 2T depth allowance; joint tab -1 inside / +1 outside; rest 0;
  `metadata["fold_layer"]` overrides). Stages: body, joint, minor, tuck,
  major, equal shares of the fraction (`fold_stage` overrides,
  `sequential=False` folds all at once). `check()` at fraction 1:
  interference between slabs not joined by a crease (convex prism
  clipping, non-convex panels ear-clipped; agrees with OCCT), inside
  dimensions, joint gap/overlap, facing flap gaps, tuck landing and dust
  flap clearance; `format_report()`.
  FreeCAD: `fc/preview.py` FoldPreview (`Part::FeaturePython`, Box link,
  Fraction 0..1 constraint, Sequential, BasePanel, Check; Report,
  InterferenceVolume, Interferences read only). Compound of one solid per
  panel, transforms baked (`transformShape(m, True)` on a copy, and
  `baked()`), Placement bound by expression to the Box. OCCT `common`
  check runs in execute only at Fraction 1. Created by
  `make_fold_preview()` / the "Fold preview" command, never in recompute.
  `gui/fold_panel.py` slider (0..100, 30 ms debounce), Sequential box,
  report; Cancel restores (or removes a new preview and re-shows the
  Box and sketches the command hid). View provider colours faces by panel
  kind (ShapeAppearance per face). `remove_box` and Box onDelete remove
  previews.
  Measured: 0201 300x200x150 T4: inside 300 x 150 x 200 exact, joint gap
  3.00 / overlap 29.00, outer flaps meet (gap = flap_gap), interference
  only joint tab vs width_2 inner flaps, 60.0 mm^3 each (hand-checked
  integral in test; outside tab: none). ECMA 60x30x120 inside T0.5:
  inside 60 x 120 x 30 exact (crease mode: one caliper less, correct for
  mid-plane dims), tucks land inside panels 3/1 against the wall, dust
  flaps 0.25 inside the tucks, joint gap 0.5; interference glue flap vs
  bottom tuck 1.2 mm^3 (4.7 at 300x200x150), glue flap vs panel 4 top
  dust flap 0.008 mm^3.
  Generator bugs found and fixed (with tests): (1) 0201
  `joint_side="outside"` made the joint crease a MOUNTAIN, which folds
  the tab away from the case; an outside tab still turns inward (valley,
  CI). `test_export` now builds its mixed valley/mountain pattern by hand.
  (2) ECMA dust flaps had relief T at both hinge ends, leaving T/2 where
  the docstring's own rationale needs T for the tuck; new
  `dust_flap_tuck_clearance` (auto clearance + T) on the tuck side (top:
  towards panel 3, bottom: towards panel 1 / the seam), hinge now B - 3T,
  cut count 45 -> 46 (panel 4 bottom dust flap steps back from the seam).
  Tests: 128 pytest (+1 skipped without ezdxf), `freecad_fold_check.py`
  (PAPERFOLD-FOLD-OK), `freecad_gui_fold.py` (PAPERFOLD-GUIFOLD-OK,
  `renders/fold_{0201,ecma}_{000,050,100}.png`, looked at), older FreeCAD
  checks still pass.
  Open: the ECMA glue flap/bottom tuck overlap (fix would be a tuck side
  clearance of 2T on the seam side, or a glue flap cut back at its ends;
  not done, it is a design choice); 0201 inside tab vs inner flaps is
  inherent to a full-depth inside tab (real board crushes); panel solids
  use the sampled arc polygons, not true arcs; the closed box lies on its
  base wall (no "upright" option); intermediate fractions are not checked
  for interference (the tuck sweeps through its wall as the lid closes,
  as it does in real life with flex); crease allowances are modelled only
  through the mid-plane hinge and layer offsets, not board crush/bulge.
  Next: milestone 7 (Addon Manager packaging).
- 2026-11-28: decisions (taken by the agent on David's request for
  suggestions, so recorded as the agent's, not David's): (1) export face
  default stays each standard's own convention (FEFCO inside, ECMA
  printed side), with the `face` option to mirror; (2) add CFF2 export;
  (3) ECMA tuck clearance on the glue seam side becomes 2T by default
  (removes the glue flap / tuck overlap the fold check found); (4) the
  FEFCO 0201 inside glue tab stays as is (overlap inherent, board
  crushes), and the fold check classifies it as expected, not an error.
  Done for (3) and (4): `tuck_seam_clearance` (auto tuck side clearance +
  T, seam side = x0 on the top lid, x3 on the bottom lid);
  `fold.expected_pairs()` (inside glue tab vs flaps whose parent is the
  joint's target panel, plus `metadata["expected_overlaps"]`),
  `split_interferences()`, `rep["ok"]`, report lines `INTERFERENCE` /
  `expected overlap` / `check: OK|PROBLEMS`. FoldPreview: new
  `ExpectedVolume`, `CheckOK` (added on restore for old documents),
  `InterferenceVolume` now unexpected only. Measured: ECMA 60x30x120 T0.5,
  300x200x150 T4, 100x40x150 T0.6: no unexpected interference; only the
  glue flap end under panel 4's top dust flap (expected). 0201 inside tab
  60 mm^3 x2 expected. 134 pytest, PAPERFOLD-FOLD-OK, -FEATURE-OK, -FC-OK.
- 2026-11-28: CFF2 export (decision 2). `export.to_cff2()` /
  `read_cff2()` (test reader, translation-only calls), `.cf2`/`.cff2` in
  `export()`, CLI and the Export dieline command (filter "CFF2 die file").
  Spec: "Common File Format Revision 2. (cff2)" PDF (1998) from
  github.com/bikinon/CF2DXF (GPL converter; copy in `.refs/cff2/`,
  gitignored). Arc dir sign (1 ccw, -1 cw) is only "+/-1" in the spec;
  confirmed by Esko's ArtiosCAD GNC driver guide (CFF2 example), CF2DXF's
  reader source and Aspose.CAD's renderer. Creases are all type 2 (no fold
  direction in CFF2), aux 0, pointage 2, no bridges, geometry in MAIN
  (option `subroutine=True`). Independent read-back:
  `tests/cff2_readback_aspose.py` with aspose-cad 26.11 in `.venv-cff2`
  (uv, Python 3.13; aspose-cad has no 3.14 wheel; needs
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` or .NET aborts on missing ICU).
  Aspose's CF2Image exposes CF2Line fields but arcs only via an
  obfuscated class, so arcs are checked through its DXF export (polylines,
  colour by line type: cut 24, crease 253, watermark 7) after fitting the
  page scale; negative control with flipped arc dirs fails as it should.
  Compiling and running the CF2DXF Java converter as a second reader was
  refused by the session's permission classifier, so it was not run.
  143 pytest, PAPERFOLD-CFF2-ASPOSE-OK, PAPERFOLD-TASKPANEL-OK (exports
  .cf2 through the dialog filter).
- 2026-11-28: five more styles (piece 3 of the agent's task list).
  FEFCO code PDF: fefco.org FEFCO_Codes_of_Designs.pdf (11th ed., 2007;
  copy `.refs/fefco/`, gitignored; pages rendered and looked at: 0200 and
  0201 p. 26, 0203 p. 27, 0310/0320 pp. 35 to 36, 0427 p. 44). ECMA
  A20.20.01.01 confirmed on p. 24 (both tucks on panel 1, dust flap slants
  towards panel 3; former code A2320 from the conversion table). 0320
  chosen over 0310 (clearest: two 0200 blanks).
  Code: `styles/_slotted.py` (0201 body/outline factored out; 0201
  `to_dict()` identical to a snapshot for five cases), `fefco_0200.py`
  (height allowance T), `fefco_0203.py` (second outer flap fold_layer 1.5 /
  stage major_over; inner flaps stack when 2F > Lp - T), `fefco_0320.py`
  (two blanks, lid prefixed `lid_`, `metadata["pieces"]` with a placement
  matrix; lid inside = body outside + `lid_clearance`, lid tab outside by
  default), `fefco_0427.py` (end wall layer stack outer/ear/inner/lid flap
  = 0/-1/-2/-3 T, 2T rim, slots as interior cut loops touching the crease,
  which is split in two; allowances 5T/T/T), `ecma_a20_20_01_01.py`
  (`ecma_a20_20_03_01._build(straight=True)`).
  Fold core: multi-piece trees (`places`, stage `assemble`,
  `Rigid.from_matrix/scaled`), per-pattern stage order
  (`metadata["stages"]`), stages minor_under/major_over, inside size uses
  a lid on the far side and the walls' edge for an open end,
  `inside_measure: False` (0427 rims), expected overlap also for an inside
  tab under its own panel's inner flaps (found: 0201 with
  `joint_panel="width"`, 102 mm^3 x2, was unexpected before).
  `FlatPattern.blank_area()` (all blanks, slots off); FreeCAD
  `blank_face()` nests loops and makes a compound for several blanks.
  Verified: 207 pytest (+ negative controls: wrong layers in 0427, inside
  lid tab without clearance in 0320); `tests/freecad_styles_check.py`
  PAPERFOLD-STYLES-OK (all 7: Box face = blank_area, edges in sketches,
  solids valid at 0/0.5/1, OCCT = core pair by pair, CheckOK, a Box
  switched through every style); `tests/freecad_gui_styles.py`
  PAPERFOLD-GUISTYLES-OK, images `renders/styles/fold_*` looked at, SVGs
  looked at against the FEFCO/ECMA drawings.
  Open: 0427 tuck drawn by FEFCO with a near semicircular end, ours is a
  rounded rectangle (radius parameter); 0203 inner flap stacking reduces
  inside height (could instead shorten inner flaps); no ECMA tray yet
  (B40.20.00.00 glued four corner tray is on ECMA p. 41).
- 2026-11-28: milestone 7 prep (NOT submitted). `package.xml` per the
  Addon Academy manifest page (github.com/FreeCAD/Addon-Academy,
  Source/Topics/Structuring/Manifest; wiki Package_Metadata is behind an
  Anubis bot wall, not read; fetching around it was refused by the
  session's permission classifier and not attempted further). Required:
  name, version, date, description, maintainer, license, icon, content;
  workbench needs classname + icon (icon relative to the content folder,
  here subdirectory `./`). Index submission: issue "Addon - Addition" on
  github.com/FreeCAD/Addons; Qualities page: public, 30+ days old,
  maintained, user tested, release branch, manifest accurate. Icons
  already existed (5 SVGs). Checks: `tests/test_package_xml.py` (8 tests),
  `tests/freecad_package_check.py` (FreeCAD 1.1.4's own
  `addonmanager_metadata.MetadataReader`, found at
  /app/freecad/Mod/AddonManager in the flatpak; 1.1.4 has no
  get_icon_from_metadata) PAPERFOLD-PACKAGE-OK. README screenshots in
  `docs/images/` (task panel, fold preview, 0427 blank and folding, 0320
  folding), regenerated from current code (gui fold test rerun:
  PAPERFOLD-GUIFOLD-OK).
- 2026-11-28: CI (`.github/workflows/test.yml`, not pushed, never run on
  GitHub). Jobs: pytest (setup-python 3.11, the AppImage's Python) and
  freecad (FreeCAD_1.1.4-Linux-x86_64-py311.AppImage, sha256 -c against
  the release's SHA256 file, `--appimage-extract`, squashfs-root cached by
  version with actions/cache@v6; headless scripts grepped for markers; GUI
  scripts on xvfb-run with QT_QPA_PLATFORM=xcb, markers from their logs;
  renders uploaded). Action versions per the coordinator's note: checkout
  v7, setup-python v7, cache v6 (v4/v5 run on deprecated Node 20);
  upload-artifact v7 (node24, checked in its action.yml). Mirrored
  locally: AppImage extracted under `.refs/appimage/` (gitignored), the
  workflow's two step scripts extracted from the YAML and run with bash
  against a `squashfs-root` symlink: 5 headless + 4 GUI markers OK; pytest
  215 passed on a uv Python 3.11 venv. `.gitignore` now `.venv*/` and
  `squashfs-root`.
- 2026-11-28: grain direction (piece 6, partly). ECMA p. 6 has only the
  MD/CD fibre direction symbol, no rule, so `grain` on both ECMA tuck
  styles defaults to "unspecified" ("vertical" = along H, "horizontal").
  `metadata["grain"] = {"axis", "kind": "MD"}`; `export.grain_arrow()`
  (double-headed, on the first wall), DXF layer GRAIN (ACI 8) + 999 note,
  SVG layer GRAIN, CFF2 `L,p,46,3,...` (spec: type 46 dimensions, aux 3
  arrow heads both ends) + order line. Aspose reads the 46 line as a
  CF2Line but omits dimension lines from its DXF rendering (read-back
  script adjusted; now also covers 0200/0203/0320/0427/A20.20.01.01 and a
  grain file: PAPERFOLD-CFF2-ASPOSE-OK). 224 pytest; styles and feature
  checks still OK. Not done: grain in FreeCAD sketches, FEFCO flute
  direction (FD) on FEFCO styles, slit lock / tongue tuck options (no
  public source for their geometry was looked for or found; ECMA code
  30 "scissor lock" is a different closure).
- 2026-11-28: CI's first GitHub run (push of 3e3dc5f) green on the first
  try: run 46196340703, pytest 224 passed, all 5 headless and 4 GUI
  markers. ECMA B40.20.00.00 glued four-corner tray
  (`styles/ecma_b40_20_00_00.py`), checked on ECMA p. 41 (layout, 3D
  sketch with the flap edges inside the end walls), coding pp. 34 to 35
  (40 = glued tray with 4 single walls, 20 = glued corner, not webbed).
  Corner flaps are GLUE_TAB panels on the A walls, layer -1 inside the B
  walls; end walls T short of the side creases, flaps T short of the base
  crease (negative controls in the test: layer 0, clearance 0 each give
  the interference they should). `pattern.ring_edges()` added (ring of
  (point, tag) to cut edges). GUI styles render turns ECMA B trays over
  and uses 200 x 150 x 50. pytest 238, PAPERFOLD-STYLES-OK (8 styles),
  `renders/styles/fold_B40200000_*.png` looked at.
- 2026-11-28: crash-lock bottoms: FEFCO 0711 (p. 61) and ECMA
  A60.20.00.03 (p. 29; 60 = automatic 2P glued closure, 03 = top tuck on
  panel 3), shared `styles/_crashlock.py`. Mechanism worked out from first
  principles: the four hinges at the corner (two flap creases, wall
  corner, diagonal) meet in one point, a spherical four-bar with one
  degree of freedom; diagonal flat (angle 0) when erected; in the
  knocked-down tube the glue area turns back over the L flap's outer face
  and the B flap, folded in against its panel, is glued to it, which puts
  B flaps on the inner layer, L flaps outer. L flaps interweave at the
  notches: overlap listed in `metadata["expected_overlaps"]` (large, tens
  of cm^3 at 300 x 200 x 150; honest, the slab model cannot do over/under).
  0711 = 0201 builder (joint_panel width, bottom None) with the open bottom
  cut swapped for the crash outline. A60 = reverse tuck pattern with its
  bottom closure reflected to the top and the crash bottom added.
  `pattern.path_edges()` (open polyline to cuts). FEFCO's diagonal is a
  short-dash line (closest symbol PL), modelled as a crease (noted in
  README). Tests `test_crashlock.py` (diagonal through the corner, layers,
  negative control: B flap on the L layer hits the glue area), 259 pytest,
  PAPERFOLD-STYLES-OK (10 styles, OCCT matches core), GUI renders
  `renders/styles/fold_{0711,A60200003}_*.png` looked at, SVGs compared
  with the PDF pages. Not modelled: the notch chamfers and lead-in slant
  both drawings show (cosmetic), the knocked-down state.
- 2026-11-28: FEFCO 0409 and 0410 wrap-arounds (p. 41, both looked at
  zoomed; 0410 is the M/A one without front panel end flaps), shared
  `styles/_wrap.py`. Layer stack from the 3D sketches (rear flap folded
  in before the base's end flap rises; lid flaps outside) plus first
  principles; front flap is a GLUE_TAB outside the front panel, so
  `joint_report` gives its gap (T) and overlap. End walls are PANELs with
  `inside_measure: False`, so the nominal inside length is between the
  inner end flaps (allowance 3T). 0409's inner flaps are capped at
  (B - 2T)/2 so front and rear ones cannot meet (FEFCO draws all flaps H
  wide; with 2H > B they would). Tests `test_fefco_wrap.py` (4 sizes each,
  negative controls), 280 pytest, PAPERFOLD-STYLES-OK (12 styles), GUI
  renders looked at. Priority note: 0421/0426/0215/0216 not done yet;
  pieces 3 to 6 of the task list come first.
- 2026-11-28: piece 3 (grain / flute direction). FEFCO p. 5 has the FD
  symbol, p. 6 only says sheet sizes are quoted along the glue lines
  first; no style rule, so `flute_direction` defaults to "unspecified"
  like ECMA `grain`. `core/grain.py`: `grain_meta`, `with_flute` (wraps a
  FEFCO generator, adds the keyword to its `__signature__`, so
  `check_schema` sees it) and `with_flute_param` (idempotent; 0200/0711
  copy 0201's params). Applied to all eight FEFCO modules. FreeCAD:
  `sketch.GRAIN`, `fill_grain_sketch`; the Box gets a fifth child
  (LineSketch with LineClass "Grain"), `line_sketches()` still returns the
  four die classes (tests count edges with it), new `grain_sketch()` and
  `child_sketches()` used by the view provider (claims 5), onDelete,
  remove_box and the fold command's hide list. Old documents: no grain
  sketch, nothing breaks. Checks: 291 pytest; styles check extended (FD
  vertical 5 lines, cleared when unspecified, MD after switching to the
  ECMA style, static make_box); all 5 headless and 4 GUI markers OK
  (taskpanel test now expects 6 new objects and 5 claimed children);
  GUI image of a 0201 with the grey FD arrow looked at.
- 2026-11-28: piece 4 (0427 tuck). Rereading p. 44 zoomed: the lid's end
  creases continue across the tuck column as dashed lines, and the column
  runs past them with a rounded outline; that is a tuck with an ear at
  each end (hinged on the end crease), not a tuck with semicircular
  corners. Implemented `tuck_ears` (default "yes"), `tuck_ear_length`
  (default ear depth = tuck length - T, capped B - 2T), `tuck_ear_radius`
  (default the reach: quarter circle, exact arcs in the outline); ears
  start T below the lid crease; `fold_layer` -1 relative to their hinge,
  i.e. inside the lid side flaps. `tuck_ears="no"` keeps the old rounded
  tuck (counts 58/18 unchanged). Tests: 296 pytest (ear geometry, quarter
  circle area, negative control, options), PAPERFOLD-STYLES-OK, GUI render
  of the 0427 folding looked at.
- 2026-11-29: piece 5, sheet layout (step and repeat). `core/layout.py`:
  `nest()` on a lattice (x pitch, row pitch, stagger) spaced by scanline
  profiles of the real outline (`Profile`: extremes are linear between
  vertex coordinates because the outline's segments do not cross, so
  queries are exact; this made nesting ~56x faster than evaluating edges
  per probe: 0.94 s for 8 layouts); `head_to_tail` pair unit (blank + 180
  degree copy at the smallest pair bbox over 48 y shifts); rotations 0/90
  unless the blank has a grain/flute direction; `common_line` (gutter 0,
  union of collinear cut segments, knife length before/after); yield over
  sheet and over used area; `summary()`. FreeCAD: `fc/layout.py`
  `make_sheet_layout()` (sketch builder + grey Sheet sketch + read-only
  Count/YieldPercent/KnifeLength/Summary; snapshot, not parametric),
  command "Sheet layout..." with `gui/layout_panel.py` (live report, 200
  ms debounce), icon PaperFold_Sheet.svg. Tests: `test_layout.py` (no
  two copies overlap, by proper segment crossing and strict containment,
  for 5 styles x common line on/off; gutter kept; common line merge;
  grain keeps orientation; exports), 313 pytest;
  `freecad_layout_check.py` PAPERFOLD-LAYOUT-OK (cut sketch length =
  KnifeLength, sheet bbox, margins); `freecad_gui_layout.py`
  PAPERFOLD-GUILAYOUT-OK (drives the panel, accepts, renders); both added
  to the CI workflow lists (local change, not pushed). Measured: 0427
  200 x 150 x 60 T3 on 1600 x 1200: 6 blanks with or without pairs, used
  area yield 73.7 -> 80.4 %. Not done: true free-form nesting (mixed
  rotations beyond the pair, irregular placement), gutter as a true
  Euclidean distance (scanline along x / y only).
- 2026-11-29: piece 6, user guide. README: new intro (12 styles), "User
  guide" (install, make a box, check the fold, board direction, sheet
  layout, export), new images `docs/images/layout_panel.png`,
  `styles_new.png`, regenerated `sheet_layout.png`, `dieline_0427.png`
  and `fold_0427.png` (tuck ears), all README images re-quantised to 64
  colours (about 900 KB down to about 230 KB). "## Layout" renamed
  "Repository layout" (sheet layout is its own section). CI section:
  first run link, layout scripts; local CI mirror redone with the
  AppImage (`.refs/appimage`, workflow step scripts extracted with
  PyYAML): 6 headless + 5 GUI markers OK; pytest 313 on Python 3.11.
- 2026-11-29: left open from this round. Styles: FEFCO 0426 (p. 44:
  base B x L, double front wall with two lock tabs into the base, single
  rear wall carrying the lid, end walls with ears, rounded lid side flaps,
  rounded tuck; buildable by analogy with 0427, not started), 0421 (p. 43,
  double end walls with stepped lugs at the rim; lug geometry unclear),
  0215/0216 (pp. 29 to 30, snap-lock "1-2-3" bottom: notched L1 flap,
  tapered L2 flap whose tongue fits the notch, B flaps with a hook at the
  L1 corner; topology clear on a 500 dpi zoom, but how the hooks and
  tongue lock is not derivable from the generic drawing, and the planar
  slab model would need expected overlaps; 0215 also needs a tuck top on
  a slotted body). Crash lock: notch chamfers and lead-in slant not drawn.
  Layout: no free-form nesting, gutter not Euclidean.
- 2026-11-29: CI for the push of 09c1d16 green (runs 46200678362 and
  46200711181). FEFCO 0426 (`styles/fefco_0426.py`), read from p. 44 at
  500 dpi (crop `.refs/fefco/z0426-44.png`): double front wall (outer, 2T
  rim, inner with two lock tabs into slots at the front crease), single
  rear wall with the lid, end walls as wide as the base carrying an ear on
  each side crease, rounded lid side flaps (larger radius on the tuck
  side), rounded tuck. Front ears sandwiched (layer -1 between outer 0 and
  inner -2), rear ears -1 inside the rear wall; allowances L T, B 3T, H T;
  front column, rear wall and lid T short of the end creases, so the side
  flaps (layer 0) lie against the end walls; lid depth B - 3T; side flaps
  from 2T past the rear crease (clears the rear ears; at T the check finds
  the overlap). Deviations from the drawing: ears T short of the top
  (rim), tuck 2T short of the lid ends, slots not straddling the crease.
  Tests `test_fefco_0426.py` (4 sizes, sandwich, tabs through slots,
  negative controls: ear layers 0, lid flap +1, tuck +1, no slots).
  334 pytest, PAPERFOLD-STYLES-OK (13 styles), GUI render looked at.
  0421 (p. 43 at 1200 dpi, `z0421_lug-43.png`): the "lugs" are the outer
  end panel widened near its hinge (about 1.5 to 2T past the side creases
  for the lower half, then stepping back to inside the creases); taken
  literally it sits inside the walls' ends and the end crease runs on
  across it, so not settled; not built (README says what was read).
- 2026-11-29: crash-lock cut details (`_crashlock.py`), read from FEFCO
  p. 61 at 800 dpi and ECMA p. 29 at 900 dpi: corner nick (diagonal
  starts as a cut, glue corner cut square to it), 45 degree notch chamfer
  on the glue side, lead-in slant on the main side, L flap side taper
  (ECMA only). Per-standard defaults via `resolve(profile=...)`
  ("fefco"/"ecma", `PROFILES`), schema `fefco_0711.crash_params(profile)`
  (A60 uses "ecma"). Plain outline = nick at clearance, rest 0 (test
  checks the old polygons come back). 345 pytest, PAPERFOLD-STYLES-OK,
  renders of both bottoms compared with the zoomed drawings.
- 2026-11-29: specification sheet. Checked first: FreeCADCmd 1.1.4 can
  compute a TechDraw page and `writeDXFPage`, but has no SVG page writer,
  and `TechDrawGui` (PDF) will not import headless. So `core/spec.py`:
  `layout()` (primitives in sheet mm) + `to_svg()` + `to_pdf()` (own PDF
  1.4 writer, Helvetica, Flate; `qpdf --check` clean); A3 to A0, auto =
  A3 at the largest standard scale (A4 dropped: the band does not fit);
  chain dims at main creases (>= 0.2 of the blank), overall size, legend
  of used line types, grain arrow, notes incl. unconfirmed params, title
  block (style, box dims, board/caliper, blank size/area, rule lengths,
  customer/job/drawing no, scale, sheet, date). `fc/spec.py`
  `write_spec_sheet()`, command "Specification sheet..." with icon
  PaperFold_Spec.svg. Tests `test_spec.py` (11; dims equal crease
  positions and sum to the blank, xref offsets, escaping, ASCII);
  PAPERFOLD-STYLES-OK writes spec PDF/SVG headless; PAPERFOLD-TASKPANEL-OK
  drives the command. Sheets of 0426 and ECMA RTE rendered and looked at.
- 2026-11-29: `paperfold` CLI (`freecad/paperfold/cli.py`, argparse, pure
  Python): styles, schema, info, export (.dxf/.svg/.cf2, --face,
  --layers), spec (.pdf/.svg, title block fields), check (exit 1 on
  PROBLEMS), layout (--sheet WxH, --gutter, --margin, --common-line,
  --no-pairs, -o); `-p name=value` typed by the schema; `--json`; errors
  exit 2 with "paperfold: ...". pyproject: build-system setuptools,
  `[project.scripts] paperfold = "freecad.paperfold.cli:main"`, namespace
  package find (`freecad.paperfold*`), icons as package data. Verified:
  non-editable `uv pip install` into a fresh 3.11 venv, `paperfold`
  runs, `freecad/` has no `__init__.py`, icons present. Tests
  `test_cli.py` (16, incl. the 0320 negative control for exit 1).
- 2026-11-29: FEFCO 0301 (`styles/fefco_0301.py`, p. 33 at 500 dpi):
  two B40-type trays mirrored to the inside view (`as_viewed_from`), body
  flaps on the end walls inside the side walls, lid flaps on the long
  walls inside the lid end walls, lid blank turned 90 degrees; `pieces`
  place = half turn about x onto the body (lid base on the wall tops).
  Lid inside B + 2T + cl, L + 4T + cl (its flaps sit between its end walls
  and the body's). Flap reach default = wall height (as drawn), capped.
  Verified by measuring folded slabs: lid walls and lid flaps T/2 off the
  body faces (cl = T), base on the wall tops. Tests `test_fefco_0301.py`
  (4 sizes, placement, negative controls on both flap layers). 385
  pytest, PAPERFOLD-STYLES-OK (14 styles), GUI render looked at.
- 2026-11-29: left open from this round. FEFCO 0421 (lugs unsettled, see
  above). 0601 (p. 57 at 500/600 dpi): body lid B+ / rear H+ / base B+ /
  front H+ / short front flap, side flaps on the three middle panels
  stitched to two separate end pieces B x H, each with a crease about
  0.3 H from one edge; whether the body flaps lie outside or inside the
  end pieces and which way the end pieces' strips fold is not readable
  from the generic 3D sketch (near and far ends suggest different
  things), so not built. 0215/0216: one web search (2026-11-29) found
  vendor configurators and commercial template generators only, vendors
  even disagree on the base type (crash-lock vs auto-lock); no source
  explains the snap-lock geometry, so still open. Not attempted: ECMA
  sleeve / hanging tab carton. Full local run before handing over: 372+
  pytest (385 now), all 6 headless and 5 GUI markers OK (GUI styles over
  all 14 styles).
- 2026-11-29: CI for the push of cfd7565 failed (run 46215197604): an
  f-string in `spec.to_svg` had a backslash inside its expression, legal
  in 3.12+ but a SyntaxError on CI's Python 3.11 (local suite runs 3.14).
  Fixed and pushed (CI-only commit), run 46215320848 green. Check with
  `.venv-py311/bin/python -m pytest` before pushing.
- 2026-11-29: spec sheet text beyond ASCII. PDF: text goes through
  `spec._winansi()` (code page 1252 = WinAnsiEncoding, PDF 32000 Annex D;
  outside it NFKD strips accents, else "?"; C0/C1 controls -> space) and
  `_esc_pdf()` writes bytes > 126 as octal escapes, so the file stays
  7-bit. No Differences array needed: WinAnsiEncoding already has all of
  Latin-1 plus the euro, and the standard 14 Helvetica has those glyphs.
  Widths: `core/_helvetica.py`, generated by `tools/gen_helvetica_widths.py`
  from the Adobe Core 14 AFMs (Debian python-matplotlib-data; licence
  permits any use if the notice is kept; only WX widths kept, keys as
  ASCII escapes so the no-dashes test passes; fontTools' AGL lacks the
  superior digits, mapped by hand). The old approximate width table and
  bold factor are gone. SVG: UTF-8 with an XML declaration,
  `xml:space="preserve"` (rsvg collapsed the title block's double
  spaces). "m2" is now "m²". Tests: `pdftotext -enc UTF-8` reads back
  Nordic/German/French names exactly, `qpdf --check` passes; CI pytest job
  now apt installs poppler-utils and qpdf. Styles check writes a Swedish
  board name from FreeCAD (PAPERFOLD-STYLES-OK). PDF and SVG title blocks
  rendered (pdftoppm, rsvg-convert) and looked at. 391 pytest.
- 2026-11-29: Swedish translation of the workbench. Conventions checked
  in the Addon Academy guide (github.com/FreeCAD/Addon-Academy,
  Source/Guides/Code/Translations/index.md, read via gh api) and FreeCAD
  1.1.4 sources (gh api): `Translator.cpp` maps "Swedish" to `sv-SE` and
  loads `*_<code>.qm` from every language path; `Command.cpp`
  `PythonCommand::createAction` translates MenuText/ToolTip with the
  command name as context. Contexts: `PaperFold` (panels),
  `PaperFoldStyle` (schema texts, from the generated
  `gui/_schema_strings.py`, `tools/gen_schema_strings.py`, so core stays
  Qt free), `PaperFold_<Command>`, `Workbench`, `App::Property` (property
  descriptions in fc/feature, preview, layout; option properties still
  have empty descriptions). `gui/i18n.py` (translate, tr_style, install);
  init_gui installs the path before defining the workbench. Choice combos
  show translated text, keep the English value as item data (`_set`/`_get`
  use findData/currentData). Translated with `.format()` placeholders,
  never f-strings (lupdate would extract "{a}" literally; tested with a
  sample). Tools: no lupdate/lrelease on the host or in the FreeCAD
  flatpak; `org.kde.Sdk//6.11` has Qt 6.11 lupdate/lrelease (needs
  `--filesystem=<repo>` and `-extensions py` for directory scans);
  `tools/update_translations.sh`. 355 texts, all translated (Swedish
  formulas use decimal comma and ";" as list separator). pyproject ships
  the .qm. Found by the GUI test: long Swedish style names widened the
  task panel past FreeCAD's narrow fresh-config dock; fixed with
  `AdjustToMinimumContentsLengthWithIcon` on the style combo and
  `WrapLongRows` on both forms. Tests: `tests/test_i18n.py` (5: schema
  file current, template = literals found by ast, translation complete,
  placeholders and filter patterns kept, every translation present as
  UTF-16BE in the .qm); `tests/run_gui_i18n.sh` +
  `tests/freecad_gui_i18n.py` with a throwaway `-u renders/i18n/user.cfg`
  (Language Swedish; asserts it runs on that file; os._exit so nothing is
  written back): FreeCAD menus "Arkiv", command texts "Ny låda", menu,
  panel labels, choice value "width" stored for "bredd", fold and layout
  panels; PAPERFOLD-I18N-OK on the flatpak and on the extracted 1.1.4
  AppImage (CI path, added to the GUI step). Screenshot looked at. Not
  translated: core reports (structural check, layout summary, generator
  error messages), FreeCAD's own Cancel/OK buttons (Qt's), file contents.
- 2026-11-29: ECMA sleeve and hanging-tab carton (piece 3). Codes from
  the ECMA PDF: group A closure table p. 18 ("01 without flaps", "21 tuck
  in flap closure system with extended back panel"), p. 17 (4th digit
  pair = panel carrying the extended back panel / tuck / last flap), option
  group X p. 88 (61/62 single/double walled extended panel with euroslot).
  `styles/ecma_a01_01_00_00.py` (p. 19: B, A, B, A from the left, glue flap
  on panel 1 at the right). `styles/ecma_a20_21_03_03.py` (p. 25 at 600
  dpi, crops `.refs/ecma/z_a2021_*.png`): A20.20.03.01 post-processed
  (panel 3's top cut becomes a 0 degree crease, also when lid_crease_offset
  0 merges it into a longer cut), tab panel (PANEL, inside_measure False),
  double wall `header_back` FLAP folded 180 degrees mountain. Found while
  probing: after a half turn `fold_layer` +1 means the carton's inside
  (the layer sign follows the flap's own normal), -1 put the folded half
  outside; crease-joined pairs are not interference checked, so the tab /
  tab-back position is tested by slab intervals, the lid clearance by a
  negative control (clearance 0 -> lid_top/header_back interference).
  `euro_slot_ring()` (slot with round ends + centre hole, exact arcs; area
  checked analytically). Euro slot dims unconfirmed (one web search: vendor
  pages only). fold.inside_dimensions: tube open at both ends now measured
  along its walls (was nan). 32 new texts translated to Swedish. Tests
  `test_ecma_sleeve_hanging.py` (11), 415 pytest, PAPERFOLD-STYLES-OK and
  PAPERFOLD-GUISTYLES-OK (16 styles), blank SVG and fold renders looked at
  against the drawings.
- 2026-11-29: FEFCO 0421 and 0601 (piece 4), settled by the FEFCO Code
  12th edition (2022, 145 pp., FEFCO's own vector drawings, found via web
  search as "2022-04-21_FEFCO Code_WEB_unprotected.pdf" on
  kindermann-wellpappen.de; copy only in the session scratchpad, not in
  the repo or .refs). 0421 p. 51 at 900 dpi: no lugs (the 11th-edition
  reading was wrong or the drawing changed), two lock tabs per end, plain
  lid; built as `fefco_0427._build(_variant="0421")` (0427 refactored into
  `_build` + `generate` with `__signature__`; `lock_tab_count` 1/2 added,
  0427 default 1 so its blanks are unchanged; tests all still pass).
  `styles/fefco_0421.py`. 0601 p. 82 (blank 600 dpi, 3D 900 dpi): body
  flaps outside the end pieces (frame with mitred corners in the 3D), end
  piece strips and the front strip fold in as ledges under the lid.
  `styles/fefco_0601.py`: three blanks, `pieces` with place matrices
  (proper rotations; end 1 local x -> -x), stages body, ends, assemble,
  end_flaps, ledge, lid; ledges `inside_measure` False and per-end
  `closure` so flap_gaps does not pair them. Fibrebox Association "Box
  Styles Basics" (IoPP pdf) read too: Bliss/rigid flaps "can be on the end
  pieces or the body or both", so it did not settle 0601 by itself. Tests
  `test_fefco_0421.py` (10), `test_fefco_0601.py` (6) with negative
  controls; 439 pytest; PAPERFOLD-STYLES-OK and -GUISTYLES-OK (18 styles);
  blanks and fold renders looked at against the 12th edition. Swedish
  texts added. 0215/0216: the 12th edition was not checked for them.
- 2026-11-29: spec sheet dimensions and A4 (piece 5). `_positions` now
  takes every straight crease (frac 0). `_chain_tiers()`: a label goes on
  the line if it fits its span (span > text + 4.5 mm), else on the lowest
  tier (3.4 mm steps) whose span is free (1.2 mm gap), with a grey leader;
  `_dim_chain` returns the top tier and the overall dimension is placed
  beyond it. Sheet sizing no longer uses a fixed 30 mm DIM_ROOM on all
  sides: `layout.rooms(n)` computes the room the top and left chains need
  at each candidate scale (tiers depend on scale), 8 mm right and below,
  blank centred in what is left. A4 added to SHEETS (auto still A3 and up:
  `AUTO_SHEETS`); notes go to a second page on A4 or whenever they do not
  fit the band (`Sheet.pages`, `_notes_page`, "Notes: see page 2." in the
  band or under the legend, "page 1 of 2" in the title block). PDF writer
  split into `_pdf_content` + multi-page objects (fonts shared, /Count n);
  SVG stacks pages in `<g id="pageN">` 10 mm apart. Tests: every straight
  crease's coordinate is in a chain and no two dimension labels overlap
  (all 18 styles, auto and A2), A4 two pages (qpdf, /Count 2, SVG height),
  CLI `--sheet A4`. Rendered and looked at: ECMA RTE A3 and A4 (both
  pages), 0711, 0427 (tiered 6 and 9 mm labels). 458 pytest (3.14 and
  3.11), PAPERFOLD-STYLES-OK, PAPERFOLD-TASKPANEL-OK.
- 2026-11-29: CI for the push of 4ca430c green on the first try (run
  46219503823: pytest 458 with poppler-utils/qpdf, all headless and GUI
  markers including the Swedish GUI test; freecad job 3 min 50 s, so no
  split into quick/nightly was needed). FEFCO 12th edition audit (piece
  1): PDF now in `.refs/fefco12/` (gitignored), every implemented style
  page compared with the 11th edition. Findings and changes: width is W
  (FEFCO labels now "Width W"); 0200/0201/0203/0301 unchanged; 0320 and
  0711 drawn mirrored (same boxes, order kept); 0409 erection M/A, lid
  and front flap end creases outside the base's (`lid_end_offset` 2T);
  0410 front panel has the end flaps, the front flap none (reverse of
  the old reading); 0426 three lock tabs (was two; `lock_tab_count`,
  centres 0.21/0.5/0.79 L); 0427 two lock tabs per end (was one); 0711
  cut details (full-depth chamfer, lead-in 1.0 x 0.57 w, L flap taper
  0.09 DL, profile `fefco2022`). New `edition` choice ("2022" default,
  "2007") on 0409, 0410, 0426, 0427, 0711 (`params.FEFCO_EDITIONS`);
  "2007" reproduces the previous commit's blanks edge for edge (checked
  against a worktree of HEAD). Fix found by the styles check: auto int
  properties (LockTabCount) were written back as float. `tests/run_freecad.sh`
  now always passes a throwaway `-u/-s` config (renders/fccfg), so the
  real FreeCAD settings are never touched. `tools/ts_fill.py` fills
  unfinished .ts entries from a TSV. 469 pytest (3.14 and 3.11), all 5
  headless + taskpanel/styles/i18n GUI markers OK.
- 2026-11-29: FEFCO 0215 and 0216 (piece 2), settled by the 12th edition
  (pp. 22 to 23, vector, 330 dpi): no hooks; first L flap notched, second
  L flap tapers to a tongue (notch depth = tongue length, notch = tongue
  + 2T), W flaps full depth on the half towards L2, slanted on the other
  half. "1-2-3": W flaps outermost (+1), L1 (0), L2 innermost (-1), tongue
  under L1. Default L flap depth W/2 + tongue (0.625 W; drawn 0.63) puts
  L2's shoulders exactly on L1's notch bottom, so the tongue reaches one
  tongue length under L1; `_snaplock.lock_report()` measures it in plan
  (the slab model cannot dip the tongue, so no expected overlap is needed).
  `styles/_snaplock.py`, `fefco_0216.py` (0201 top; shared `build()`),
  `fefco_0215.py` (lid on L1, depth W + aW - T so the tuck lies against
  L2, dust flaps -0.5 and 1.5T clear of the tuck side, L2 bare). aH 2.5T.
  Tests `test_fefco_snaplock.py` (15, negative controls); 492 pytest (3.14
  and 3.11); PAPERFOLD-STYLES-OK and -GUISTYLES-OK (20 styles), blank and
  fold renders looked at against the drawing. 33 Swedish texts added.
- 2026-11-29: core messages translated (piece 3). `core/messages.py`:
  `Msg(str)` keeps template + args (pickle, JSON via `to_data`/`from_data`),
  `msg`, `word`, `error`, `out_of_range`, `render(m, translate,
  decimal_point, name)`. Every core `raise ValueError` now goes through it
  (test checks by AST; params.py excepted), `fold.format_report`, tree
  issues, expected-overlap reasons and `layout.summary` return Msg.
  `tools/gen_core_strings.py` -> `gui/_core_strings.py` (context
  PaperFoldCore; literals of msg/error/word plus report words read from
  every style's panels, plus PAPERFOLD_DECIMAL_POINT). GUI: `i18n.tr_core`
  (parameter identifiers named in errors shown as translated labels),
  `report_lines(preview)`; FoldPreview gains hidden `ReportData` (JSON,
  added on restore). Property editor: FreeCAD 1.1.4 translates property
  names and docs with context App::Property (checked in
  Gui/propertyeditor/PropertyItem.cpp: toolTip() and setPropertyName(),
  which splits CamelCase into words); `gen_schema_strings` now lists
  option tooltips, "Derive ... automatically: ..." docs and display names
  there, `tools/fill_property_texts.py` (run by update_translations.sh)
  fills them from the PaperFoldStyle translations. 926 Swedish texts.
  `tests/test_messages.py` (10); GUI i18n test extended (fold report,
  layout summary, a generator error, property texts): PAPERFOLD-I18N-OK;
  all other headless and GUI markers OK. 502 pytest (3.14 and 3.11).
  Known: a property shared by two styles (LockTabCount) gets one display
  name translation.
- 2026-11-29: 0421 tuck with cut corners (piece 4), from p. 51 at 660 dpi:
  tuck about 0.5 H deep, sides slanting in about 16 degrees from the hinge
  ends, filleted into the free edge, which starts half the tuck depth in.
  `fefco_0427._build` gained `tuck_corners` ("round" default for 0427,
  "cut" for 0421) and `tuck_corner_inset` (slant angle solved from inset,
  radius and depth so slant and fillet are tangent; exact arcs in the
  outline). 0421 defaults: tuck_length 0.5 x (H + aH), radius 0.27 x
  tuck. "round" keeps the earlier tuck. Found on the way: a local
  variable `cut` shadowed the builder's `cut()` helper. Tests in
  `test_fefco_0421.py` (tangency, angle, inset, fold check over 3 sizes).
  PAPERFOLD-STYLES-OK, -GUISTYLES-OK, blank looked at against the drawing.
- 2026-11-29: style browser (piece 5). `gui/style_browser.py`:
  `StyleBrowser` (QListWidget, icon mode, two rows, scrolls) with one
  thumbnail per style drawn at run time with QPainter from the real
  generator at a sample size per standard (cut dark, creases red,
  perforation green; no QtSvg needed), cached per session. In the box
  task panel under the style combo, a "Style browser" toggle (open for a
  new box, built lazily); clicking a thumbnail sets the combo, the combo
  moves the selection. Panel min width stays 390 (379 in Swedish).
  Taskpanel GUI test exercises it (20 items, click 0427, combo back to
  0201, collapse), PAPERFOLD-TASKPANEL-OK and -I18N-OK;
  `docs/images/style_browser.png`. 3 Swedish texts (949 total).
- 2026-11-29: CI for the push of 46ba26a green (run 46223316239). Backward
  compatibility (piece 1, David's decision: old documents keep old
  geometry). `core/legacy.py`: `STEPS` keyed by the property each version
  introduced (its absence dates the document), `legacy_updates(style,
  saved values)`; `BoxFeature.onDocumentRestored` reads the saved values
  (`saved_values`) before `sync_options` adds missing properties, then
  applies the updates. Steps: Edition "2007" (0409/0410/0426/0427/0711,
  LockTabCount/LidEndOffset auto; a 0427 LockTabCount stored as a plain
  number other than 1 stays explicit), TuckCorners "round" (0421),
  TuckEars "no" (0427), crash details off as explicit values (0711, A60:
  nick = corner clearance, rest 0), ECMA RTE DustFlapTuckClearance = dust
  flap clearance and TuckSeamClearance = tuck side clearance (explicit).
  Grain/flute_direction need nothing (no geometry). Also fixed:
  `sync_options` left a newly added plain int/length at the property's 0
  instead of the schema default (would have broken a pre-9f6ae42 0427 with
  the old non-auto lock_tab_count). Fixtures `tests/data/legacy_<sha>.FCStd`
  (95e8963, 56005ad, aeef340, 9508a89, 9f6ae42, da56c73; every style each
  had at two sizes plus extras with explicit values; 140 Boxes, 2 MB) made
  by `tools/make_legacy_fixtures.sh` (git worktrees in `.refs/wt/`, FreeCAD
  flatpak via run_freecad.sh; the flatpak cannot see the scratchpad /tmp).
  `.gitignore` excepts `tests/data/*.FCStd`. Tests: `tests/test_legacy.py`
  (pure Python, parses Document.xml via `tests/legacy_fixtures.py`: blanks
  edge for edge, 2022 changes them except where values are explicit, every
  step needed by some fixture, option snapshot tripwire
  `tests/data/option_snapshot.json`), `tests/freecad_legacy_check.py`
  PAPERFOLD-LEGACY-OK (open, recompute, compare, switch to 2022, resave,
  reopen, new boxes 2022), added to CI. Negative control: with the updates
  disabled both fail. Only allowed difference: the pre-56005ad outside 0201
  joint crease was a mountain (bug), now valley, same lines. 683 pytest
  (3.14 and 3.11), feature and styles checks OK.
- 2026-11-29: spec sheet and export notes translated (piece 2).
  `core.messages.Lang` (lookup(context, text), decimal_point, `num()`,
  `style()`; `ENGLISH`); `core/catalog.py` `load("sv")` reads the shipped
  `PaperFold_<locale>.ts` with ElementTree (no Qt, unfinished skipped),
  pyproject now ships the .ts. `spec.layout(lang=)`: every label, note,
  title block row, legend and the style name, decimal comma in all numbers
  incl. chain dimension labels; the unconfirmed note is one template now
  (list on following lines). `export.to_dxf/to_svg/to_cff2(lang=)`: the
  999 comment, `<desc>`, CFF2 ORDER notes; DXF/CFF2 ASCII folded
  (`ascii_text`), layer names untouched, English output byte-identical to
  before (tested). GUI: `i18n.gui_lang()` passed by the Spec sheet and
  Export dieline commands. CLI `--lang` (global, also accepted after the
  command via argparse.SUPPRESS) for spec, export, check, layout, errors.
  Gotcha: lupdate treats any `.tr("literal", ...)` call as Qt's tr, so the
  Lang method is `lookup`, not `tr`. 50 new Swedish texts (999 total):
  valley/mountain as dalveck/bergveck, rule length "Stållängd", notes
  "Anmärkningar". `tests/test_lang.py` (30), GUI i18n test drives both
  commands in Swedish (PAPERFOLD-I18N-OK), taskpanel and styles checks OK.
  713 pytest on 3.11 (710 + 1 skipped on 3.14).
- 2026-11-29: shared property names (piece 3). Checked FreeCAD 1.1.4
  `PropertyItem::setPropertyName` (gh api, tag 1.1.4): display text =
  translate("App::Property", CamelCase split), no per-object hook; the
  documentation (tooltip) is per object and already per style. So
  `params.SHARED_LABELS` gives a neutral label for the 9 options shared
  under differing labels (lock_tab_count "Lock tab count" / "Antal
  låsflikar", lid_flap_length, lid_height, flap_length, ear_length,
  inner_flap_length and the three allowances); `gen_schema_strings` uses it
  for the App::Property name and name-auto entries and lists it in
  PaperFoldStyle, `fill_property_texts` derives the Swedish. Task panel
  labels stay per style. Test in `test_i18n.py` (the set of differing
  options equals SHARED_LABELS; App::Property translation = the neutral
  label's), GUI i18n asserts "Antal låsflikar". 1003 Swedish texts.
- 2026-11-29: piece 4 (part): FEFCO 0215 tuck corners rounded as drawn
  (p. 22 zoomed: radius about 0.23 of the tuck depth): `tuck_corners`
  "round" (default; radius 0.25 x tuck length, exact arcs, sampled panel
  polygon) / "cut" (old 45 degree cuts, 0.3 x). The property TuckCorners
  already existed (0421/0427), so absence cannot date a document: Boxes
  now carry hidden `PaperFoldFormat` (core.legacy FORMAT = 1, absent = 0;
  set at creation and after restore), and STEPS accept an int key (format
  that introduced the change; `legacy.applies()`). New fixture
  `legacy_0f1625c.FCStd` (the commit before, with TuckCorners present);
  only that fixture was added (the old six restored from git, not
  regenerated). Test helpers now reset choice values outside the choices
  to the default, as sync_options does. Tests in test_fefco_snaplock
  (arcs, radius, analytic area vs cut, fold check), legacy tests, FreeCAD
  legacy/feature/styles checks OK, 756 pytest on 3.11. Not done: 0427.1
  two-piece variant, ear lead-in tapers, 0711 W flap rounded corners.
- 2026-11-29: CI for the push of bf0f463 green (run 46225108361). FEFCO
  0427.1 (piece 1), 12th edition p. 53, read from the page's vector paths
  (`pdftocairo -svg`, coordinates in pt, `.refs/fefco12/p53.svg`) and a
  zoom of the 3D sketch (`z04271_*.png`): body = 0427 without the lid;
  lid piece = rear wall with ears, lid W+, side flaps, tuck with ears. The
  drawn ear crease insets (lid piece about half those of the body walls)
  put the lid piece's wall outside the body's rear wall and its ears
  outside the body's ears; nothing glued. Built in `fefco_0427._build`
  (`_variant="0427.1"`; tuck code moved to `_tuck_parts`, lid to
  `add_lid`, outline to `outline()`; 0427/0421 blanks unchanged, legacy
  tests pass): layers 0 / lid piece ear / body ear / inner / lid flap, rim
  3T, slots 4T, aL 7T, body walls end 2T in (ears hinge there, layer 0),
  lid piece wall and lid T in, body rear wall Hp - T (else the lid hits
  its top edge: found by the check, 1.4 cm^3), lid depth Bp, lid flaps
  from 2T past the lid crease; `pieces` place = wall stands at x = xB1 +
  T. Stages body, ears, assemble, end, rim, inner, lid_flaps, lid.
  `styles/fefco_0427_1.py` (no `edition`), `lid_wall_ear_length` (hidden
  from 0427's signature). Tests `test_fefco_0427_1.py` (11: 4 sizes,
  layer stack touching in order, negative controls). Option snapshot gets
  the new style. 10 Swedish texts. 769 pytest (3.14), 772 (3.11),
  PAPERFOLD-STYLES-OK and -GUISTYLES-OK (21 styles), blank and fold
  renders looked at. Not followed from the drawing: the 12th edition
  draws the lid side flaps about H deep with rounded corners (on 0427 too);
  ours keep 0427's 0.5 H tapered flaps.
- 2026-11-29: 12th edition details (piece 2), read from the vector paths
  (`pdftocairo -svg` of pp. 51, 53, 92; coordinates in pt). Ear lead-in
  on 0427 / 0427.1 body ears (p. 53): the ear's base-side edge runs on the
  base crease line up to the outer end panel's top, steps back 0.1 H,
  slants to 0.2 H at the tip over the last quarter of the ear; 0421 (p.
  51): step 0.1 H, tip 0.15 H over the last third. Model: edge at T as
  before, step to max(T, min(0.1 Hp, width)) at `ear_lead_in_depth` from
  the tip, slant to `ear_lead_in_width` (auto 0.2 Hp / 0.15 Hp, 0 for
  0427 edition "2007": the 11th edition's ears are plain; width <= T =
  plain). 0711 (p. 92): W flap free-edge corners filleted, radius 1.94 pt
  on a 29.26 pt flap, so `crash_b_corner_radius` auto 0.066 x B flap depth
  in profile `fefco2022`, 0 for "fefco"/"ecma" (also an option on ECMA
  A60, default 0). `_crashlock.bottom` now returns the path as (point,
  tag) pairs with arcs (orientation from the mapped geometry, so the
  mirrored ECMA spans work), `pattern.path_edges` takes tagged entries.
  Legacy: FORMAT 2, two int-keyed steps (ear lead-in explicit 0 on
  0421/0427/0427.1, B corner radius explicit 0 on 0711); new fixture
  `legacy_7fb612d.FCStd` (format 1, with 0427.1 and extras incl. 0427 /
  0711 edition 2007); `freecad_legacy_check.py` knows format-1 fixtures and
  asserts the new values (PAPERFOLD-LEGACY-OK, 229 boxes). Tests
  `test_fefco12_details.py` (14: ear areas analytic, tip at the width,
  0427.1 lid ears plain, fillets tangent and the analytic area loss
  r^2 (tan(t/2) - t/2) per corner, ECMA mirrored arcs). 29 Swedish texts.
  831 pytest (3.14), 834 (3.11), PAPERFOLD-STYLES-OK, -FEATURE-OK; blanks
  of 0427 and 0711 rendered and compared with the drawings.
- 2026-11-29: ECMA styles (piece 3). Surveyed the ECMA PDF (page index of
  codes from `codes.txt` split on form feeds: group A pp. 19 to 32, B pp.
  36 to 44, C (non-rectangular) pp. 48 to 51). First: ECMA A10.10.03.03
  seal end (p. 20, zoom `h20-020.png`), chosen as the commonest glued
  end carton with the clearest drawing. `styles/ecma_a10_10_03_03.py`
  builds on the sleeve (its layout, mirrored against p. 20's drawing,
  same panel numbering): dust flaps layer -1, panel 1 flap 0, panel 3
  (last closing) +1; depths B, B - T, min(B, (A - T)/2); inside mode aH
  3T (inside exact). Stages body, joint, minor, major, major_over.
  `tests/test_ecma_a10_10_03_03.py` (9, negative controls on each layer).
  20 Swedish texts. 845 pytest (3.14), 848 (3.11), PAPERFOLD-STYLES-OK,
  blank compared with p. 20.
- 2026-11-29: ECMA A55.20.01.03 lock bottom (piece 3, second style), p. 27
  at 400 dpi (`.refs/ecma/z_a5520.png`): the 1-2-3 snap lock of FEFCO
  0215/0216 (panel 3 notched = L1, panel 1 tongue = L2, last closing as
  code 01 says; B flaps full depth towards panel 1) under the A60 body
  and tuck top (A60's body/top code moved to `tuck_top_body()`, A60
  blanks unchanged, legacy tests pass). Defaults from the drawing: tongue
  0.3 B, tongue width 0.5 A flap width, A flaps B/2 + tongue (= drawn
  0.82 B), B flaps 0.67 B; corner clearance T. Not modelled: the round
  hook at the B flap shoulder, round tongue corners. Snap params reused
  with ECMA tooltips (same labels, so no SHARED_LABELS entry).
  `tests/test_ecma_a55_20_01_03.py` (8). 21 Swedish texts. 858 pytest
  (3.14), 861 (3.11), PAPERFOLD-STYLES-OK (23 styles); GUI renders of
  A10.10.03.03 and A55.20.01.03 looked at.
- 2026-11-29: style catalogue (piece 4). `core/catalogue.py`: index page
  + one A4 portrait page per style (blank fitted into a 186 x 134 mm box
  in the spec sheet's line styles, dashes scaled down for small drawings;
  box / board / blank / rule rows; parameters with resolved values in two
  columns, labels ellipsised to fit, `*` unconfirmed; footer page n of N).
  `spec.to_pdf` split into `pdf_document(pages, title)` (pages of any
  size; spec output unchanged, spec tests pass). Sample sizes and
  `sample_pattern` moved from `gui/style_browser.py` to the catalogue
  module (the browser imports them; PAPERFOLD-TASKPANEL-OK). CLI
  `paperfold catalogue -o x.pdf [--styles ...] [--date] [--lang]`.
  `tests/test_catalogue.py` (5: samples for every style, primitives on
  the page, /Count, pdftotext in English and Swedish, qpdf, CLI). 10
  Swedish texts. 24-page catalogue rendered (pdftoppm) and looked at,
  Swedish pages too. 863 pytest (3.14), 866 (3.11).
- 2026-11-29: CI for the push of 95db444 green (run 46227934896). 0427 /
  0427.1 lid side flaps (piece 1), measured on p. 53's vector paths
  (`.refs/fefco12/p53.svg`): depth from the flap's own crease = H (21.40
  pt on a 21.40 pt wall; 0427.1 20.44 on 20.12), slant 0.178 of the depth,
  fillet radius 0.149 (tangent lengths solved from the Bezier ends). New
  `lid_flap_shape` ("auto" default: rounded, or tapered for edition 2007;
  0427.1 auto = rounded) and `lid_flap_corner_radius`; rounded: depth
  Hp - T (folded at layer -3 the tip stops T/2 above the base face), taper
  0.18, radius 0.15 of the depth; tapered: the old 0.5 Hp / 0.35 / square.
  Exact arcs in the outline (end runs now carry (point, tag);
  `_reverse_run` flips arcs for the top end), sampled in the panel. Legacy
  FORMAT 3: `LidFlapShape` "tapered" on 0427 / 0427.1 (a choice, so the
  old auto rules still follow H); fixture `legacy_95db444.FCStd` (format
  2), `make_legacy_fixtures.sh` takes commit arguments. Tests
  `test_fefco_0427_lid_flaps.py` (15: tangency, analytic area with
  fillets, fold check over 4 sizes, negative controls layer -2 and a flap
  into the base, legacy step). 21 Swedish texts. 930 pytest (3.11),
  PAPERFOLD-LEGACY-OK (278 boxes), -STYLES-OK, -FEATURE-OK; blank SVG
  looked at against p. 53. Not modelled: the drawing's crease 3 pt in
  from the end crease (our layer offset) and the hinge relief nicks.
- 2026-11-29: ECMA B20.01.00.50 (piece 2, first of the two trays with lid),
  p. 39 read from the vector paths (`pdftocairo -svg`, `.refs/ecma/p39.svg`)
  plus 600/500 dpi crops (`z_b2001*.png`). Code: 20 tray with fold-over
  ends (group B matrix), 01 nib-locked fold-over ends, 00, 50 tuck-in
  cover (closures p. 35). A along the lid hinge per p. 7's rule for
  cartons with a cover (the p. 39 drawing letters A and B the other way).
  `styles/ecma_b20_01_00_50.py`: layers end wall 0 / corner flap -1 /
  fold-over (PANEL, 180 degree mountain crease, `fold_layer` +2) inside,
  walls T under the lid, nibs through 3T slots split out of the base end
  crease, tuck with quarter-circle corners (exact arcs). Tall-tray caps
  on the fold-over taper and tuck radius found by `test_params` at
  60 x 30 x 120. Tests `test_ecma_b20_01_00_50.py` (13, negative controls
  on three layers and the slots). 48 Swedish texts. 948 pytest (3.14),
  PAPERFOLD-STYLES-OK and -GUISTYLES-OK (B20 renders looked at against the
  p. 39 3D sketch, blank SVG against the layout).
- 2026-11-29: ECMA B40.22.00.61 (piece 2, second tray with lid), p. 42
  from the vector paths (`.refs/ecma/p42.svg`) and 400 dpi crops
  (`z_b402261*.png`): one blank, body + rear wall + cover tray; front
  squares glued to the body end walls' front triangles (22, collapsible),
  rear squares glued to the cover end walls' rear triangles (61, two
  points preglued), cover walls outside the body's (cover A + 4T, B + T).
  Diagonals are 0 degree creases (triangles as separate PANELs), so B >= 2H
  is required (clear out_of_range("height") otherwise); the triangle
  corners touching their walls' creases give a T^3-sized slab artefact,
  listed in `expected_overlaps`. `fold.joint_report` now prefers a tab's
  `metadata["glued_to"]` when that panel is parallel (it picked the
  nearest panel, wrong at a corner with several at the same distance;
  B40.20's report unchanged). Test helpers (test_params, test_lang,
  styles check) use 200 x 150 x 50 for ECMA B trays; the styles check's
  style switch falls back to the style's sample size when the generator
  rejects the current one. Tests `test_ecma_b40_22_00_61.py` (11, negative
  controls on four layers). 6 Swedish texts. 953 pytest, -STYLES-OK,
  -GUISTYLES-OK, renders looked at against the p. 42 3D sketch.
- 2026-11-29: robustness sweep (piece 3). `tests/robustness.py` (sampler,
  geometry checker, CLI) + `tests/test_robustness.py` (seeded 40 cases
  per style, hypothesis search 300 examples when installed; hypothesis
  6.170 installed with uv into `.venv` and `.venv-py311`, added to the
  CI pip line; checker negative controls). First run: 72 bad cases in
  500; findings and fixes are listed in README "Robustness sweep" (W > L
  on slotted cases now a Msg error; joint gap auto max(3, 0.75 T);
  glue tab wider than its panel rejected; 0203 inner flaps capped at
  Lp - 2T; thickness guards on many styles; A60 panel 4 B flap; B20 nib
  tip and 0427 ear duplicate vertices). Legacy FORMAT 4: JointGapAuto
  off on the 7 slotted styles, 0203 inner flap explicit where the cap
  would bite; fixture `legacy_8026c13.FCStd` (thick-board slotted boxes,
  a near-square 0203); `saved_values` now includes Length/Width/Height;
  `make_legacy_fixture.py` takes optional dims per extra and uses tray
  sizes for ECMA B. Deliberate: old documents with W > L on a slotted
  case now show the error instead of the overlapping blank (it was not a
  buildable box). After the fixes: 100,000 cases (`--cases 4000 --seed
  42`), 0 bad. 1060 pytest (3.14 and 3.11), PAPERFOLD-LEGACY-OK (338
  boxes), -STYLES-OK, -FEATURE-OK, -TASKPANEL-OK (joint gap field now has
  Auto), -I18N-OK.
- 2026-11-29: performance check (piece 4). `tools/perf_check.py`
  (FreeCADCmd via run_freecad.sh; `PAPERFOLD_STYLES` picks styles): all
  25 styles, every step under 0.26 s (0427.1 preview 0.22 s, 0711 fold at
  1 0.22 s, slider steps under 0.03 s, pure Python a few ms). Only the
  session's first Box is slow (about 6 s), and cProfile puts 5.86 of 5.90
  s inside FreeCAD's `Document.addObject` (type loading), not ours; so
  nothing to optimise. GUI-side (view provider colouring) not timed.
- 2026-11-29: CI for the push of 7db7375 green (run 46236541420, pytest
  and freecad jobs, hypothesis in the pip line). Held Boxes (piece 1): a
  Box the current version cannot rebuild when its document is restored
  (W > L on a slotted case, an error since format 4) keeps its stored
  Shape and PatternJSON (sketches follow it) instead of going into an
  error state. `BoxFeature.onDocumentRestored` tries the generator after
  migrating; on ValueError the proxy is marked `held` (in memory, so it
  is re-detected on every reopen) and `execute` keeps the stored blank
  while the generator still fails. Why and how to fix: new read-only
  `Status` property (added only when needed, cleared on the first good
  rebuild) and a report view warning, text from
  `core.legacy.restore_warning()` (Msg, translated with the GUI up; W > L
  says "Swap Length and Width to rebuild the Box", other errors quote the
  generator's). Fixture `legacy_8026c13.FCStd` regenerated with two W > L
  extras (0201, 0711 at 200 x 300 x 150 T4). Tests: `test_legacy.py`
  (held boxes raise and get the swap warning, other-error wording),
  `freecad_legacy_check.py` (held boxes keep area and Status, no Error
  after recompute, swapping L/W rebuilds and clears it, the other stays
  held through resave/reopen; negative control with the hold disabled:
  Invalid state). 3 Swedish texts. 1064 pytest (3.14 and 3.11),
  PAPERFOLD-LEGACY-OK (340 boxes, 2 held), -FEATURE-OK, -STYLES-OK.
  Left (stopped on the coordinator's request after piece 1): piece 2
  (shrink tests/data, 5 MB: fewest boxes still covering every step, keep
  test_every_step_matters; FCStd size is mostly Document.xml PatternJSON
  per Box, so fewer boxes is the lever), piece 3 (0427 hinge relief nicks
  and 3 pt lid flap crease inset; B20 chamfered slot ends and walls flush
  with the lid as drawn, check it folds clean), piece 4 (GUI side timing:
  view provider colouring, task panel preview updates, extend
  tools/perf_check.py; optimise only above about 0.3 s). Not run this
  round: the GUI i18n test (the new Status text is not in it).
