# PaperFold

A FreeCAD workbench (in progress) for parametric structural packaging
dielines from the FEFCO (corrugated) and ECMA (folding carton) style codes.

Status: milestones 1 to 5 of the plan in `CLAUDE.md`. The pure-Python
geometry core has two styles, FEFCO 0201 (regular slotted container) and
ECMA A20.20.03.01 (reverse tuck end carton). In FreeCAD, the PaperFold
workbench makes a parametric Box from a task panel with live preview, and
exports its flat pattern as layered DXF or SVG. The exporters are pure
Python too, so they work without FreeCAD.

## Layout

```
freecad/                       namespace package (no __init__.py)
  paperfold/
    core/                      pure Python, never imports FreeCAD
      pattern.py               FlatPattern, Panel, Edge, LineType, Fold
      styles/fefco_0201.py     generate(length, width, height, board_thickness, **kwargs)
      styles/ecma_a20_20_03_01.py   same interface
      params.py                declared parameter schema (labels, tooltips, defaults)
      export.py                production DXF (R12) and SVG export
      svg.py                   quick SVG preview
    fc/                        FreeCAD document layer (App only, works in FreeCADCmd)
      sketch.py                build(pattern), make_box(style, L, W, H, T, **kwargs)
      feature.py               parametric Box: make_parametric_box(...)
    gui/                       workbench commands, task panel, view providers
    init_gui.py                registers the workbench (FreeCAD imports it)
    resources/icons/           SVG icons
macros/PaperFold_MakeBox.FCMacro   bare macro, values at the top
tests/                         pytest (no FreeCAD needed), plus FreeCAD scripts
```

## Use

```python
from freecad.paperfold.core import get_style

rsc = get_style("0201")(300, 200, 150, 4)   # inside L x B x H, caliper, mm
rsc.counts()        # {'cut': 34, 'crease': 12, 'perforation': 0}
rsc.blank_size      # (1045.0, 362.0)
rsc.to_dict()       # plain data for other tools
```

Preview a blank:

```
python3 -m freecad.paperfold.core.svg 0201 300 200 150 4 rsc.svg
```

Export a production dieline (DXF R12 or layered SVG, true mm):

```
python3 -m freecad.paperfold.core.export 0201 300 200 150 4 rsc.dxf
python3 -m freecad.paperfold.core.export A20.20.03.01 60 30 120 0.5 rte.svg --face=inside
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
its three commands are registered. Then pick the PaperFold workbench:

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
* **Export dieline...** writes the selected Box (or a `make_box` Part, or
  any of their sketches) as DXF or SVG.

The Box is parametric: its inputs are properties (Style, Length, Width,
Height, BoardThickness, and the style's options in the Options group), so
they can be edited in the property editor or bound to a spreadsheet with
expressions, and it regenerates on recompute and after reopening. Its own
shape is the blank's face (handy for area checks); its four child sketches
(Cut, CreaseInward, CreaseOutward, Perforation) are regenerated from it.
Do not edit those sketches by hand: they are rewritten on recompute. From
the console:

```python
from freecad.paperfold.fc import make_parametric_box
box = make_parametric_box("0201", 300, 200, 150, 4, joint_gap=5)
box.Height = 180
box.Document.recompute()
```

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

## The data model

A `FlatPattern` holds `Panel` polygons that tile the blank (walls, flaps,
glue tab) and `Edge` segments, each a cut, a crease or a perforation.
Creases carry a fold direction (valley or mountain), a target angle and the
two panels they join, so the fold preview can use them directly. The blank
is drawn viewed from the inside of the case, as FEFCO draws every layout,
so a valley crease is FEFCO's `CI` (inward bend) and a mountain is `CO`.
`Edge.fefco_code()` returns `CL`, `SC`, `CI`, `CO` or `PL`.

## FEFCO 0201 numbers and where they come from

| Value | Default | Source |
|---|---|---|
| Dimensions are inside L x B x H, measured from crease centres | | FEFCO International Fibreboard Case Code, 11th ed. (2007), "Case dimensions" |
| All flaps equal; outer flaps half the width, meeting in the centre | `(W + width_allowance) / 2` | Fibre Box Association, "Box Styles Basics" (2014); PMMI B155-TR2.1-2018 |
| Length and width score allowance | T (one caliper) | Atlantic Packaging, "How to Measure a Corrugated Box"; OfficeMax NZ carton guide (agreeing tables) |
| Depth score allowance | 2T | same two tables |
| Flap gap | 0, allowed up to 6.4 mm, never overlapping | PMMI B155-TR2.1-2018, 5.2 |
| Gap at manufacturer's joint (free panel shortened by it) | 3 mm, range 3 to 12.7 mm | PMMI B155-TR2.1-2018, 5.1.2 |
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
| Dust flap hinge relief, each end | T | geometry: fits between walls and leaves room for the tuck flap |
| Tuck flap narrower than lid, each side | T | geometry, same argument |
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
