"""ECMA B40.20.00.00: glued tray with four single walls and corner glue
flaps (the common four-corner glued tray).

Confirmed in the ECMA Code of Folding Carton Design Styles (rev. Sept 2009,
"ECMA Codes EN 2022")
    * Group B: non long seam glued cartons (trays). First digit pair 40
      is "glued tray with 4 single walls" (group B matrix, p. 34), second
      pair 20 "glued corner/panel, not webbed" (closure systems, p. 35),
      then 00 00: no dust flaps on the basic tray and no cover. Erection A
      (automatic) as listed with the drawing on p. 41.
    * The p. 41 layout: a base A x B, single walls H on all four sides, and
      on the two walls along A (the sides) a corner flap at each end, cut
      free from the B walls (the ends) and hinged on the continuation of
      the end walls' creases. Folded, each corner flap turns round the
      corner and is glued to an end wall. The 3D sketch shows the flaps'
      edges on the inside of the end walls, so they lie inside.
    * Dimensions A x B x H crease centre to crease centre (p. 6), drawn
      printed side up, i.e. viewed from the outside (p. 8): every inward
      fold is a MOUNTAIN fold.

First-principles geometry (mid-plane hinges, as for the other styles)
    * ``end_wall_clearance`` = T: each end wall is that much short of the
      side creases at both ends. A side wall's mid-plane is on the crease,
      so an end wall reaching it would run T/2 into the side wall.
    * ``glue_flap_clearance`` = T: the corner flap stops that far from the
      base crease line, so its lower edge clears the base's inner face
      (T/2 above the crease) by T/2 once it lies inside the end wall.
    * Corner flaps lie one caliper inside the end walls (``fold_layer``
      -1); the flap hinges on the drawn crease and the board takes the
      difference at the corner, as FEFCO 0427's ears do.
    * With ``dimensions="inside"``, A and B get one caliper (two half walls)
      and H half a caliper (the base's half thickness; the top is open).

Unconfirmed defaults (explicit parameters; no public source was found)
    * ``glue_flap_length`` = min(0.75 x H, B/2 - T): how far the corner
      flap reaches along the end wall. The ECMA drawing is unscaled (p. 8),
      so its proportions were not measured.
"""

from __future__ import annotations

from ..messages import error, out_of_range

from ..params import Dimension, Param, StyleSchema
from ..pattern import (
    Edge,
    EdgeRole,
    FlatPattern,
    Fold,
    LineType,
    Panel,
    PanelKind,
    rect,
    ring_edges,
)

STYLE = "ECMA B40.20.00.00"
NAME = "Glued four-corner tray"

FOLD_ANGLE = 90.0
_INWARD = Fold.MOUNTAIN  # viewed from the outside (printed side up)
STAGES = ["body", "joint", "ends"]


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
    end_wall_clearance: float | None = None,
    glue_flap_length: float | None = None,
    glue_flap_clearance: float | None = None,
    grain: str = "unspecified",
) -> FlatPattern:
    """Flat blank of a glued four-corner tray.

    Parameters
    ----------
    length, width, height
        ECMA A (the side walls' length), B (the end walls') and H.
    board_thickness
        Paperboard caliper T in mm.
    dimensions
        ``"crease"`` (ECMA: crease centre to crease centre) or
        ``"inside"`` (inner size of the tray).
    length_allowance, width_allowance, height_allowance
        Added to A, B, H for the crease-to-crease sizes; defaults 0 for
        ``"crease"``, T, T and T/2 for ``"inside"``.
    end_wall_clearance
        How far each end wall stops short of the side creases.
    glue_flap_length
        How far each corner flap reaches along the end wall.
    glue_flap_clearance
        How far each corner flap stops short of the base crease line.
    grain
        Fibre (machine) direction on the blank as drawn: ``"vertical"``
        (along A), ``"horizontal"`` (along B) or ``"unspecified"``.
    """
    A, B, H, T = (float(v) for v in (length, width, height, board_thickness))
    for name, v in (("length", A), ("width", B), ("height", H), ("board_thickness", T)):
        if not v > 0:
            raise error("{name} must be positive, got {value}", name=name, value=v)
    if dimensions not in ("crease", "inside"):
        raise error("dimensions must be 'crease' or 'inside'")
    inside = dimensions == "inside"

    def pick(v, default):
        return default if v is None else float(v)

    aA = pick(length_allowance, T if inside else 0.0)
    aB = pick(width_allowance, T if inside else 0.0)
    aH = pick(height_allowance, T / 2 if inside else 0.0)
    Ap, Bp, Hp = A + aA, B + aB, H + aH
    c = pick(end_wall_clearance, T)
    g = pick(glue_flap_clearance, T)
    Gl = pick(glue_flap_length, min(0.75 * Hp, Bp / 2 - T))

    checks = (
        # the corner flaps lie T in from both end walls (layers 0.5T to
        # 1.5T in), so A needs 3T; the end walls stop c short of each side
        ("allowances", min(Ap, Bp, Hp) > 0 and Ap > 3 * T and Bp > 2 * c + T),
        ("end_wall_clearance", 0 <= c < Bp / 2),
        ("glue_flap_clearance", 0 <= g < Hp),
        ("glue_flap_length", 0 < Gl <= Bp / 2 - T / 2 + 1e-9),
        ("grain", grain in ("unspecified", "vertical", "horizontal")),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)

    panels: list[Panel] = []
    edges: list[Edge] = []

    def crease(p, q, role, a, b):
        edges.append(Edge(p, q, LineType.CREASE, _INWARD, FOLD_ANGLE, role, (a, b)))

    # base first, so the fold preview keeps it put; x across B, y along A
    panels.append(Panel("base", PanelKind.PANEL, rect(0.0, 0.0, Bp, Ap), {"side": "base"}))
    panels.append(Panel("side_1", PanelKind.PANEL, rect(-Hp, 0.0, 0.0, Ap),
                        {"side": "A", "fold_stage": "body"}))
    panels.append(Panel("side_2", PanelKind.PANEL, rect(Bp, 0.0, Bp + Hp, Ap),
                        {"side": "A", "fold_stage": "body"}))
    panels.append(Panel("end_1", PanelKind.PANEL, rect(c, -Hp, Bp - c, 0.0),
                        {"side": "B", "fold_stage": "ends"}))
    panels.append(Panel("end_2", PanelKind.PANEL, rect(c, Ap, Bp - c, Ap + Hp),
                        {"side": "B", "fold_stage": "ends"}))
    crease((0.0, 0.0), (0.0, Ap), EdgeRole.PANEL_CREASE, "base", "side_1")
    crease((Bp, 0.0), (Bp, Ap), EdgeRole.PANEL_CREASE, "base", "side_2")
    crease((c, 0.0), (Bp - c, 0.0), EdgeRole.PANEL_CREASE, "base", "end_1")
    crease((c, Ap), (Bp - c, Ap), EdgeRole.PANEL_CREASE, "base", "end_2")

    # corner glue flaps on the side walls, glued inside the end walls
    for side, xa, xb in (("side_1", -Hp, -g), ("side_2", Bp + g, Bp + Hp)):
        for end, y0, s in (("end_1", 0.0, -1.0), ("end_2", Ap, 1.0)):
            name = f"glue_flap_{side}_{end}"
            panels.append(Panel(
                name, PanelKind.GLUE_TAB,
                rect(xa, min(y0, y0 + s * Gl), xb, max(y0, y0 + s * Gl)),
                {"joint": "glued", "side": "inside", "attached_to": side,
                 "glued_to": end, "fold_stage": "joint"}))
            crease((xa, y0), (xb, y0), EdgeRole.JOINT_CREASE, side, name)

    # outline, counter-clockwise from the lower left corner flap
    ring = [(p, None) for p in (
        (-Hp, -Gl), (-g, -Gl), (-g, 0.0), (c, 0.0), (c, -Hp), (Bp - c, -Hp),
        (Bp - c, 0.0), (Bp + g, 0.0), (Bp + g, -Gl), (Bp + Hp, -Gl),
        (Bp + Hp, Ap + Gl), (Bp + g, Ap + Gl), (Bp + g, Ap), (Bp - c, Ap),
        (Bp - c, Ap + Hp), (c, Ap + Hp), (c, Ap), (-g, Ap), (-g, Ap + Gl),
        (-Hp, Ap + Gl))]
    edges.extend(ring_edges(ring))

    metadata = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "outside",
        "erection": "A",  # as listed in the ECMA code
        "dimensions": dimensions,
        "input": {"A": A, "B": B, "H": H},
        "board_thickness": T,
        "allowances": {"length": aA, "width": aB, "height": aH},
        "crease_to_crease": {"A": Ap, "B": Bp, "H": Hp},
        "stages": STAGES,
        "joint": {"type": "glued", "side": "inside", "glue_flap_length": Gl,
                  "glue_flap_clearance": g, "end_wall_clearance": c},
        "grain": None if grain == "unspecified" else {
            "axis": "y" if grain == "vertical" else "x", "kind": "MD",
            "label": "fibre (machine) direction"},
        "unconfirmed": ["glue_flap_length"],
        "params": {
            "dimensions": dimensions,
            "length_allowance": aA,
            "width_allowance": aB,
            "height_allowance": aH,
            "end_wall_clearance": c,
            "glue_flap_length": Gl,
            "glue_flap_clearance": g,
            "grain": grain,
        },
    }
    return FlatPattern(STYLE, panels, edges, metadata)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="ECMA",
    length=Dimension("A (side walls)", "ECMA A: length of the side walls, which "
                     "carry the corner flaps"),
    width=Dimension("B (end walls)", "ECMA B: length of the end walls"),
    height=Dimension("H", "ECMA H: wall height"),
    params=(
        Param("dimensions", "Dimensions are", kind="choice", default="crease",
              choices=("crease", "inside"), main=True,
              tooltip="crease: A, B, H crease centre to crease centre (the ECMA "
                      "convention); inside: inner dimensions of the tray"),
        Param("length_allowance", "A allowance",
              tooltip="Added to A to get the base length on the blank",
              auto="0 for crease, T for inside"),
        Param("width_allowance", "B allowance",
              tooltip="Added to B to get the base width on the blank",
              auto="0 for crease, T for inside"),
        Param("height_allowance", "H allowance",
              tooltip="Added to H to get the wall height on the blank",
              auto="0 for crease, T/2 for inside"),
        Param("end_wall_clearance", "End wall clearance",
              tooltip="How far each end wall stops short of the side creases",
              auto="T"),
        Param("glue_flap_length", "Corner flap length",
              tooltip="How far each corner glue flap reaches along the end wall",
              auto="min(0.75 H, B/2 - T)", unconfirmed=True),
        Param("glue_flap_clearance", "Corner flap clearance",
              tooltip="How far each corner flap stops short of the base crease, "
                      "so it clears the base inside the end wall",
              auto="T"),
        Param("grain", "Grain (MD)", kind="choice", default="unspecified",
              choices=("unspecified", "vertical", "horizontal"),
              tooltip="Fibre (machine) direction on the blank as drawn: vertical "
                      "runs along A. ECMA gives the symbol, not a rule"),
    ),
)
