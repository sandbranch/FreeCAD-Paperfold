# PaperFold

A FreeCAD workbench (in progress) for parametric structural packaging
dielines from the FEFCO (corrugated) and ECMA (folding carton) style codes.

Status: milestones 1 to 3 of the plan in `CLAUDE.md`. The pure-Python
geometry core has two styles, FEFCO 0201 (regular slotted container) and
ECMA A20.20.03.01 (reverse tuck end carton), and a minimal FreeCAD layer
builds either as sketches from the Python console or a bare macro. There is
no task panel yet.

## Layout

```
freecad/                       namespace package (no __init__.py)
  paperfold/
    core/                      pure Python, never imports FreeCAD
      pattern.py               FlatPattern, Panel, Edge, LineType, Fold
      styles/fefco_0201.py     generate(length, width, height, board_thickness, **kwargs)
      styles/ecma_a20_20_03_01.py   same interface
      svg.py                   quick SVG preview
    fc/                        FreeCAD document layer (App only, works in FreeCADCmd)
      sketch.py                build(pattern), make_box(style, L, W, H, T, **kwargs)
macros/PaperFold_MakeBox.FCMacro   bare macro, values at the top
tests/                         pytest (no FreeCAD needed), plus two FreeCAD scripts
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

Run the tests with `python3 -m pytest`.

## In FreeCAD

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
xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/freecad_gui_screenshot.py
```

The first prints `PAPERFOLD-FC-OK` (FreeCADCmd exits 0 even on failure, so
grep for it); the second writes `renders/gui_*.png` and a log.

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
