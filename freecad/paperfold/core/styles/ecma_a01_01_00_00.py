"""ECMA A01.01.00.00: sleeve (a glued tube without flaps at either end).

Written from the ECMA code's published conventions and first-principles
geometry, not from any pattern book.

Confirmed in the ECMA Code (rev. Sept 2009, "ECMA Codes EN 2022")
    * The code: group A (long-seam-glued, rectangular surfaces), bottom
      closure 01 and top closure 01, "without flaps" (closure systems of
      group A, p. 18), no panel carries a closure (00.00). Drawing and 3D
      sketch on p. 19, listed M/A (manual or automatic erection).
    * The drawing: four panels B, A, B, A from left to right and the glue
      flap on the right hand A panel, tapered at both ends; no creases
      across the panels. Panels are numbered from the glue seam (p. 17),
      so the A panel carrying the glue flap is panel 1 and the left hand
      B panel is panel 4.
    * A x B x H crease centre to crease centre (p. 6), drawn printed side
      up (p. 8): viewed from the outside, inward folds are mountain folds.

First-principles defaults
    * Panels A, B, A, B (crease mode) or one caliper more each (inside).
      H is the tube's length, edge to edge; nothing sits on its ends, so
      its allowance defaults to 0 in both modes.
    * The glue flap lies inside panel 4 (layer -1, the joint check reports
      it), panel 4 is shortened by ``joint_gap`` at its free edge.

Unconfirmed defaults: ``glue_flap_width`` = min(15 mm, B/2),
``glue_flap_taper`` = 0.3 x glue flap width, ``joint_gap`` = T (as the
tuck end cartons).
"""

from __future__ import annotations

from ..messages import error, out_of_range

from ..params import Dimension, Param, StyleSchema
from ..pattern import Edge, EdgeRole, FlatPattern, Fold, LineType, Panel, PanelKind, rect
from .ecma_a20_20_03_01 import _ccw

STYLE = "ECMA A01.01.00.00"
NAME = "Sleeve"
FOLD_ANGLE = 90.0
_INWARD = Fold.MOUNTAIN  # viewed from the outside


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    dimensions: str = "crease",
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    glue_flap_width: float | None = None,
    glue_flap_taper: float | None = None,
    joint_gap: float | None = None,
    grain: str = "unspecified",
) -> FlatPattern:
    """Flat blank of an ECMA A01.01.00.00 sleeve.

    ``length``, ``width``, ``height`` are ECMA A, B and H (H along the
    tube); ``dimensions`` ``"crease"`` (default) or ``"inside"`` (A and B
    allowances then default to T). The glue flap is on panel 1 and lies
    inside panel 4.
    """
    A, B, H, T = (float(v) for v in (length, width, height, board_thickness))
    for name, v in (("length", A), ("width", B), ("height", H), ("board_thickness", T)):
        if not v > 0:
            raise error("{name} must be positive, got {value}", name=name, value=v)
    if dimensions not in ("crease", "inside"):
        raise error("dimensions must be 'crease' or 'inside'")
    base = 0.0 if dimensions == "crease" else T

    def pick(v, default):
        return default if v is None else float(v)

    aA, aB, aH = pick(length_allowance, base), pick(width_allowance, base), \
        pick(height_allowance, 0.0)
    Ap, Bp, Hp = A + aA, B + aB, H + aH
    if min(Ap, Bp, Hp) <= 0:
        raise error("allowances leave no panel")
    # the glue flap lies T inside panel 4, so the tube must be wider than
    # two calipers each way
    if not Ap > 2 * T:
        raise out_of_range("length")
    if not Bp > 2 * T:
        raise out_of_range("width")
    G = pick(glue_flap_width, min(15.0, 0.5 * Bp))
    tg = pick(glue_flap_taper, 0.3 * G)
    jg = pick(joint_gap, T)
    for name, ok in (("glue_flap_width", G > 0), ("glue_flap_taper", 0 <= tg < Hp / 2),
                     ("joint_gap", 0 <= jg < Bp),
                     ("grain", grain in ("unspecified", "vertical", "horizontal"))):
        if not ok:
            raise out_of_range(name)

    # left to right as drawn: panel 4 (B, free edge at x = jg), 3 (A),
    # 2 (B), 1 (A), glue flap
    x4, x3, x2, x1, xe = jg, Bp, Bp + Ap, 2 * Bp + Ap, 2 * Bp + 2 * Ap
    panels = [
        Panel("panel_1", PanelKind.PANEL, rect(x1, 0.0, xe, Hp), {"side": "A", "ecma_panel": 1}),
        Panel("panel_2", PanelKind.PANEL, rect(x2, 0.0, x1, Hp), {"side": "B", "ecma_panel": 2}),
        Panel("panel_3", PanelKind.PANEL, rect(x3, 0.0, x2, Hp), {"side": "A", "ecma_panel": 3}),
        Panel("panel_4", PanelKind.PANEL, rect(x4, 0.0, x3, Hp), {"side": "B", "ecma_panel": 4}),
        Panel("glue_flap", PanelKind.GLUE_TAB,
              _ccw([(xe, 0.0), (xe + G, tg), (xe + G, Hp - tg), (xe, Hp)]),
              {"joint": "glued", "side": "inside", "attached_to": "panel_1"}),
    ]
    edges = []
    for x, a, b, role in ((x3, "panel_4", "panel_3", EdgeRole.PANEL_CREASE),
                          (x2, "panel_3", "panel_2", EdgeRole.PANEL_CREASE),
                          (x1, "panel_2", "panel_1", EdgeRole.PANEL_CREASE),
                          (xe, "panel_1", "glue_flap", EdgeRole.JOINT_CREASE)):
        edges.append(Edge((x, 0.0), (x, Hp), LineType.CREASE, _INWARD, FOLD_ANGLE, role, (a, b)))
    ring = [(x4, 0.0), (xe, 0.0), (xe + G, tg), (xe + G, Hp - tg), (xe, Hp), (x4, Hp)]
    for p, q in zip(ring, ring[1:] + ring[:1]):
        edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE))

    metadata = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "outside",
        "erection": "M/A",
        "dimensions": dimensions,
        "input": {"A": A, "B": B, "H": H},
        "board_thickness": T,
        "allowances": {"length": aA, "width": aB, "height": aH},
        "crease_to_crease": {"A": Ap, "B": Bp, "H": Hp},
        "joint": {"type": "glued", "panel": "panel_1", "side": "inside", "gap": jg,
                  "glue_flap_width": G, "glue_flap_taper": tg},
        "grain": None if grain == "unspecified" else {
            "axis": "y" if grain == "vertical" else "x", "kind": "MD",
            "label": "fibre (machine) direction"},
        "unconfirmed": ["glue_flap_width", "glue_flap_taper", "joint_gap"],
        "params": {"dimensions": dimensions, "length_allowance": aA,
                   "width_allowance": aB, "height_allowance": aH,
                   "glue_flap_width": G, "glue_flap_taper": tg, "joint_gap": jg,
                   "grain": grain},
    }
    return FlatPattern(STYLE, panels, edges, metadata)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="ECMA",
    length=Dimension("A", "ECMA A: the wider panels"),
    width=Dimension("B", "ECMA B: the narrower panels"),
    height=Dimension("H (tube length)", "ECMA H: length of the sleeve, open edge to open edge"),
    params=(
        Param("dimensions", "Dimensions are", kind="choice", default="crease",
              choices=("crease", "inside"), main=True,
              tooltip="crease: A, B crease centre to crease centre (the ECMA convention); "
                      "inside: inner dimensions of the sleeve"),
        Param("length_allowance", "A allowance",
              tooltip="Added to A to get the panel size on the blank",
              auto="0 for crease, T for inside"),
        Param("width_allowance", "B allowance",
              tooltip="Added to B to get the panel size on the blank",
              auto="0 for crease, T for inside"),
        Param("height_allowance", "H allowance",
              tooltip="Added to H to get the panel height on the blank", auto="0"),
        Param("glue_flap_width", "Glue flap width",
              tooltip="Width of the glue flap", auto="min(15, B/2)", unconfirmed=True),
        Param("glue_flap_taper", "Glue flap taper",
              tooltip="How far each end of the glue flap's free edge is cut back",
              auto="0.3 x glue flap width", unconfirmed=True),
        Param("joint_gap", "Joint gap",
              tooltip="Panel 4 is shortened by this much at its free edge",
              auto="T", unconfirmed=True),
        Param("grain", "Grain (MD)", kind="choice", default="unspecified",
              choices=("unspecified", "vertical", "horizontal"),
              tooltip="Fibre (machine) direction on the blank as drawn: vertical "
                      "runs along H. ECMA gives the symbol, not a rule"),
    ),
)
