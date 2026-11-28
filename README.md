# PaperFold

A FreeCAD workbench (in progress) for parametric structural packaging
dielines from the FEFCO (corrugated) and ECMA (folding carton) style codes.

Status: milestone 1 of the plan in `CLAUDE.md`. The pure-Python geometry
core and the FEFCO 0201 (regular slotted container) generator exist and are
tested. There is no FreeCAD integration yet.

## Layout

```
freecad/                       namespace package (no __init__.py)
  paperfold/
    core/                      pure Python, never imports FreeCAD
      pattern.py               FlatPattern, Panel, Edge, LineType, Fold
      styles/fefco_0201.py     generate(length, width, height, board_thickness, **kwargs)
      svg.py                   quick SVG preview
tests/                         pytest, no FreeCAD needed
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

No dimensions or drawings were taken from pattern books.
