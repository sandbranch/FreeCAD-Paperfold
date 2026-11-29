# PaperFold

A FreeCAD workbench (in progress) for parametric structural packaging
dielines from the FEFCO (corrugated) and ECMA (folding carton) style codes.

Status: milestones 1 to 6 of the plan in `CLAUDE.md`, milestone 7
prepared but not submitted. The pure-Python geometry core has 25
styles: FEFCO 0200, 0201, 0203 (slotted cases), 0215 and 0216 (slotted
cases with a snap-lock bottom), 0301 (telescope box of
two cornered trays), 0320 (full telescope, body and lid), 0409 and 0410 (wrap-arounds), 0421, 0426, 0427 and 0427.1
(die-cut folders with a tuck-in lid; 0427.1 in two pieces), 0601 (rigid box with two end
pieces), 0711 (crash-lock bottom) and ECMA A01.01.00.00 (sleeve), A10.10.03.03
(seal end carton, glued full overlapping flaps), A20.20.01.01 and
A20.20.03.01 (straight and reverse tuck end cartons), A20.21.03.03 (tuck
end carton with a hanging tab and euro slot), A55.20.01.03 (snap lock bottom carton),
A60.20.00.03 (crash-lock bottom carton),
B20.01.00.50 (tray with nib-locked fold-over ends and a tuck-in lid),
B40.20.00.00 (glued four-corner tray) and B40.22.00.61 (collapsible glued
tray with a hinged cover tray). In FreeCAD, the PaperFold
workbench makes a parametric Box from a task panel with live preview,
folds it into 3D with a slider and checks the closed box (interference,
gaps, inside dimensions), nests blanks on a sheet with the material
yield, and exports flat patterns as layered DXF, SVG or CFF2. The
exporters, the fold kinematics and the sheet layout are pure Python too,
so they work without FreeCAD.

![Task panel with a FEFCO 0201 blank](docs/images/task_panel.png)

![Fold preview and structural check of a FEFCO 0201](docs/images/fold_preview.png)

FEFCO 0427 mailer (with the tuck ears FEFCO draws), blank and fold preview at 0, 50 and 100 %:

![FEFCO 0427 blank](docs/images/dieline_0427.png)

![FEFCO 0427 folding](docs/images/fold_0427.png)

FEFCO 0320 telescope box, body and lid folded, then the lid placed:

![FEFCO 0320 folding](docs/images/fold_0320.png)

## User guide

1. **Install.** Link or copy this checkout into FreeCAD's `Mod` folder
   (FreeCAD 1.1 flatpak: `~/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1/Mod/PaperFold`),
   restart FreeCAD and pick the **PaperFold** workbench. Six commands
   appear: New box, Edit box, Fold preview, Sheet layout, Export dieline,
   Specification sheet.
2. **Make a box.** *New box* opens the task panel with a FEFCO 0201.
   Choose the style from the dropdown or from the *Style browser* (open
   for a new box: a thumbnail of every style's blank, drawn from the
   generators themselves; click one), then enter the dimensions the way
   that standard gives them: FEFCO styles take the *inside* length,
   width and height (L x W x H; the 11th edition called the width B)
   and the board caliper T; ECMA styles
   take A x B x H *crease centre to crease centre* (switch "Dimensions
   are" to inside if you measure the product). The blank redraws as you
   type. The Advanced section holds every other parameter; an "auto" box
   means the value is derived (its field shows the value used) and a `*`
   marks a default no published source backs, so check it with your
   converter. OK keeps the box; double click it later to edit.

   ![Style browser in the task panel](docs/images/style_browser.png)

3. **Check it folds.** Select the box and run *Fold preview*: drag the
   slider from flat to closed. At 100 % the panel shows the structural
   check: inside dimensions, glue joint gaps and overlaps, flap gaps,
   where tucks land, and any interference between panels ("expected
   overlap" lines are constructions where real board crushes or
   interlocks, such as an inside glue tab or a crash-lock bottom). The
   last line says `check: OK` or `PROBLEMS`.
4. **Board direction.** If the grain (ECMA, `Grain (MD)`) or the flutes
   (FEFCO, `Flute direction (FD)`) must run a given way, set it in the
   Advanced section; a grey double arrow appears on the blank and in every
   export, and the sheet layout will not turn the blank by 90 degrees.
5. **Lay out a sheet.** Select the box and run *Sheet layout...*: enter
   the sheet size, gutter and margin, tick *Common line* to let
   neighbouring blanks share cut lines, and watch the count and yield.
   OK adds a Part with every copy and the sheet outline.
6. **Export.** Select the box (or a sheet layout) and run *Export
   dieline...*: DXF R12 with layers CUT, CREASE_VALLEY, CREASE_MOUNTAIN,
   PERF (and GRAIN when set), layered SVG in mm, or CFF2 for die makers.
   FEFCO blanks are drawn from the inside of the box, ECMA blanks printed
   side up, as each code draws them.
7. **Specification sheet.** Select the box and run *Specification
   sheet...* to save a PDF (or SVG) for the customer and production: see
   [Specification sheet](#specification-sheet).

8. **Language.** The workbench is translated to Swedish (svenska); it
   follows FreeCAD's own language setting (Edit > Preferences > General >
   Language), see [Translations](#translations).

![Sheet layout task panel](docs/images/layout_panel.png)

New styles folded (ECMA B40.20.00.00 tray, FEFCO 0711 and ECMA
A60.20.00.03 crash-lock bottoms, FEFCO 0410 wrap-around):

![New styles folded](docs/images/styles_new.png)

## Repository layout

```
freecad/                       namespace package (no __init__.py)
  paperfold/
    core/                      pure Python, never imports FreeCAD
      pattern.py               FlatPattern, Panel, Edge, LineType, Fold
      styles/fefco_0201.py     generate(length, width, height, board_thickness, **kwargs)
      styles/fefco_0200.py, fefco_0203.py, fefco_0301.py, fefco_0320.py,
      styles/fefco_0426.py, fefco_0427.py, fefco_0427_1.py, fefco_0421.py
      styles/_slotted.py       shared builder for the FEFCO 02 slotted cases
      styles/ecma_a20_20_03_01.py, ecma_a20_20_01_01.py   same interface
      styles/ecma_b40_20_00_00.py   glued four-corner tray
      styles/fefco_0711.py, ecma_a60_20_00_03.py, _crashlock.py   crash-lock bottoms
      styles/fefco_0409.py, fefco_0410.py, _wrap.py   wrap-around blanks
      styles/fefco_0215.py, fefco_0216.py, _snaplock.py   snap-lock bottoms
      messages.py              translatable messages (Msg: English text + template)
      params.py                declared parameter schema (labels, tooltips, defaults)
      legacy.py                keeps the blanks of documents saved by older versions
      export.py                production DXF (R12), SVG and CFF2 export
      fold.py                  fold kinematics and the structural check
      layout.py                sheet layout (step and repeat) and yield
      grain.py                 grain / flute direction input
      spec.py                  dimensioned specification sheet, SVG and PDF
      _helvetica.py            Helvetica glyph widths (generated, Adobe AFM)
      svg.py                   quick SVG preview
    fc/                        FreeCAD document layer (App only, works in FreeCADCmd)
      sketch.py                build(pattern), make_box(style, L, W, H, T, **kwargs)
      feature.py               parametric Box: make_parametric_box(...)
      preview.py               3D fold preview: make_fold_preview(box)
      layout.py                sheet layout Part: make_sheet_layout(box, w, h)
      spec.py                  write_spec_sheet(obj, path)
    gui/                       workbench commands, task panel, view providers,
                               style browser (thumbnails), i18n helpers
    init_gui.py                registers the workbench (FreeCAD imports it)
    cli.py                     the paperfold command line tool
    resources/icons/           SVG icons
    resources/translations/    Qt .ts/.qm translations (Swedish)
macros/PaperFold_MakeBox.FCMacro   bare macro, values at the top
package.xml                    Addon Manager manifest
docs/images/                   README screenshots
tests/                         pytest (no FreeCAD needed), plus FreeCAD scripts
tests/data/                    documents saved by older versions (legacy fixtures)
tools/                         generators for checked-in data (Helvetica widths,
                               schema and core message texts, legacy fixtures),
                               the translation update script and .ts fill helpers
```

## Use

```python
from freecad.paperfold.core import get_style

rsc = get_style("0201")(300, 200, 150, 4)   # inside L x B x H, caliper, mm
rsc.counts()        # {'cut': 34, 'crease': 12, 'perforation': 0}
rsc.blank_size      # (1045.0, 362.0)
rsc.to_dict()       # plain data for other tools
```

### Command line: `paperfold`

`pip install .` (or `pip install -e .`) from the checkout installs the
`paperfold` command (entry point `freecad.paperfold.cli:main`; pure
Python, no FreeCAD, no dependencies). From a checkout without installing:
`python3 -m freecad.paperfold.cli`.

```
paperfold styles                                   # list the styles
paperfold schema 0427                              # parameters, defaults, * = unconfirmed
paperfold info 0427 300 200 100 3 -p lock_tabs=no  # blank size, counts, every value used
paperfold export 0201 300 200 150 4 -o rsc.dxf     # dieline: .dxf .svg .cf2 [--face] [--layers simple]
paperfold spec 0426 300 200 100 3 -o spec.pdf --board "C flute" --customer "Example AB"
paperfold check 0320 300 200 150 4                 # fold check; exit status 1 on PROBLEMS
paperfold layout 0427 200 150 60 3 --sheet 1600x1200 --common-line -o sheet.dxf
paperfold catalogue -o styles.pdf [--styles 0201,0427.1] [--lang sv]
```

`paperfold catalogue` writes a PDF catalogue of the styles: an index page,
then one A4 page per style with its blank drawn at a sample size (the
style browser's: FEFCO 300 x 200 x 150 T4, ECMA 60 x 30 x 120 T0.5, a
tray 200 x 150 x 50) in the specification sheet's line styles, the size
it was drawn at, the blank's size, area and rule lengths, and every
parameter with the value it resolved to (`*` = unconfirmed default).
Same PDF writer, fonts and translations as the specification sheet
(`core/catalogue.py`, `spec.pdf_document`).

Dimensions are L B H T in mm, read as the style reads them (FEFCO inside
L x B x H; ECMA A x B x H crease to crease unless `-p dimensions=inside`).
Any style parameter goes in as `-p name=value` (repeatable, `-` or `_` in
names). `--json` gives machine readable output for styles, schema, info,
check and layout. `--lang sv` writes the specification sheet, the notes
in export files, the check report, the layout summary and error messages
in Swedish (`styles`, `schema` and `info` stay English: they list the
parameter identifiers `-p` takes). Errors (unknown style or parameter, a value out of
range, a blank that does not fit the sheet) print `paperfold: ...` and
exit with status 2. Verified installed into a fresh Python 3.11 venv with
uv (non-editable): the script runs and the icons are packaged.

Preview a blank:

```
python3 -m freecad.paperfold.core.svg 0201 300 200 150 4 rsc.svg
```

Export a production dieline (DXF R12, layered SVG or CFF2, true mm):

```
python3 -m freecad.paperfold.core.export 0201 300 200 150 4 rsc.dxf
python3 -m freecad.paperfold.core.export A20.20.03.01 60 30 120 0.5 rte.svg --face=inside
python3 -m freecad.paperfold.core.export 0201 300 200 150 4 rsc.cf2
```

```python
from freecad.paperfold.core.export import export, to_dxf
export(rsc, "rsc.dxf", layers="simple")          # one CREASE layer
export(rsc, "rsc.dxf", layers={"cut": "KNIFE"})  # rename any layer
```

Run the tests with `python3 -m pytest`. The DXF read-back tests use
ezdxf and are skipped without it; to run them too:

```
python3 -m venv .venv && .venv/bin/pip install ezdxf pytest
.venv/bin/python -m pytest
```

## The workbench

Install by linking or copying the checkout into FreeCAD's `Mod` folder
(for the 1.1 flatpak: `~/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1/Mod/`).
FreeCAD then adds the checkout's `freecad` folder to `freecad.__path__`
and imports `freecad/paperfold/init_gui.py` at start. Checked with FreeCAD
1.1.4 using a throwaway user data folder (`FREECAD_USER_DATA` pointing at
a folder whose `Mod/PaperFold` links to the checkout): the workbench and
its commands are registered. Then pick the PaperFold workbench:

* **New box** creates a parametric Box (a 0201 at 300 x 200 x 150 x 4 to
  start) and opens the task panel: style dropdown, the four main
  dimensions labelled the way the style's standard names them (FEFCO
  inside L x B x H, ECMA A x B x H), the dimensions mode where the style
  has one (ECMA: crease or inside), and a collapsible Advanced section
  with every optional parameter of the style. Parameters the generator
  derives (for example slot width = T) have an "auto" box; while ticked the
  field shows the value actually used. A `*` marks defaults that no
  published source backs (see the tables below). The sketches update as
  you type (after 150 ms); invalid combinations are shown in the panel and
  not applied. OK keeps the Box, Cancel removes it (or restores an edited
  one).
* **Edit box** (or double click the Box, or any of its sketches) reopens
  the panel.
* **Fold preview** folds the selected Box into 3D (see below) and opens a
  panel with a Flat to Closed slider and the structural check report.
* **Sheet layout...** nests copies of the selected Box's blank on a sheet
  (see "Sheet layout" below).
* **Export dieline...** writes the selected Box (or a `make_box` Part, a
  sheet layout, or any of their sketches) as DXF, SVG or CFF2.

The Box is parametric: its inputs are properties (Style, Length, Width,
Height, BoardThickness, and the style's options in the Options group), so
they can be edited in the property editor or bound to a spreadsheet with
expressions, and it regenerates on recompute and after reopening. Its own
shape is the blank's face (handy for area checks); its child sketches
(Cut, CreaseInward, CreaseOutward, Perforation, and Grain for the grain
or flute arrow) are regenerated from it.
Do not edit those sketches by hand: they are rewritten on recompute. From
the console:

```python
from freecad.paperfold.fc import make_parametric_box
box = make_parametric_box("0201", 300, 200, 150, 4, joint_gap=5)
box.Height = 180
box.Document.recompute()
```

## 3D fold preview and structural check

**Fold preview** (or `make_fold_preview(box)` from the console) adds a
`BoxFold` object linked to the Box: one solid per panel, the board
thickness thick, coloured by kind (walls paper, flaps darker, joint tab
blue). Its `Fraction` property runs from 0 (the flat blank, lying on the
Box) to 1 (erected and closed); the panel's slider drives it. It follows
the Box: edit a dimension and the preview refolds. The panel the command
starts from (the first wall) stays put, so the closed box lies on that wall.

```python
from freecad.paperfold.fc import make_parametric_box, make_fold_preview
box = make_parametric_box("0201", 300, 200, 150, 4)
fold = make_fold_preview(box, 1.0)
print("\n".join(fold.Report))
fold.Fraction = 0.5
box.Document.recompute()
```

How it folds (`core/fold.py`, no FreeCAD needed):

* The creases form a graph of panels. A breadth-first spanning tree from
  the base panel carries the motion; each crease turns its child panel by
  `fraction x angle` about the crease line, valley towards the drawn
  face and mountain away from it, so FEFCO (drawn from inside, valleys)
  and ECMA (drawn from outside, mountains) both fold inward. A crease
  that closes a loop must agree with the tree once folded or it is
  reported as conflicting; creases naming unknown panels and unreached
  panels are reported too.
* Creases are the hinges of the boards' mid-planes, which is what both
  dimensioning conventions assume. Flaps that stack are offset through the
  thickness: FEFCO's two caliper depth allowance puts each flap crease
  between the inner and outer flaps, so inner flaps sit T/2 inside and
  outer flaps T/2 outside; a glued joint tab sits one caliper inside or
  outside its panel. A panel can override this with
  `metadata["fold_layer"]`.
* With `Sequential` on (the default) the creases fold in stages, each an
  equal share of the slider: walls, glued joint, minor flaps (FEFCO inner,
  ECMA dust), tucks, major flaps (FEFCO outer, ECMA lids). That is the
  order a packer closes a case in, and it keeps outer flaps from passing
  through inner ones halfway. Off folds everything at once.

At `Fraction` 1 the preview runs the structural check and writes it to its
`Report` property, the panel and the report view: OCCT common volume for
every pair of panel solids not joined by a crease (crease-joined slabs
always overlap a little at the hinge in a mid-plane model, so those pairs
are skipped), the inside dimensions (between the walls' and closing
flaps' inner faces), the gap and glued overlap at the manufacturer's
joint, gaps between flaps that meet, and where tucks land.
`core.fold.check(pattern)` gives the same numbers without FreeCAD; its
interference volumes come from clipping convex prisms and agree with
OCCT.

Measured (defaults):

| | FEFCO 0201, 300 x 200 x 150, T 4 | ECMA RTE, 60 x 30 x 120 inside, T 0.5 |
|---|---|---|
| Inside L (A) x H x B | 300.00 x 150.00 x 200.00 | 60.00 x 120.00 x 30.00 |
| Manufacturer's joint | gap 3.00, glued overlap 29.00 | gap 0.50, glued overlap 14.50 |
| Flaps meeting | outer flaps gap 0.00 (= flap gap) | dust flaps 1.50 apart |
| Tucks | | inside panels 3 (top) and 1 (bottom), against the wall; dust flaps clear the tucks by 0.25 |
| Unexpected interference | none | none |
| Expected overlap | joint tab / free panel's inner flaps, 60.0 mm^3 each | glue flap / panel 4 top dust flap 0.008 mm^3 |

With ECMA crease dimensions (the default) the inside is one caliper less
than A x B x H, as it should be for mid-plane to mid-plane dimensions.

The check sorts overlaps into **expected** and **unexpected**. An inside
glue tab lies against the inner face of the panel it is glued to, right
where that panel's own flaps fold over, so the flap roots cross the tab's
ends: that is inherent to the construction (board crushes there, or the
tab is skived), so it is reported as an expected overlap with its reason
and does not fail the check. Everything else is unexpected, shown as
`INTERFERENCE` and makes the last line `check: PROBLEMS` (`CheckOK` false
on the preview; `InterferenceVolume` counts only unexpected volume,
`ExpectedVolume` the rest). A style can declare more expected pairs in
`metadata["expected_overlaps"]`.

* 0201 with the tab inside on a length panel: the tab runs the full depth
  between the flap creases, and the free panel's inner flaps fold over its
  ends (a strip T thick, from the joint gap to where the tab's 10 mm end
  taper clears one caliper). Kept as is (decided 2026-11-28): expected.
  An outside tab (`joint_side="outside"`) has no overlap at all.
* With the tab inside on a width panel (`joint_panel="width"`) it also
  lies under the edge of its own panel's inner flaps at the joint corner
  (102 mm^3 each at 300 x 200 x 150, T 4); classified expected for the
  same reason.
* ECMA: with T tuck clearance on both sides the bottom tuck, landing on
  panel 1 next to the glue seam, ran its side edge (T from panel 4's
  mid-plane) into the glue flap lying inside panel 4 (T/2 to 3T/2),
  1.2 mm^3 at the size above. Since 2026-11-28 the tuck is 2T narrower on
  the seam side (`tuck_seam_clearance`), which clears it. The glue flap's
  tapered end under panel 4's top dust flap remains, expected.

Found and fixed with the check: an outside 0201 joint tab was drawn as a
mountain crease, which folds it away from the case (an outside tab still
turns inward, round the outer corner, so it is a valley like the walls);
and the ECMA dust flaps had T relief at both hinge ends, which put their
root T/2 into the tuck flap (now 2T on the tuck side, see the table
below).

Checks: `tests/test_fold.py` (pytest), `tests/freecad_fold_check.py`
(headless, prints `PAPERFOLD-FOLD-OK`: valid solids at several fractions,
OCCT matches the core check, Box edits, placement, save and reopen) and
`tests/freecad_gui_fold.py` (GUI: the command, slider at 0, 50 and 100 %
with view images `renders/fold_*.png`, colours, OK, edit and Cancel,
cancelled new preview).

## Static sketches from the console

From the Python console (with the addon installed, or the checkout's
`freecad` folder appended to `freecad.__path__` as the macro does):

```python
from freecad.paperfold.fc import make_box
make_box("0201", 300, 200, 150, 4)
make_box("A20.20.03.01", 60, 30, 120, 0.5)
```

Or open `macros/PaperFold_MakeBox.FCMacro`, edit the values at the top and
run it. Each call adds one `App::Part` holding one sketch per line class:

| Sketch | Lines | FEFCO | ECMA | GUI look |
|---|---|---|---|---|
| `Cut` | cut lines (the outline) | CL, SC | CL | black, solid |
| `CreaseInward` | creases bending inwards | CI | FL | blue, dashed |
| `CreaseOutward` | creases bending outwards | CO | FL | red, dash-dot |
| `Perforation` | perforations | PL | PL | green, dotted |

Sketcher geometry cannot carry a per-edge line type, so the class lives on
the sketch: each can be styled, hidden or exported as a unit, and the cut
sketch alone is the blank outline, which FreeCAD checks closes. Inward and
outward are physical, so they mean the same on a FEFCO blank (drawn from the
inside) and an ECMA one (drawn printed side up). Each sketch's `EdgeIndex`
maps its geometry back to the pattern's edges, and the Part keeps the full
pattern (fold angles, which panels each crease joins) as `PatternJSON`.

Checks inside FreeCAD (the flatpak cannot see /tmp, so keep the checkout
under the home directory):

```
flatpak run --command=FreeCADCmd org.freecad.FreeCAD tests/freecad_headless_check.py
flatpak run --command=FreeCADCmd org.freecad.FreeCAD tests/freecad_feature_check.py
xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/freecad_gui_screenshot.py
xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/freecad_gui_taskpanel.py
```

`tests/run_freecad.sh [--gui] SCRIPT` runs any of them under a 2 GB
memory cap. The headless ones print `PAPERFOLD-FC-OK` and `PAPERFOLD-FEATURE-OK`
(FreeCADCmd exits 0 even on failure, so grep for them). The feature check
covers the Box: regeneration on edits, auto options, invalid input, style
switch, placement, undo and redo across a style switch, save and reopen,
and reading an exported DXF back with FreeCAD's own DXF importer. The GUI
ones log to `renders/*.log` and save screenshots; the task panel test
drives the real panel widgets (new, live preview, advanced options,
refused invalid input, OK, edit and Cancel, style switch, cancelled new
box, export command).

## DXF and SVG export

`freecad.paperfold.core.export` writes from the `FlatPattern` itself, so
it needs no FreeCAD and is tested with plain pytest.

**Layer names.** No standard for DXF layer names in packaging was found.
The die-making exchange formats carry numbered line types rather than
layer names (CFF2: 1 cut, 2 crease, 3 perforation, among others; the older
DDES2 table: 100 knife, 200 crease, 300 perforation; per Kodak's
workflow documentation, which also notes that CAD applications let users
remap them and advises asking the die file's creator), and cutting-table
software maps layers to tools in its own import settings. Dieline
generators and shop advice commonly use plain names such as CUT, CREASE,
PERF. So PaperFold names each layer for what is on it and makes the map
configurable:

| Key | Default layer | `"simple"` preset | ACI colour | Linetype |
|---|---|---|---|---|
| cut (outline and slots) | `CUT` | `CUT` | 7 | CONTINUOUS |
| valley crease | `CREASE_VALLEY` | `CREASE` | 5 blue | DASHED |
| mountain crease | `CREASE_MOUNTAIN` | `CREASE` | 1 red | DASHDOT |
| perforation | `PERF` | `PERF` | 3 green | DOTTED |

Valley and mountain are relative to the face the file is drawn from, and
both files say which (a DXF `999` comment, the SVG `<desc>`): by default
the style's own convention, FEFCO from the inside, ECMA printed side up.
`face="inside"` or `"outside"` mirrors the blank to the other face, which
swaps valley and mountain. Empty layers are not written.

**DXF**: ASCII R12 (AC1009), the most widely read version, with LTYPE and
LAYER tables, LINE and ARC entities (arcs are true ARCs), mm
(`$INSUNITS` 4), origin at the blank's lower left corner (`origin=
"pattern"` keeps the generator's coordinates). Verified by reading back
with ezdxf 1.4.5 (`recover.readfile` audit: no errors; entity counts per
layer, arc centres, radii and sweep, and total line length match the
pattern), with FreeCAD 1.1.4's own DXF importer (57 entities, 4 arcs,
layers CUT and CREASE_MOUNTAIN, same total length) and with Inkscape's
DXF import (renders the same blank).

**SVG**: `width`/`height` in mm with a matching viewBox (1 unit = 1 mm),
one Inkscape layer per DXF layer, the outline as one closed path per cut
loop, arcs as SVG arcs, creases carrying `data-fold` and `data-angle`, no
fills unless `fill_panels=True`.

## CFF2 export

CFF2 (Common File Format revision 2) is the plain text format packaging
CAD systems and die makers exchange dielines in. `to_cff2(pattern)` (or
any path ending in `.cf2` / `.cff2`) writes it.

Source: the specification text "Common File Format Revision 2. (cff2)"
(PDF dated 1998, kept in the GPL-3.0 CF2DXF converter's repository,
github.com/bikinon/CF2DXF, `spec_cff2.pdf`). From it: the `$BOF`, `V2`,
order block, `MAIN,<name>`, `UM` (metric), `LL` / `UR` limits,
`SCALE,1,1`, then records
`L,pointage,type,aux,sx,sy,ex,ey,nbridges,wbridge` and
`A,pointage,type,aux,sx,sy,ex,ey,cx,cy,dir,nbridges,wbridge`, `END`,
`$EOF`; standard line types 1 cut, 2 crease, 3 perforation, 4 score/half
cut, 40 to 46 and 99 for special rules; pointage in points (1/72 in);
the allowed character set; trailing zeros dropped. The spec writes the
arc direction only as "+/-1". Its sense (1 counter-clockwise from start to
end, -1 clockwise) is confirmed three ways: ArtiosCAD's General Numeric
Controller driver guide (Esko, 2018: its CFF2 example closes a
left-turning quarter arc with 1), the CF2DXF converter's source (it reads
-1 by swapping start and end of a counter-clockwise DXF arc), and
Aspose.CAD's CF2 reader, which draws -1 arcs clockwise (see below).

What PaperFold writes: cut edges type 1, creases type 2 (CFF2 has no fold
direction, so valley and mountain are both 2; `line_types=` maps any key
to another `(type, aux)`), perforations type 3, auxiliary type 0 (rule
sizes are shop specific), pointage 2 (`pointage=` one value or a map; 3 pt
is common for corrugated), no bridges (nicks). Geometry sits directly in
`MAIN`, as in the spec's example; `subroutine=True` puts it in a `SUB`
called once at 0, 0, the way ArtiosCAD-made files do. The order block
names the style and the face the blank is drawn from (`face=` mirrors, as
for DXF).

Verified: `tests/test_export_cff2.py` (grammar, character set, round trip
against the pattern, arc senses, maps, subroutine form) and
`tests/cff2_readback_aspose.py`, which reads the files with Aspose.CAD for
Python (26.11, proprietary, evaluation mode; its CF2 loader is an
independent implementation) in a separate gitignored `.venv-cff2` on
Python 3.13: MAIN limits, every line field by field (pointage, type,
aux, ends, bridges), element counts, line types kept apart in its
rendering, and each arc's sense through its DXF rendering, with a negative
control (the same file with every arc direction flipped is rejected).
Prints `PAPERFOLD-CFF2-ASPOSE-OK` for FEFCO 0201 and the ECMA carton,
both faces, both layouts.

## Grain and flute direction

ECMA marks the board's fibre direction with an MD / CD symbol (ECMA code
p. 6), FEFCO the flute direction with its FD indicator (FEFCO code p. 5);
neither says which way it should run for a style (FEFCO only fixes that
sheet sizes are quoted "1st dimension = along the glue lines", p. 6). So
every style takes it as an input: the ECMA styles `grain=...`, the FEFCO
styles `flute_direction=...`, each `"vertical"` (along y on the drawing),
`"horizontal"` or `"unspecified"` (the default; nothing is drawn). The
FEFCO keyword is added to every FEFCO generator by
`core/grain.with_flute` (and the schema field by `with_flute_param`), so a
new FEFCO style gets it with two lines.

When set, the pattern carries `metadata["grain"]` (`axis`, `kind` MD or
FD) and every exporter shows it as a double-headed arrow on the first wall
(an axis, not a sense): DXF layer `GRAIN` (grey, never a tool layer) plus
the header comment ("grain (FD) vertical on this drawing"), SVG layer
`GRAIN` with `data-grain` / `data-axis`, CFF2 one line of type 46
(dimensions), auxiliary type 3 (arrow heads at both ends, per the spec's
predefined dimension arrows) plus an order block line. Aspose.CAD reads
that CFF2 line back field by field (it leaves dimension lines out of its
own DXF rendering). In FreeCAD, each Box owns a fifth sketch, `Grain`
(grey, `GrainKind`, `GrainAxis`), next to the four line sketches; it is
empty while the direction is unspecified, follows style switches, and the
static `make_box` adds one when the pattern has a grain. Boxes saved
before it existed simply have none. The arrow, not FEFCO's hatched
triangle, is used for FD too.

## Sheet layout (step and repeat)

`core/layout.nest(pattern, sheet_width, sheet_height, gutter=5, margin=10,
common_line=False, head_to_tail=True)` places as many copies of a blank as
fit on a sheet and returns one `FlatPattern` with all of them (every
exporter and the FreeCAD sketch builder take it like a single blank) and
`metadata["layout"]`: count, placements, pitch, yield
(count x blank area / sheet area, and over the area actually used), knife
length. `layout.summary()` gives one line.

Copies sit on a lattice (pitch along x, rows along y, each row staggered),
spaced from the real outline rather than the bounding box: two copies are
apart when, on every scanline across the joining direction, one's extreme
point stays a gutter short of the other's (exact at the outline's
vertices; arcs sampled to 0.02 mm). So staggered rows sink into the notches
of the row below, and with `head_to_tail` the repeating unit is a pair,
the blank and a copy turned 180 degrees as close as the outlines allow,
which nests flaps into flaps (measured: a 0427 mailer 200 x 150 x 60, T 3,
on 1600 x 1200 with common line: 6 blanks either way, but the used area
yield rises from 73.7 % to 80.4 %). Orientations 0 and 90 degrees are
tried unless the blank has a
grain or flute direction (turning it would turn that direction on the
sheet; `rotations=` overrides). The gutter is measured along x between
copies side by side and along y between rows, so a diagonal corner gap can
be a little less.

`common_line=True` sets the gutter to 0 and merges coinciding cut lines:
every straight cut is reduced to the union of the cut segments on its
line, so each stretch is cut once; the report gives the knife length
saved. Example (ECMA reverse tuck 60 x 30 x 120 on 700 x 500): 6 blanks,
54.1 % of the sheet, common line saves 443 mm of knife.

In FreeCAD, select a Box (or a static `make_box` Part) and run **Sheet
layout...**: the task panel takes sheet width and height, gutter, margin,
common line, head-to-tail pairs and whether turning by 90 degrees is
allowed, and reports count and yield live; OK builds one Part
(`fc.layout.make_sheet_layout`) with the line sketches of all copies, a
grey `Sheet` sketch (the sheet edge, not a die line) and read-only
properties `Count`, `YieldPercent`, `YieldUsedPercent`, `KnifeLength`,
`Summary`. Export dieline exports the whole sheet. The layout is a
snapshot; rerun it after editing the Box.

![Sheet layout of a FEFCO 0427 mailer, head to tail with common line](docs/images/sheet_layout.png)

## Specification sheet

`core/spec.py` (pure Python, no dependencies) lays out a dimensioned
sheet and writes it as PDF or SVG: the flat blank to a standard scale with
its line types, chain dimensions between every straight crease across and
along the blank (a label too long for its span moves out to the lowest free
tier above the chain, joined to its span by a thin leader; the room above
and left of the blank grows with the tiers, and the overall dimension sits
beyond them), the overall blank size, a line legend (only the line types the blank uses), the grain or
flute arrow, notes (the face it is drawn from, the grain rule, the
parameters PaperFold marks as unconfirmed) and a title block: style code
and name, box dimensions as the standard gives them, board and caliper,
blank size and area, cut and crease rule length, customer, job and
drawing number, scale, sheet and date.

```python
from freecad.paperfold.core import get_style
from freecad.paperfold.core.spec import write
write(get_style("0426")(300, 200, 100, 3, flute_direction="horizontal"),
      "spec.pdf", board="C flute", customer="Example AB", job="J-1",
      drawing_no="D-0426-1")            # .pdf or .svg
```

`sheet` is `"auto"` (A3 at the largest standard scale that fits, 1:1 to
1:50, else a larger sheet) or `"A4"` to `"A0"`. On A4 the band holds the
line legend and the title block and the notes go on a second page (also on
any sheet whose band cannot hold them): the PDF gets two pages, the SVG
the two pages stacked, and the title block says "page 1 of 2"; `scale=1` with
`sheet="A0"` gives a full size plot. In FreeCAD the *Specification
sheet...* command and `fc.spec.write_spec_sheet(obj, path, **kw)` (works in
FreeCADCmd) use the same code.

Why not a TechDraw page: checked in FreeCAD 1.1.4. Headless, a TechDraw
page computes and `TechDraw.writeDXFPage` works, but the App module has no
SVG page writer and PDF export lives in TechDrawGui, which refuses to load
without the GUI ("Cannot load Gui module in console application"). The
PDF here is PDF 1.4 with vector lines and the standard Helvetica fonts
(not embedded; every reader has them); `qpdf --check` finds no errors, and
pdftoppm renders it.

Text: the PDF writes WinAnsiEncoding, the Latin character set every PDF
reader has for the standard fonts, so Swedish, Norwegian, Danish,
Finnish, German, French and other West European names come out as typed
(å ä ö æ ø é ü ß ç, plus € and ²). Letters outside that set lose their
accent where Unicode allows it (Ș becomes S) and anything else prints as
`?`. The SVG is UTF-8 and keeps every character. Text is placed with
Adobe's Helvetica metrics. Checked by a test that writes a sheet with
Nordic, German and French names, reads it back with `pdftotext` and runs
`qpdf --check` on it (CI installs both; the test skips without them).

![Specification sheet of a FEFCO 0426](docs/images/spec_sheet.png)

## The data model

A `FlatPattern` holds `Panel` polygons that tile the blank (walls, flaps,
glue tab) and `Edge` segments, each a cut, a crease or a perforation.
Creases carry a fold direction (valley or mountain), a target angle and the
two panels they join, so the fold preview can use them directly. The blank
is drawn viewed from the inside of the case, as FEFCO draws every layout,
so a valley crease is FEFCO's `CI` (inward bend) and a mountain is `CO`.
Both current styles bend every crease inward, including an outside joint
tab, so 0201 has only `CI` and the ECMA blank (drawn from outside) only
mountains.
`Edge.fefco_code()` returns `CL`, `SC`, `CI`, `CO` or `PL`.

## Styles

| Code | Name | Checked against | Fold check (defaults) |
|---|---|---|---|
| FEFCO 0200 | Half slotted container | FEFCO code 12th ed. (2022) p. 18; 11th ed. (2007) p. 26 | inside exact (H to the open edge), no unexpected interference |
| FEFCO 0201 | Regular slotted container | 12th p. 18; 11th p. 26; converter tables (below) | inside exact |
| FEFCO 0203 | Full overlap container | 12th p. 19; 11th p. 27 | inside exact for L >= 2W; shorter cases stack the inner flaps |
| FEFCO 0215 | Slotted case with a tuck-in lid and a snap-lock bottom | 12th p. 22 (11th p. 29 too coarse) | inside exact, tuck against the far wall, dust flaps T/2 clear, lock engaged by the tongue length |
| FEFCO 0216 | Slotted case with a snap-lock bottom | 12th p. 23 (11th p. 30 too coarse) | inside exact, lock engaged by the tongue length |
| FEFCO 0301 | Telescope box, tray and lid with corner flaps | 12th p. 32; 11th p. 33 | inside exact, lid walls and flaps T/2 off the body all round, no interference |
| FEFCO 0320 | Full telescope half slotted box | 12th p. 36; 11th p. 36 | lid lands over the body, inside exact |
| FEFCO 0409 | Wrap-around blank with front panel end flaps | 12th p. 47 (default); 11th p. 41 | inside exact, front flap glued outside, no interference |
| FEFCO 0410 | Wrap-around blank | 12th p. 48 (default); 11th p. 41 | inside exact, front flap glued outside, no interference |
| FEFCO 0421 | Folder with double end walls and plain tuck-in lid | 12th p. 51; 11th p. 43 (unclear) | inside exact, two tabs through two slots per end, no interference |
| FEFCO 0426 | Folder with double front wall, eared end walls, tuck-in lid | 12th p. 53 (default, three tabs); 11th p. 44 (two) | inside exact, front ears between the front panels, no interference at all |
| FEFCO 0427 | Folder with double end walls (mailer) | 12th p. 53 (default, two tabs per end); 11th p. 44 (one) | inside exact, tuck ears inside the lid flaps, no interference at all |
| FEFCO 0427.1 | Two-piece folder with double end walls and tuck-in lid | 12th p. 53 (vector paths) | inside exact, lid piece wall T outside the body's rear wall, its ears outside the body's, no interference at all |
| FEFCO 0601 | Rigid box, body with lid and two end pieces | 12th p. 82; 11th p. 57 | inside exact, end pieces inside the flaps, ledges under the lid, no interference |
| FEFCO 0711 | Crash-lock bottom case | 12th p. 92 (default cut details); 11th p. 61 | inside exact; the L flaps' interlock is an expected overlap |
| ECMA A01.01.00.00 | Sleeve | ECMA code p. 19, closures pp. 17 to 18 | inside exact, open both ends (inside length = H) |
| ECMA A10.10.03.03 | Glued end (seal end) carton, full overlapping flaps | ECMA code p. 20, closures p. 18, coding p. 17 | inside exact (3T height allowance in inside mode), three layers at each end, only the glue flap ends under panel 4's dust flaps (expected) |
| ECMA A20.20.01.01 | Straight tuck end | ECMA code p. 24, coding p. 17 | both tucks land in panel 3 |
| ECMA A20.20.03.01 | Reverse tuck end | ECMA code pp. 6 to 8, 17, 25 | tucks land in panels 3 and 1 |
| ECMA A20.21.03.03 | Tuck end with hanging tab (euro slot) | ECMA code p. 25 (600 dpi), pp. 17 to 18, options p. 88 | as A20.20.03.01; folded tab half behind the tab, clear of the lid |
| ECMA A55.20.01.03 | Lock bottom (snap lock) carton, tuck top | ECMA code p. 27 (400 dpi), closures p. 18, coding p. 17 | tuck lands inside; tongue under panel 3's flap one tongue length; no interference |
| ECMA A60.20.00.03 | Crash-lock bottom carton, tuck top | ECMA code p. 29, coding p. 17 | tuck lands in panel 1; interlock expected |
| ECMA B20.01.00.50 | Tray with nib-locked fold-over ends and tuck-in lid | ECMA code p. 39 (vector paths, 600 dpi), coding pp. 34 to 35, dimension rule p. 7 | inside exact in both modes; end wall, corner flaps, fold-over touch in order; nibs reach the base's outer face; tuck lands inside the front wall; no interference |
| ECMA B40.22.00.61 | Collapsible glued tray with hinged cover tray | ECMA code p. 42 (vector paths, 400 dpi blank and 3D), coding pp. 34 to 35 | inside exact in both modes; squares flat on the panels they are glued to; cover walls one caliper outside the body's; only the triangles' corners on their creases (expected) |
| ECMA B40.20.00.00 | Glued four-corner tray | ECMA code p. 41, coding pp. 34 to 35 | corner flaps glued inside the end walls, no interference |

Two editions of the FEFCO code were read, both FEFCO's own PDFs: the
"International Fibreboard Case Code", 11th edition (2007),
fefco.org/sites/default/files/documents/FEFCO_Codes_of_Designs.pdf, and
the "FEFCO Code, Design style library for corrugated board products",
12th edition (2022, 145 pages, vector drawings), found on a converter's
site as kindermann-wellpappen.de/downloads/2022-04-21_FEFCO%20Code_WEB_unprotected.pdf
(local copies in `.refs/`, gitignored; neither is in the repository). The
12th edition is the default wherever the two differ; see "FEFCO Code
editions" below. FEFCO's drawings are
generic: they give the topology (which panel carries what, the labels L,
B, H, 1/2 B) and the line types, not proportions, so every other number is
first-principles geometry or an unconfirmed parameter, as listed below
and in each style module's docstring. Fold previews at 0, 50 and 100 %:
`renders/styles/fold_<code>_<pct>.png` (from
`tests/freecad_gui_styles.py`; README images in `docs/images`).

### FEFCO Code editions

Every style page of the 12th edition (2022) was compared with the 11th
(2007) at 110 to 330 dpi. Common to all: the width is now called **W**
(the 11th edition said B; the FEFCO field labels here now read "Width
W"), drawings are vector, creases drawn red, and the line type symbols
(p. 4) add tape and tear-away lines, which no style here uses. Joints may
sit left or right of any panel (p. 5), so a mirrored layout is the same
style. Per style:

| Style | 12th vs 11th edition | What changed here |
|---|---|---|
| 0200, 0201, 0203 | same layout and flap sizes (1/2 W; 0203 W), tab at the left of the first L panel in both | nothing |
| 0301 | same: body flaps on the end walls, lid flaps on the long walls | nothing |
| 0320 | panel order L, W, L, W with the tab at the left (11th: W, L, W, L, tab right); same box | nothing (a mirror of the drawing) |
| 0409 | erection M/A (was M); lid and its front flap drawn longer than the base, their end creases outside the base's | `edition` (default "2022"): erection M/A, `lid_end_offset` 2T (end flaps then hinge right over their place outside the end walls) |
| 0410 | end flaps on the front panel, none on the lid's front flap ("v"), lid longer as for 0409; the 11th edition's drawing, as read before, had them the other way round | `edition` "2022": front panel end flaps, plain front flap, lid offset 2T; "2007" keeps the old blank |
| 0421 | the 11th edition's end walls were unreadable, the 12th settles them | built from the 12th edition, ear lead-ins as drawn |
| 0426 | three lock tabs and slots (11th: two) | `lock_tab_count` (auto 3 for "2022", 2 for "2007"), tabs at 0.21, 0.5, 0.79 L |
| 0427 | two locking tabs and slots per end (11th: one); ears with a lead-in at the tip; lid side flaps about H deep with rounded corners (11th: half H, tapered); 0427.1 (two-piece variant) is new, built as its own style | `lock_tab_count` auto 2 for "2022", 1 for "2007"; `lid_flap_shape` "auto" = rounded for "2022", tapered for "2007" |
| 0601 | the 12th edition settles the end pieces | built from the 12th edition (no change) |
| 0711 | drawn mirrored (L, W, L, W, tab on the first L); notch chamfer the full notch depth, shallower lead-in, L flap outer side tapered, W flap free-edge corners rounded | `edition` "2022": cut-detail profile `fefco2022`; panel order kept |
| 0215, 0216 | 12th pp. 22 to 23: clean vector drawings of the snap-lock bottom (the 11th edition's were too coarse; no hooks, a notch and a tongue) | built from the 12th edition |

Old behaviour stays reachable: `edition="2007"` gives exactly the blanks
the earlier versions made (checked edge for edge against the previous
commit for 0409, 0410, 0426, 0427, 0711), and the single parameters
(`lock_tab_count`, `lid_end_offset`, the crash details) can be set on
their own.

### Documents saved by older versions

Opening a document saved before an option existed keeps the blanks it was
saved with. A missing property dates the document, and for each option
whose default would change a saved Box's blank, `core/legacy.py` sets the
value the older version effectively used: `Edition` "2007" (0409, 0410,
0426, 0427, 0711), `TuckCorners` "round" (0421), `TuckEars` "no" (0427),
the crash-lock cut details off (0711, ECMA A60.20.00.03; explicit values
with Auto off, nick = corner clearance), the older ECMA tuck end dust
flap and seam clearances (explicit values) and `TuckCorners` "cut" on
0215. That last change reuses a property 0421 and 0427 already had, so
its absence cannot date a document; a Box now carries a hidden
`PaperFoldFormat` number (absent = 0), and later steps are keyed by it:
format 2 turns the ear lead-ins off (0421, 0427, 0427.1; explicit 0) and
the 0711 B flap corner radius (explicit 0) for documents saved before;
format 3 sets `LidFlapShape` "tapered" on 0427 and 0427.1 (the half-height
tapered lid side flaps, whose auto rules still follow H); format 4 turns
`JointGapAuto` off on the FEFCO slotted cases (0200, 0201, 0203, 0215,
0216, 0320, 0711; the stored 3 mm stays) and keeps a 0203's inner flaps
full length where the new cap would shorten them. New Boxes get the current
defaults. Switch `Edition` to "2022" (or turn an option's Auto back on) to
take the newer drawing. Options added without a geometry change
(`grain`, `flute_direction`) need nothing. A 0427 saved with an explicit
`LockTabCount` other than 1 keeps it (Auto off).

A Box saved with W > L on a slotted case (0200, 0201, 0203, 0216, 0320,
0711), which format 4 made an error because its inner flaps overlapped,
reopens with the blank stored in the document instead of an error state.
Its read-only `Status` property and the report view say why and how to
fix it ("Swap Length and Width to rebuild the Box"); once the values
build again the Box rebuilds and the warning goes. Any other Box the
current version cannot rebuild on reopening is kept the same way, with
the generator's error in the warning.

Checked against real old documents: `tests/data/legacy_<commit>.FCStd`,
saved by FreeCAD running ten older commits (`tools/make_legacy_fixtures.sh`
makes them from git worktrees), 340 Boxes over every style each version
had (two of them W > L slotted cases kept as saved). `tests/test_legacy.py` (pure Python, reads Document.xml) and
`tests/freecad_legacy_check.py` (FreeCAD: open, recompute, compare with
the saved PatternJSON, switch to 2022, resave and reopen) both find every
blank unchanged edge for edge; with the legacy step disabled both fail.
The one difference allowed: an outside 0201 joint tab saved before the
fold preview had a mountain joint crease (a bug: it folds the tab away
from the case); it reopens as a valley, same lines. `test_option_snapshot`
fails when an option is added to an existing style, as a reminder to
decide whether it needs a legacy step.

**0200**: 0201 without top flaps; flaps 1/2 B on one end (`open_end`).
Height allowance T (one closure stacks, the other end is a plain edge).

**0203**: all flaps B long, as drawn. The second outer flap is folded last
and lies one caliper further out (`fold_layer` 1.5); when 2 x flap length
exceeds L + allowance - T the inner flaps overlap too and the second one
lies one caliper further in, which the check shows as T less inside
height at each end. `flap_length`, `inner_flap_length` override.

**0320**: two 0200 blanks in one pattern, the lid drawn above the body
with its flaps on top. Lid inside = body outside + `lid_clearance`
(**unconfirmed**, default T total); `lid_height` is FEFCO's h (default
H, full telescope as drawn); the lid's glue tab goes outside by default
(inside, it would sit between lid and body; the check shows it running
into the body wall with no clearance). The fold preview folds both blanks
and then moves the lid onto the body (stage `assemble`).

**0301**: p. 33 read at 500 dpi. Two trays: in the body the end walls
carry the corner flaps (the 3D sketch shows a flap edge inside the rear
wall, so they fold inside the side walls); in the lid the long walls
carry them, folding inside the lid's end walls. Each tray is the ECMA
B40.20.00.00 builder (same topology) mirrored to FEFCO's inside view with
inside dimensions (allowances T, T, T/2); the lid blank is turned so L+
runs across, as drawn. Lid inside: B + 2T + clearance across (its long
walls meet the body's), L + 4T + clearance between its end walls (its
corner flaps lie between them and the body's end walls). Lid height H+
defaults to H; the lid's top rests on the body's walls. Unconfirmed:
`lid_clearance` (T), flap reach (as drawn: the wall height, at most half
the wall the flap lies on less T).

**0409 / 0410** (wrap-around, shared `styles/_wrap.py`; the 12th
edition's changes are in the editions table above): front panel,
base, rear wall, lid and the lid's front flap across, end flaps on each
along L (0409 also on the front panel). The base's end flaps are the end
walls; the 3D sketches show the rear wall's end flaps folded in before the
end walls rise and the lid's end flaps outside, so the layers at each end
are, inside to outside: inner end flaps (rear, and 0409's front) -1,
end wall 0, front flap's end flaps +1, lid's end flaps +2; the front flap
is a glue flap outside the front panel. Allowances L 3T, B T, H T; end
walls and front panel H - T (under the lid); end flaps T short of the
creases they would run into. Unconfirmed: the end flaps' reach (H as
drawn, capped so they cannot meet: 0409's front and rear inner flaps
share the end, (B - 2T)/2 each), the front flap length (H - 2T).

**0427**: front wall, base, rear wall, lid and rounded tuck across;
double end walls (outer panel, 2T rim, inner panel with a locking tab in
a slot at the base crease); ears on the front and rear walls; lid side
flaps. Layers in each end wall from outside: outer panel, ear (T in),
inner panel (2T), lid side flap (3T), so the allowances are L 5T, B T,
H T, the outer end panel is H - T (the lid rests on the rim) and the inner
panel H - 1.5T plus a T long tab; slot 3T deep and T wider than the tab.
Unconfirmed: ear length (B/2 - T), lid flap length, taper and corner
radius (see below),
tuck length (H - 2T, FEFCO draws it nearly full depth) and corner radius,
locking tab width (min(0.3 B, 40)). `lock_tabs="no"` drops tabs and slots.
Tuck ears (`tuck_ears="yes"`, the default): on p. 44 the tuck column runs
past the lid's end creases, which continue across it as creases, with a
rounded part beyond each one; so the tuck carries an ear at each end that
folds in along the end wall, and tuck plus ears read as the drawing's near
semicircular end. Each ear starts T under the lid crease (clears the lid),
reaches `tuck_ear_length` along B (default the ear's depth, at most
B - 2T) and has its far lower corner rounded with `tuck_ear_radius`
(default the reach: a quarter circle). Folded, the ears lie one caliper
inside the lid side flaps (`fold_layer` -1, layer -4 from the outer end
panel), so the clear length near the front top is L - 4T; the negative
control (ear on the lid flaps' layer) shows the interference.
`tuck_ears="no"` gives the plain rounded tuck (`tuck_corner_radius`).
Ear lead-in (12th edition, p. 53 and p. 51 for 0421, read from the vector
paths): where the ear's base-side edge passes the outer end panel's top,
it steps back to 0.1 H from the base crease and slants out to the tip,
which ends `ear_lead_in_width` from the base crease (0.2 H on 0427 and
0427.1 over the last quarter of the ear, `ear_lead_in_depth`; 0421 0.15 H
over the last third), so the ear slides past the base into the end wall.
The 11th edition's ears are plain (`edition="2007"`: width 0); a width of
T or less gives the plain ear. The lid piece's ears on 0427.1 are drawn
plain and stay so.
Lid side flaps (12th edition, p. 53, measured on the vector paths of both
0427 and 0427.1): about H deep from their own crease (21.40 pt against a
21.40 pt wall on 0427), the sides slanting in 0.18 of the depth, the free
corners rounded with a radius of 0.15 of the depth, tangent to slant and
free edge (exact arcs in the outline). `lid_flap_shape="rounded"` gives
that with depth H + allowance - T, so folded (layer 3T in, inside the
inner end panel) the tip stops T/2 above the base's inside face;
`"tapered"` gives the 11th edition's half-height flaps (taper 0.35 of the
depth, square corners); `"auto"` (default) follows `edition`.
`lid_flap_corner_radius` overrides the radius on either shape. Kept from
the earlier model: the flaps hinge on the end crease line (the drawing's
crease sits about 3 pt further in, the layer offset this model puts in
`fold_layer`), and the small relief nicks at the hinge ends are not cut.

**0427.1** (new in the 12th edition, p. 53, read from the page's vector
paths with `pdftocairo -svg`): two blanks. The body is 0427 without the
lid: base W x L+, a wall H on each long side with an ear at each end, and
the double end walls with two locking tabs each. The lid piece is a rear
wall H with an ear at each end, the lid W+ with rounded side flaps (as
0427's, about H deep) and
the tuck with ears. The drawing puts the lid piece's ear creases between
the base's end creases and the body walls' ear creases, so its rear wall
stands outside the body's rear wall and its ears go into the end walls
outside the body's ears: nothing is glued, the end walls hold the lid
on. Layers in each end wall from outside: outer panel, lid piece ear (T
in), body ear (2T), inner panel (3T), lid side flap (4T), so the rim is
3T, the slots 4T deep and the length allowance 7T (the drawing's L+).
The lid piece's wall and lid end T in from the end creases, the body's
walls 2T in (the wall ends clear the lid piece's ears); the body's rear
wall is H, one caliper short of the front wall, so its top edge stays T/2
under the lid; the lid depth is W + T (the drawing's W+), so the tuck
lies one caliper inside the front wall as on 0427. Unconfirmed as 0427,
plus the lid piece's ear reach (min(0.35 (W + T), ear length), drawn
about 0.35 W). Negative controls in `tests/test_fefco_0427_1.py`: either
ear on the next layer in, the lid flaps a layer out, a full height rear
wall.

**0426**: the 0427 construction turned through 90 degrees, read from
p. 44 at 500 dpi. Across: inner front panel with two lock tabs on its
free edge, 2T rim, outer front panel, base, rear wall, lid, tuck with
rounded corners; along L at each end of the base an end wall as wide as
the base, with an ear on each side crease; the lid's side flaps are
rounded, the corner on the tuck side with the larger radius. Layers in
the front wall from outside: outer panel, front ear (T in), inner panel
(2T), so the inner panel and its lock tabs hold the ears; the rear ears
lie T inside the single rear wall. Allowances L T, B 3T, H T; front
column, rear wall and lid T short of the base's end creases (so the lid's
side flaps hinge T inside the end walls and lie right against them); end
wall and outer front panel H - T, inner front panel H - 1.5T plus a T
long tab into a 3T slot at the front crease; lid depth B - 3T (the tuck
lies against the inner front panel). Where the model departs from the
drawing: ears T short of the end wall's top (the front ears pass T/2
under the rim; FEFCO draws them flush), tuck 2T short of each lid end
(FEFCO draws it as wide as the lid; full width it would hit the side
flaps), slots from the crease into the base (FEFCO draws them straddling
the crease). Unconfirmed: ear reach (front L/2 - T; rear the same but at
most H + T, since on the blank the rear ears must stop short of the lid
flaps, which is also why FEFCO draws them shorter), lid flap length
(H - 2T) and corner radii (0.4 and 0.6 x flap length), tuck length
(H - 2T) and corner radius (0.45 x tuck length), lock tab width
(min(0.12 L, 40)) and position (centre 0.16 L from each end). The check
reports the side flaps' "dust flap clearance" as -T/2: they run to the
tuck crease beside the tuck, not behind it, and nothing overlaps.

**0421**: built from the FEFCO Code 12th edition (2022, p. 51, read at
900 dpi), whose vector drawing settles what the 11th edition's (p. 43)
left open: the end walls' edges run on the base's wall creases (no lugs),
the inner end panel has two locking tabs into two slots, and the lid has
no side flaps; otherwise the layout is 0427's (p. 53 of the same edition).
So it is the 0427 builder without lid side flaps and tuck ears, with
`lock_tab_count` 2 (tabs centred a quarter of B from each wall, read off
the drawing; 0427 gained the same option). The tuck as drawn
(`tuck_corners="cut"`, default): about half the wall height deep, its
sides slanting in from the hinge ends at about 16 degrees and rounded
into the free edge, which starts half the tuck depth in from each end
(`tuck_corner_inset`, fillet `tuck_corner_radius` 0.27 x tuck depth;
measured at 660 dpi). `tuck_corners="round"` gives the earlier rounded
rectangle H - 2T deep. Kept from first principles: the hinge starts 3T in
from each lid end (FEFCO draws it the full lid length; there the tuck
would run into the inner end panels). Unconfirmed: as 0427, tab width
min(0.2 B, 30). Where to read it: the 12th edition is on a converter's
site (kindermann-wellpappen.de, "2022-04-21_FEFCO Code_WEB_unprotected.pdf");
not kept in the repository.

**0601**: from the 12th edition, p. 82 (blank at 600 dpi, 3D sketch at
900 dpi), which settles the two questions the 11th edition left open: the
near end is drawn as a three-sided frame with mitred corners round a
recessed panel, so the body's end flaps lie outside the end pieces; and a
horizontal band along the top of both end walls and the front wall shows
the end pieces' strips and the front wall's strip folded inwards as
ledges under the lid. Three blanks (body, two end pieces W x H with a
45 degree cornered strip), assembled in the fold preview (`pieces`, stage
`assemble` before the end flaps close). First principles: walls W + T
apart, rear wall H + T, end pieces one caliper inside the flaps (body
L + 3T), front ledge one caliper under the lid (front wall T lower), end
ledges one more below; flaps start T from each corner crease and stop T
short of the wall tops; the front ledge stops T short of each end
(deviation: drawn full length). Unconfirmed: flap and ledge depths
(min(0.15 x wall height, 30)). Negative controls: end piece in the flaps'
plane, front ledge raised into the lid.

**0215 / 0216** (snap-lock "1-2-3" bottom, shared `styles/_snaplock.py`):
from the 12th edition's vector drawings (pp. 22 to 23 at 330 dpi), which
settle what the 11th edition's left open. Panels L, W, L, W from the
joint (tab on the first L panel, `joint_panel` fixed). Bottom: the first
L flap is a full-depth rectangle with a notch in the middle of its free
edge; the second L flap tapers from the full width at the crease to a
tongue in the middle, as long as the notch is deep and a little narrower;
each W flap is full depth only on the half towards the second L panel,
the other half cut back by a slant from the corner. All four flaps are
drawn the same depth, about 0.63 W. Closing, "1-2-3": the W flaps first
(outermost, `fold_layer` +1), the first L flap over them (0), the second
L flap last and innermost (-1) with its tongue pushed under the first.
First principles from the proportions: with L flap depth = W/2 + tongue
length (0.625 W) the tongue's shoulders sit exactly on the notch's bottom,
so the neck passes through the notch and the tongue reaches one tongue
length under the first flap; `_snaplock.lock_report()` measures that in
plan (the slab model keeps the second flap flat on the inner layer, so the
tongue's dip under the first flap is not seen as interference). Notch
= tongue + 2T. 0216's top is 0201's (1/2 W flaps); 0215's is a lid on the
first L panel with a tuck that goes down inside the second L panel (lid
depth W + allowance - T: tuck against the wall), dust flaps on the W
panels T/2 under the crease line and T/2 clear of the tuck, nothing on the
second L panel. Allowances T, T, 2.5T (bottom 1.5T thick inside).
The tuck's corners are rounded as drawn (`tuck_corners` "round", radius
0.25 x tuck length, about what the drawing shows; exact arcs in the cut);
"cut" gives the 45 degree cuts (0.3 x tuck length) of the first version,
and documents saved before keep them. Unconfirmed:
every proportion (tongue 0.125 W long and 0.36 L wide, W flaps' tongue W/2
with the shoulder at 2/3 depth, dust flaps 0.36 W, tuck 0.15 W).
Negative controls: second L flap on the first's layer, a W flap on the L
layer, a lid one caliper too deep.

**A20.20.01.01**: the reverse tuck generator with the bottom closure on
panel 1 (former code A2320); same clearances and unconfirmed parameters.

**Crash-lock bottom (0711, A60.20.00.03)**: shared builder
`styles/_crashlock.py`. Long-side ("L", ECMA A) flaps carry a 45 degree
crease from one wall corner and a notch near the middle; the part on the
corner side of the crease and notch (the glue area) is glued to the
neighbouring short-side flap, which makes the bottom erect itself. First
principles: the diagonal lies on the 45 degree line through the wall
corner (the four hinges meet in one point, so the bottom folds flat with
the tube), it is flat (angle 0) when erected and outward in the
knocked-down tube (CO from the inside), so the glued short-side flaps lie
on the inner layer (`fold_layer` -1/2) and the long-side flaps on the
outer (+1/2): height allowance 2T as 0201. The default notch position puts
the two notches side by side at the middle and makes the short-side flap
as deep as the glue area is wide, as both drawings show. The two
long-side flaps interweave at the notches, which flat slabs cannot model,
so their overlap is reported as expected. Unconfirmed: long-side flap
depth (0.75 B), notch width, short-side flap taper. FEFCO draws the
diagonal with a short-dash line matching no p. 5 symbol exactly (closest
PL); it is a crease here. 0711 takes its body and top flaps from the 0201
builder (panel order B, L, B, L as drawn; glue tab on the first B panel,
where FEFCO draws it on the last L panel: same seam corner). A60.20.00.03's
top closure is the reverse tuck end's bottom closure (tuck on panel 3)
reflected to the top, so its clearances carry over; its diagonals are on
the A panels' right-hand corners, the mirror image of 0711's, because
ECMA draws the outside.
Cut details as both drawings show them (FEFCO p. 61 read at 800 dpi,
ECMA p. 29 at 900 dpi), each a parameter: `crash_corner_nick` (the
diagonal starts as a cut from the corner and becomes a crease this far
along; the glue area's corner is cut off square to the diagonal),
`crash_notch_chamfer` (45 degrees on the glue side of the notch at the
free edge), `crash_lead_in_width` / `crash_lead_in_depth` (the notch's
other side slants out to the free edge to guide the other flap in) and
`crash_l_flap_taper` (outer side set back at the free edge) and
`crash_b_corner_radius` (the B flap's two free-edge corners rounded; the
12th edition draws a radius of 0.066 x the B flap depth, read from the
page's vector paths: 1.94 pt on a 29.26 pt flap; the 11th edition and
ECMA draw them sharp, so it is 0 there). Defaults are
proportions read off each drawing: FEFCO nick 0.13 x flap depth, chamfer
0.45 x notch width, lead-in 1.05 x 0.45 notch widths, no taper; ECMA nick
0.16 x depth, chamfer the full notch depth (it continues the diagonal),
lead-in 45 degrees one notch width each way, taper 0.1 x depth. Setting the
nick to the corner clearance and the rest to 0 gives the plain outline.
They only take board off the L flaps; the fold check is unchanged.

**A10.10.03.03** (seal end, ECMA p. 20): the sleeve's four panels and
glue flap, with a flap on every panel at both ends, closure 10 "full
overlapping", the last closing flap on panel 3 (03.03), erection A. Each
end closes in three layers: dust flaps on the B panels innermost (one
caliper in), panel 1's flap at the end crease, panel 3's flap one caliper
out. Panel 3's flap covers the whole end (depth B), panel 1's is B - T
deep (stops T/2 short of panel 3's inner face) and T in from the panel 2
side, 2T from the glue seam; dust flaps T in from the side walls, depth
min(B, (A - T)/2). Inside mode: allowances T, T, 3T. ECMA draws the glue
flap on the left (panels A, B, A, B); here the layout is the sleeve's
(B, A, B, A, glue flap right), its mirror image with the same panel
numbers. Unconfirmed: the three flap depths (ECMA draws all about B).

**A55.20.01.03** (ECMA p. 27, 400 dpi): closure 55 "self locking
enveloppe" at the bottom, last closing flap on panel 1; tuck top on panel
3. Body and top closure are A60.20.00.03's (the reverse tuck end's bottom
closure reflected to the top; `tuck_top_body()` now shared). The bottom
is the FEFCO 0215 / 0216 snap lock (`_snaplock`): panel 3's flap notched,
panel 1's tapering to a tongue that goes under it, the B flaps full depth
on the half next to panel 1. Layers B flaps +1, panel 3 0, panel 1 -1,
flaps T in from the corners. Proportions read off the drawing (B 147, A
197 units): tongue 0.3 B long and half the A flap wide, A flaps B/2 +
tongue deep (the drawing's 0.82 B, the same rule as FEFCO's), B flaps
0.67 B. Deviations: the B flaps' round hook is drawn here as a straight
shoulder and the tongue's corners are square.

**B40.20.00.00**: base A x B, four single walls H, a corner glue flap at
each end of the two A walls (40 "glued tray with 4 single walls", 20
"glued corner/panel, not webbed"). The flaps turn round the corner and
lie one caliper inside the end walls (the ECMA sketch shows their edges
inside). First principles: end walls T short of the side creases at both
ends (`end_wall_clearance`), flaps T short of the base crease line
(`glue_flap_clearance`), `dimensions="inside"` adds T, T and T/2 (open
top). Unconfirmed: corner flap length (min(0.75 H, B/2 - T)). Fold order:
side walls, corner flaps, end walls (`metadata["stages"]`). The GUI render
turns the tray over (`Placement`) because it folds away from the printed
side.

**B20.01.00.50** (ECMA p. 39, read from the vector paths): 20 tray with
fold-over end walls, 01 "locking flaps system with fold over ends with
nib locks", 00 no dust flaps, 50 "tuck in flap cover system". Layout as
drawn: base; front and rear walls with a corner flap at each end; end
walls H with a fold-over panel H beyond a single crease, its free edge
tapered and carrying two nibs (B/5 wide at 0.3 and 0.7 B, as drawn) that
go into two slots along the base's end crease; the lid on the rear wall,
as deep as the base, with a short tuck (0.25 H) whose corners are rounded
to its full depth; no lid side flaps. p. 7 puts A along the hinge of the
flap that closes last, so A runs along the lid hinge here; p. 39's
drawing letters them the other way round, and the p. 7 rule is followed.
First principles: layers end wall 0, corner flaps -1, fold-over -2 (it
turns 180 degrees over the rim, `fold_layer` +2 relative to the end
wall); end walls, fold-overs and corner flaps stop T under the lid (end
wall H - T, fold-over H - 2T, so its edge is T/2 above the base), nibs
1.5T long reach the base's outer face through slots 3T deep and T longer
than the nib; tuck 3T short of each end, lid depth B - T;
`dimensions="inside"` adds 5T, T, T. Deviations from the drawing: the
walls stop T under the lid (drawn flush), the slots are rectangles (drawn
with 45 degree ends, straddling the crease less deeply), the tuck stops
3T short of the lid's ends (drawn full width). Unconfirmed: corner flap
reach (min(H, B/2 - T); drawn H on a base whose B is 2H) and slant
(0.27 H), fold-over taper (0.125 H, capped for tall trays), nib size,
tuck length and radius. Negative controls in the test: fold-over on the
corner flaps' layer, corner flaps on the end wall's or the fold-over's
layer, the base without slots (the nibs run into it).

**B40.22.00.61** (ECMA p. 42, read from the vector paths): 40 glued tray
with four single walls, 22 "glued corner/panel, not webbed, downfoldable
inwards", 00, 61 "complete flap cover 2 point preglued". One blank in
three columns (H, A, H): body front wall, base, rear wall, cover and the
cover's front wall down the middle; at the sides the body's end walls
(one 45 degree diagonal crease from the front corner), the cover's end
walls (diagonals from both corners) and H x H squares on the three walls'
ends. Read with the codes and the 3D sketch: the front squares are glued
to the triangles their end walls' diagonals cut off (the end walls fold
down inwards, a collapsible corner); the rear wall's squares are glued to
the cover end walls' rear triangles (the two preglued points), so opening
the cover folds its end walls along those diagonals; closed, the cover's
walls hang outside the body's. First principles: body front and end walls
H - T (the cover rests on the rear wall), cover A + 4T by B + T with H
walls, so its front wall lies one caliper outside the body's and its end
walls two (rear and cover squares between them and the body's end walls,
front squares inside the body's); squares T clear of the crease at their
hinge end and T under the cover. The diagonals are 0 degree creases
closed, which needs B >= 2H (the cover's two diagonals) and B - 2T >= H -
T; taller trays raise a clear error. The fold check shows a tiny overlap
where each triangle's corner touches the crease of its own wall (the slab
model splits one board there); it is listed as expected. Unconfirmed:
the squares' reach (min(H, B/2 - T); drawn H). The fold report now names
each glued square's own target (`glued_to`), not just the nearest panel.

**A01.01.00.00** (sleeve): closures 01 "without flaps" at both ends.
Panels B, A, B, A from the left as drawn, glue flap on the right hand A
panel (panel 1, numbering from the glue seam) lying inside panel 4. H is
the tube length (no allowance in either mode). Unconfirmed: glue flap
width and taper, joint gap (as the tuck end cartons). The fold check now
measures a tube open at both ends along the walls (it reported nan).

**A20.21.03.03** (hanging tab): top closure 21 "tuck in flap closure
system with extended back panel"; the code's 4th pair names panel 3 as
the one carrying the extended back panel (p. 17). Read from p. 25 at 600
dpi: body, lid, tucks and dust flaps exactly as A20.20.03.01 (top tuck on
panel 1, bottom tuck on panel 3), panel 3 running on above the top crease
as a tab with a crease at the lid's tuck crease height and two euro slots
mirrored about it, i.e. a double walled tab (option 62; `header_walls =
"single"` gives option 61). The tab's upper half folds towards the inside
(both faces show the printed side), lies one caliper behind the lower half
and is `header_fold_clearance` (T) shorter so it clears the closed lid
(with 0 the check finds it in the lid). The top crease line crosses the
tab's root as drawn, kept as a crease that stays flat (0 degrees).
Unconfirmed: tab height (35 mm) and the euro slot (30 mm long, 7 mm arms,
12 mm centre hole, centre 0.4 x tab height from the fold): vendors call
the euro slot standardised, but no dimensioned standard was found
(search 2026-11-29). All reverse tuck end options apply.

## FEFCO 0201 numbers and where they come from

| Value | Default | Source |
|---|---|---|
| Dimensions are inside L x B x H, measured from crease centres | | FEFCO International Fibreboard Case Code, 11th ed. (2007), "Case dimensions" |
| All flaps equal; outer flaps half the width, meeting in the centre | `(W + width_allowance) / 2` | Fibre Box Association, "Box Styles Basics" (2014); PMMI B155-TR2.1-2018 |
| Length and width score allowance | T (one caliper) | Atlantic Packaging, "How to Measure a Corrugated Box"; OfficeMax NZ carton guide (agreeing tables) |
| Depth score allowance | 2T | same two tables |
| Flap gap | 0, allowed up to 6.4 mm, never overlapping | PMMI B155-TR2.1-2018, 5.2 |
| Gap at manufacturer's joint (free panel shortened by it) | max(3 mm, 0.75 T), range 3 to 12.7 mm | PMMI B155-TR2.1-2018, 5.1.2 (3 mm); 0.75 T is geometry (the free end's mid-plane clears the other wall's face) |
| Slot width | T | **unconfirmed**, no public figure found |
| Glue flap width | 32 mm | **unconfirmed**; one customer spec (Snap-on) asks 31.8 to 34.9 mm single wall, 38 to 44 mm double wall |
| Glue tab end taper | 10 mm | **unconfirmed**, cosmetic choice |

FEFCO itself says only that dimensions are measured "bearing the thickness
of the material in mind" and gives no numeric allowance; B155-TR2.1 says the
allowance depends on flute, board grade and score pattern. The converter
tables give, as score-to-score minus inside: E flute 1/16, 1/16, 1/8 in;
B flute 1/8, 1/8, 1/4 in; C flute 3/16, 3/16, 3/8 in (Atlantic), and
B 3, 3, 6 mm; C 4, 4, 8 mm (OfficeMax), which is the one caliper, one
caliper, two calipers pattern used as the default. Every allowance is a
keyword argument, so a converter's own table can be used instead.

The half-width rule is applied at the crease centreline (the outer flap
spans from the wall's mid-plane to the box centre), which is why flaps are
half the score-to-score width rather than half the inside width. This is
geometry, not a quoted figure.

## ECMA A20.20.03.01 numbers and where they come from

Source: *The ECMA Code of Folding Carton Design Styles*, revised edition
September 2009, published by ECMA as "ECMA Codes EN 2022" (PDF on
ecma.org). Page numbers are that PDF's.

| Value | Default | Source |
|---|---|---|
| Code: group A, tuck closures (20) both ends, bottom tuck on panel 3, top on panel 1, panels numbered from the glue seam | | Group A matrix, p. 17; layout p. 25; former code A2120 in the conversion table |
| A x B x H measured crease centre to crease centre, on the flat blank | panels A, B, A, B | p. 6 |
| A parallel to the hinge of the flap that closes last (the lid), H between the side flap creases | | p. 7 |
| Drawn printed side up (outside), so inward folds are mountain folds | | p. 8 |
| `dimensions="inside"` adds one caliper per panel | T | geometry (wall mid-plane) |
| Dust flap hinge relief, plain end | T | geometry: clears the wall's inner face by T/2 |
| Dust flap hinge relief, tuck end | 2T | geometry: the tuck lies one caliper inside that wall; clears it by T/2 (checked with the fold preview) |
| Tuck flap narrower than lid, plain side | T | geometry, same argument |
| Tuck flap narrower than lid, glue seam side | 2T | geometry: the glue flap lies one caliper inside panel 4 (default since 2026-11-28, found by the fold check) |
| Lid depth | B - T | geometry: tuck flap lies one caliper inside panel 3 |
| Lid crease beyond the side flap crease | T | geometry: lid closes over the dust flaps |
| Tuck flap length | min(max(B/2, 10), 0.4 H) | **unconfirmed** |
| Tuck corner radius | 0.4 x tuck length | **unconfirmed** |
| Dust flap length | min((A - T)/2 - T, B) | **unconfirmed** (the first term is the most that does not collide) |
| Dust flap taper at the tip | 0.25 x hinge length | **unconfirmed** |
| Glue flap width, end taper | min(15, B/2), 0.3 x width | **unconfirmed** |
| Free panel shortened by (joint gap) | T | **unconfirmed** |

ECMA's drawings "show generic diecut blanks. Only the main cutting and
creasing lines, and some critical details are shown" (p. 8), so only the
topology (which panel carries which flap, which way the dust flap slants)
comes from them.

No dimensions or drawings were taken from pattern books.

## Robustness sweep

`tests/robustness.py` runs every style over random L / W / H / T, half
plausible for the standard and half wild (each dimension 2 to 4000 mm,
board 0.05 to 15 mm, so aspect ratios up to 1:2000 and boards thicker
than the box). Each case must either be rejected with a `ValueError`
carrying a translatable `Msg`, or give valid geometry: no zero-length
edge, every cut loop closed, no two cuts crossing or overlapping, no
crease crossing a cut, every panel a simple polygon with a positive area
and no repeated vertex, panels adding up to the blank's area, and a fold
check that passes (expected overlaps only). `tests/test_robustness.py`
runs a seeded sweep (40 cases per style) and, when `hypothesis` is
installed (CI installs it), a 300-example hypothesis search; negative
controls check the checker. `python tests/robustness.py --cases 4000`
ran 100,000 cases with no bad one.

What the sweep found and what changed (2026-11-29):

* FEFCO slotted cases (0200, 0201, 0216, 0320, 0711; 0215 and 0216 tops)
  with W > L: the inner flaps overlapped by (W - L) / 2. FEFCO defines L
  as the longer side at the opening, so this is now a clear error. 0203:
  the inner flaps reached through the opposite wall when W > L (error)
  and on near-square openings; their auto length is now at most L +
  allowance - 2T.
* Thick boards at the manufacturer's joint: the fixed 3 mm gap put the
  free end inside the other wall from T = 6 mm; the gap is now automatic,
  max(3 mm, 0.75 T) (unchanged up to T = 4 mm).
* A glue tab wider than the panel it is glued to ran round the next
  corner: rejected (`glue_flap_width`).
* Boards too thick for the box: guards on height (slotted cases and ECMA
  tuck end cartons: H + allowance > 4T; A10.10.03.03 > 3T), on the
  sleeve (A, B > 2T), on trays (B40.20 and B40.22.00.61: A > 3T; FEFCO
  0301 through the B40 builder), on the 0601 end ledges (they met on
  short boxes), on 0427 tuck ears (3T between them), on A55's lock (B >
  9T, where the glue flap ran into panel 3's flap) and on 0427.1 (the
  lower rear wall needs H + allowance > 4T, else its ears had negative
  area).
* A60.20.00.03: the B flap on panel 4 (a joint gap narrower than B) could
  get a negative free edge (a self-intersecting outline); now rejected.
* B20.01.00.50: a narrow nib came out as a triangle with a repeated tip
  vertex, which upset the fold check's triangulation; 0421 / 0427 /
  0427.1 ears repeated a vertex on low walls (no step in the lead-in).
* The fold report now names a glued tab's own target (`glued_to`).

## Performance

`tools/perf_check.py` (run with `tests/run_freecad.sh`) times, per style,
Box creation, a recompute after a height change, the fold preview at
fraction 1 (with the OCCT interference check), at 0.5 and a slider step.
Measured on FreeCAD 1.1.4 headless (2026-11-29): nothing over 0.26 s; the
largest blank, 0427.1 with 22 panels, recomputes in 0.07 to 0.09 s and
its preview at 1 in 0.22 s, a slider step under 0.03 s; the pure-Python
generator, fold and check take a few milliseconds. The first Box in a
session takes about 6 s, all inside FreeCAD's `Document.addObject`
(profiled), so there was nothing over the 0.5 s mark to optimise in
PaperFold's own code.

## Translations

The workbench uses Qt translation files the way FreeCAD addons do (Addon
Academy, "Translations (i18n)"): `init_gui.py` calls
`FreeCADGui.addLanguagePath()` on `freecad/paperfold/resources/translations`
and `FreeCADGui.updateLocale()`; FreeCAD loads `PaperFold_<code>.qm` for
its language, the code from FreeCAD's own table (`sv-SE` for Swedish, from
`src/Gui/Language/Translator.cpp`). Translated: command menu texts and
tooltips (context = the command name), toolbar and menu (`Workbench`), the
box, fold and layout task panels (`PaperFold`), every style name, field
label, tooltip, auto rule and choice value from the style schemas
(`PaperFoldStyle`; choices are shown translated, the stored value stays
English), property descriptions, option property names and tooltips in
the property editor (`App::Property`; FreeCAD translates both there), and
the core's messages (`PaperFoldCore`): the structural check report in the
fold panel, the sheet layout summary and every generator or exporter error
the panels show (a parameter named in an error is shown by its translated
label). One limit, checked in FreeCAD 1.1.4's
`Gui/propertyeditor/PropertyItem.cpp`: the property editor shows one name
per property name (the CamelCase name split into words, translated in
`App::Property`), with no per-object variant. An option several styles
share under different labels (LockTabCount is "Locking tabs per end" on
0421/0427 and "Locking tabs" on 0426) therefore gets a neutral label
there (`params.SHARED_LABELS`: "Lock tab count", "Antal låsflikar"); the
task panel and the tooltips, which are per object, keep each style's own
wording, and a test fails if a shared option with differing labels lacks
a neutral one. The specification sheet and the notes in export files follow
FreeCAD's language too (below). Not translated: the English `Report` and
`Summary` properties stored in the document, Report view messages (the
Academy says not to), DXF/SVG/CFF2 layer names (die shops map them).

Files in another language: `core.messages.Lang` carries a lookup and the
decimal separator; `core.spec.layout/write` and `core.export.to_dxf/
to_svg/to_cff2/export` take `lang=`. The workbench passes
`gui.i18n.gui_lang()` (Qt's translator, so the Specification sheet and
Export dieline commands write in the GUI's language); the command line
tool takes `--lang sv` (before or after the command) and reads the same
translations from the shipped `PaperFold_<locale>.ts` with
`core.catalog.load()`, plain XML, no Qt, unfinished entries skipped.
Swedish sheets use the decimal comma in every number, including the
dimension labels, and the translated style name. DXF R12 and CFF2 stay
ASCII: their notes lose the accents (`ascii_text`: "ladans insida"); the
SVG `<desc>` and the PDF keep them (WinAnsiEncoding has the Nordic
letters). `tests/test_lang.py` checks the Swedish sheet of every style,
the PDF read back with pdftotext, the export notes, the English output
unchanged and the CLI; the GUI i18n test drives both commands in Swedish.

Core messages without Qt: the core builds each message with
`core.messages.msg(template, **args)` (or `error(...)` for a
`ValueError`). The result is a `Msg`, a `str` subclass that *is* the
English text (tests, CLI, files and properties see plain English) and keeps
the template and arguments; the GUI renders it with `gui.i18n.tr_core()`.
Arguments can be nested messages or report words (`word("inside")`);
numbers get the language's decimal separator from the catalogue entry
`PAPERFOLD_DECIMAL_POINT` (Qt's `QT_LAYOUT_DIRECTION` idiom). The fold
preview stores its report twice: English lines in `Report`, templates and
arguments as JSON in the hidden `ReportData`, which the panel translates
(older documents fall back to translating the English lines).

* `PaperFold.ts` is the template, `PaperFold_sv-SE.ts` the Swedish
  translation (1003 texts, all finished; shipped in the wheel too, for the
  command line tool), `PaperFold_sv-SE.qm` the compiled
  file FreeCAD loads. Both `.ts` and `.qm` are committed.
* The core stays free of Qt, so `tools/gen_schema_strings.py` writes the
  schema texts into `gui/_schema_strings.py` as `QT_TRANSLATE_NOOP` calls
  for lupdate (with the property editor's derived names and tooltips, whose
  translations `tools/fill_property_texts.py` fills from the schema ones),
  and `tools/gen_core_strings.py` writes the core's message templates into
  `gui/_core_strings.py`; `tools/ts_fill.py` fills new texts from a TSV; `tests/test_i18n.py` fails when it, the template or a
  `.qm` is out of date, when a translation is unfinished, or when a
  `{placeholder}` or a file filter pattern is lost.
* `tools/update_translations.sh` runs Qt 6 `lupdate` and `lrelease` (from
  PATH, else from the `org.kde.Sdk//6.11` flatpak). To add a language:
  copy the template to `PaperFold_<code>.ts` with FreeCAD's code, translate
  it in Qt Linguist, run the script.
* `tests/run_gui_i18n.sh` starts FreeCAD with its language set to Swedish
  in a throwaway user config (`-u renders/i18n/user.cfg`) and
  `tests/freecad_gui_i18n.py` checks the commands, the menu and the task
  panels show Swedish, including a fold report, a layout summary, a
  generator error and property editor texts (PAPERFOLD-I18N-OK; also run
  in CI).

## Continuous integration

`.github/workflows/test.yml`; first GitHub run green on 2026-11-28
(https://github.com/sandbranch/FreeCAD-Paperfold/actions/runs/46196340703).

* **pytest** on Python 3.11 (the AppImage's Python) with ezdxf.
* **freecad**: the official FreeCAD 1.1.4 x86_64 AppImage, checksum
  verified, extracted with `--appimage-extract` (no FUSE), the extracted
  tree cached by version. Headless: `freecad_headless_check`,
  `freecad_feature_check`, `freecad_fold_check`, `freecad_styles_check`,
  `freecad_layout_check`, `freecad_package_check`,
  `freecad_legacy_check` with `freecadcmd`, each
  grepped for its `PAPERFOLD-...-OK` marker (freecadcmd exits 0 even after
  an exception). GUI on Xvfb (`QT_QPA_PLATFORM=xcb`; Qt offscreen has no
  GL context for view images): `freecad_gui_screenshot`,
  `freecad_gui_taskpanel`, `freecad_gui_fold`, `freecad_gui_styles`,
  `freecad_gui_layout`, each checked by the marker in its own log, and
  `freecad_gui_i18n` through `tests/run_gui_i18n.sh` (FreeCAD in Swedish).
  Renders are uploaded as an artifact.

Mirrored locally on 2026-11-29 with the same AppImage and the workflow's
own step scripts (extracted from the YAML) run through bash: all eleven
markers printed, and pytest passes on Python 3.11 (313 tests). The CFF2
read-back with Aspose.CAD is not in CI (proprietary package, own venv).

## Addon Manager packaging (prepared, not submitted)

`package.xml` follows the manifest rules of the FreeCAD Addon Academy
("Addon Manifest", github.com/FreeCAD/Addon-Academy,
`Source/Topics/Structuring/Manifest`; the wiki's Package_Metadata page
could not be fetched, it sits behind a bot wall): format 1 with every
required tag (name, version as SemVer `0.1.0-dev`, date, description,
maintainer, license `LGPL-2.1-or-later` pointing at `LICENSE`, icon,
content), repository URL with its branch, a raw README URL, the modern
namespaced layout (`freecad/paperfold/`, no top-level Python), a workbench
content item with `subdirectory ./`, the `PaperFoldWorkbench` class name
and its icon, `freecadmin` 1.1.0 (only 1.1.4 has been tested),
`pythonmin` 3.10, internal dependencies Part and Sketcher. Icons are
plain SVGs in `freecad/paperfold/resources/icons/` (workbench, New box,
Edit box, Fold preview, Export).

Checked by `tests/test_package_xml.py` (required tags, formats, files and
icons exist, class name matches `init_gui.py`, version in step with
`pyproject.toml`) and `tests/freecad_package_check.py`, which reads the
manifest with the Addon Manager's own parser shipped in FreeCAD 1.1.4
(`addonmanager_metadata.MetadataReader`; prints `PAPERFOLD-PACKAGE-OK`).

Before submitting to the index (an issue of type "Addon - Addition" on
github.com/FreeCAD/Addons, per the Academy's "Publishing / Indexed"
guide): the repository must be public and at least 30 days old, have some
user testing, a release branch the index tracks (the Academy recommends
one separate from day-to-day work) with `<version>` and `<date>` bumped on
every change, and the `freecad` and `addon` topics on GitHub.

## Licence

LGPL-2.1-or-later, matching FreeCAD. See `LICENSE`.

## Credits

- Helvetica and Helvetica-Bold glyph widths in
  `freecad/paperfold/core/_helvetica.py` are taken from Adobe's Core 14
  AFM font metrics (Copyright (c) 1985, 1987, 1989, 1990, 1997 Adobe
  Systems Incorporated), which may be used, copied and distributed for
  any purpose; the file keeps Adobe's notice. Regenerate with
  `tools/gen_helvetica_widths.py`.
