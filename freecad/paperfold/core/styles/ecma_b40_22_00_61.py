"""ECMA B40.22.00.61: glued tray with collapsible corners and a hinged full
cover tray, two-point preglued (one blank).

Confirmed in the ECMA Code of Folding Carton Design Styles (rev. Sept 2009,
"ECMA Codes EN 2022")
    * Group B (pp. 34 to 35): 40 = glued tray with 4 single walls, 22 =
      "glued corner/panel, not webbed, downfoldable inwards", 00 = no dust
      flaps, 61 = "complete flap cover 2 point preglued". Erection M,
      drawing on p. 42 (read from the page's vector paths, ``pdftocairo
      -svg``, and 400 dpi renders of the blank and the 3D sketch).
    * Layout as drawn (one blank, three columns: H, A, H): from the front,
      the body's front wall H, the base B, the rear wall H, the cover B and
      the cover's front wall H. The side columns hold, level with the base,
      the body's end walls (hinged on the base) and, level with the cover,
      the cover's end walls (hinged on the cover); level with the three
      walls, H x H corner squares hinged on the walls' ends, cut free from
      the end walls next to them. The body's end walls carry one diagonal
      crease from the front corner, the cover's end walls two, from both
      corners (45 degrees, to the free edge).
    * Read with the codes: each front square folds round its corner and is
      glued to the triangle its end wall's diagonal cuts off, so the end
      wall can fold down inwards along the diagonal (22, a collapsible
      corner). The rear wall's squares are glued to the triangles at the
      cover end walls' rear corners (61, "2 point preglued"): the cover
      shares the body's rear wall and, opening, folds its end walls along
      those diagonals, as the 3D sketch shows (a crease from the hinge
      corner across each cover end wall). Closed, the cover's walls hang
      down outside the body's walls: a hinged lid over a tray.
    * Dimensions crease centre to crease centre (p. 6), A along the cover's
      hinge (p. 7; the drawing writes A across, B front to back), drawn
      printed side up (outside, p. 8): every inward fold is a MOUNTAIN fold.

First-principles geometry (mid-plane hinges, as for the other styles)
    * Body: base A x B, rear wall H (the cover's hinge), front wall and end
      walls H - T so the cover rests on the rear wall's top only and clears
      them by T/2; end walls T short of the front and rear creases (as the
      B40 tray's); front squares glued inside the end walls (layer -1), T
      clear of the base crease.
    * Cover: A + 4T across and B + T deep (crease to crease), so its walls
      hang one caliper outside the body's (its end walls two calipers
      out, with the squares between); cover walls H (down to the base's
      mid-plane, as drawn); its end walls T short of its front crease; its
      front squares glued inside its end walls (layer -1, at the cover
      ends one caliper out from the body's end walls), the rear wall's
      squares outside the body's end walls (layer +1) on the same layer,
      glued to the cover end walls' rear triangles. Every square stops T
      under the cover.
    * The diagonals are 0 degree creases in the closed box (the triangles
      lie in their walls' plane), so the cover's end walls need B >= 2H for
      their two diagonals not to cross, the body's B - 2T >= H - T.
    * With ``dimensions="inside"``: A + T, B + T, H + T (inside the body,
      base face to cover underside).

Unconfirmed defaults (explicit parameters; the drawing is unscaled)
    * ``corner_flap_length`` = min(H, B/2 - T) for every square (drawn H),
      so the cover's front squares and the rear squares cannot meet.
"""

from __future__ import annotations

from ..messages import error, msg, out_of_range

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

STYLE = "ECMA B40.22.00.61"
NAME = "Collapsible glued tray with hinged cover tray"

FOLD_ANGLE = 90.0
_INWARD = Fold.MOUNTAIN  # viewed from the outside (printed side up)
STAGES = ["body", "joint", "ends", "cover_walls", "cover_joint", "cover"]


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
    corner_flap_length: float | None = None,
    corner_flap_clearance: float | None = None,
    grain: str = "unspecified",
) -> FlatPattern:
    """Flat blank of an ECMA B40.22.00.61 tray with hinged cover.

    Parameters
    ----------
    length, width, height
        ECMA A (along the cover hinge), B (front to back) and H.
    board_thickness
        Paperboard caliper T in mm.
    dimensions
        ``"crease"`` (ECMA: crease centre to crease centre, the body) or
        ``"inside"`` (inner size of the closed body).
    length_allowance, width_allowance, height_allowance
        Added to A, B, H for the body's crease-to-crease sizes; defaults 0
        for ``"crease"``, T, T and T for ``"inside"``.
    corner_flap_length
        How far each corner square reaches along the end wall it is glued
        to.
    corner_flap_clearance
        How far each square stops short of the crease next to its hinge
        (base crease or cover crease).
    grain
        Fibre (machine) direction on the blank as drawn: ``"vertical"``
        (front to back), ``"horizontal"`` (along A) or ``"unspecified"``.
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
    aH = pick(height_allowance, T if inside else 0.0)
    Ap, Bp, Hp = A + aA, B + aB, H + aH
    c = T  # end walls short of the front/rear creases
    g = pick(corner_flap_clearance, T)
    He = Hp - T  # body front wall and end walls, under the cover
    Hl = Hp  # cover walls
    Cw = 2 * T  # cover overhang at each end
    Ld = Bp + T  # cover depth, rear wall to the cover's front crease
    R = pick(corner_flap_length, min(Hp, Bp / 2 - T))

    checks = (
        # the front squares lie T in from both end walls
        ("allowances", min(Ap, Bp, Hp) > 0 and Ap > 3 * T),
        ("height", He > 2 * T and Bp - 2 * c >= He + 1e-9 and Ld - c >= 2 * Hl - 1e-9),
        ("corner_flap_clearance", 0 <= g < He - T),
        ("corner_flap_length", 0 < R <= Bp / 2 - T / 2 + 1e-9),
        ("grain", grain in ("unspecified", "vertical", "horizontal")),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)

    panels: list[Panel] = []
    edges: list[Edge] = []

    def crease(p, q, role, a, b, angle=FOLD_ANGLE):
        edges.append(Edge(p, q, LineType.CREASE, _INWARD, angle, role, (a, b)))

    def diagonal(p, q, a, b):
        edges.append(Edge(p, q, LineType.CREASE, _INWARD, 0.0, EdgeRole.OTHER, (a, b)))

    yR = Bp + Hp  # rear wall top = cover crease
    yF = yR + Ld  # cover front crease
    yT = yF + Hl  # cover front wall's free edge

    # body ------------------------------------------------------------------
    panels.append(Panel("base", PanelKind.PANEL, rect(0.0, 0.0, Ap, Bp), {"side": "base"}))
    panels.append(Panel("front", PanelKind.PANEL, rect(0.0, -He, Ap, 0.0),
                        {"side": "front", "fold_stage": "body"}))
    panels.append(Panel("rear", PanelKind.PANEL, rect(0.0, Bp, Ap, yR),
                        {"side": "rear", "fold_stage": "body"}))
    crease((0.0, 0.0), (Ap, 0.0), EdgeRole.PANEL_CREASE, "base", "front")
    crease((0.0, Bp), (Ap, Bp), EdgeRole.PANEL_CREASE, "base", "rear")

    def ccw(poly):
        a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))
        return poly if a > 0 else list(reversed(poly))

    for end, x0, e in (("end_1", 0.0, -1.0), ("end_2", Ap, 1.0)):
        # body end wall, hinged on the base, its front triangle cut off by
        # the diagonal from the front corner
        wall, tri = f"end_wall_{end}", f"end_tri_{end}"
        xo = x0 + e * He
        panels.append(Panel(wall, PanelKind.PANEL,
                            ccw([(x0, c), (xo, c + He), (xo, Bp - c), (x0, Bp - c)]),
                            {"side": end, "fold_stage": "ends"}))
        crease((x0, c), (x0, Bp - c), EdgeRole.PANEL_CREASE, "base", wall)
        panels.append(Panel(tri, PanelKind.PANEL, ccw([(x0, c), (xo, c), (xo, c + He)]),
                            {"side": end, "parent": wall, "fold_stage": "ends"}))
        diagonal((x0, c), (xo, c + He), wall, tri)
        # front square: on the front wall, glued inside the triangle
        sq = f"square_front_{end}"
        panels.append(Panel(sq, PanelKind.GLUE_TAB,
                            ccw([(x0, -He), (x0 + e * R, -He), (x0 + e * R, -g), (x0, -g)]),
                            {"joint": "glued", "side": "inside", "attached_to": "front",
                             "glued_to": tri, "fold_stage": "joint"}))
        crease((x0, -g), (x0, -He), EdgeRole.JOINT_CREASE, "front", sq)
        # rear square: on the rear wall, outside the body's end wall, glued
        # to the cover end wall's rear triangle; T under the cover
        sq = f"square_rear_{end}"
        panels.append(Panel(sq, PanelKind.GLUE_TAB,
                            ccw([(x0, Bp + g), (x0 + e * R, Bp + g), (x0 + e * R, yR - T),
                                 (x0, yR - T)]),
                            {"joint": "glued", "side": "outside", "attached_to": "rear",
                             "glued_to": f"cover_end_rear_tri_{end}", "fold_stage": "joint"}))
        crease((x0, Bp + g), (x0, yR - T), EdgeRole.JOINT_CREASE, "rear", sq)

    # cover -------------------------------------------------------------------
    panels.append(Panel("cover", PanelKind.FLAP, rect(-Cw, yR, Ap + Cw, yF),
                        {"role": "lid", "closure": "lid", "parent": "rear",
                         "fold_stage": "cover"}))
    crease((0.0, yR), (Ap, yR), EdgeRole.FLAP_CREASE, "rear", "cover")
    panels.append(Panel("cover_front", PanelKind.PANEL, rect(-Cw, yF, Ap + Cw, yT),
                        {"side": "front", "parent": "cover", "fold_stage": "cover_walls",
                         "inside_measure": False}))
    crease((-Cw, yF), (Ap + Cw, yF), EdgeRole.FLAP_CREASE, "cover", "cover_front")
    for end, x0, e in (("end_1", -Cw, -1.0), ("end_2", Ap + Cw, 1.0)):
        mid, rt, ft = (f"cover_end_{end}", f"cover_end_rear_tri_{end}",
                       f"cover_end_front_tri_{end}")
        xo = x0 + e * Hl
        y1 = yF - c  # the end wall stops T short of the front crease
        meta = {"side": end, "parent": "cover", "fold_stage": "cover_walls",
                "inside_measure": False}
        panels.append(Panel(mid, PanelKind.PANEL,
                            ccw([(x0, yR), (x0, y1), (xo, y1 - Hl), (xo, yR + Hl)]), meta))
        crease((x0, yR), (x0, y1), EdgeRole.FLAP_CREASE, "cover", mid)
        panels.append(Panel(rt, PanelKind.PANEL, ccw([(x0, yR), (xo, yR + Hl), (xo, yR)]),
                            {**meta, "parent": mid}))
        diagonal((x0, yR), (xo, yR + Hl), mid, rt)
        panels.append(Panel(ft, PanelKind.PANEL, ccw([(x0, y1), (xo, y1), (xo, y1 - Hl)]),
                            {**meta, "parent": mid}))
        diagonal((x0, y1), (xo, y1 - Hl), mid, ft)
        sq = f"square_cover_{end}"
        panels.append(Panel(sq, PanelKind.GLUE_TAB,
                            ccw([(x0, yF + g), (x0 + e * R, yF + g), (x0 + e * R, yT),
                                 (x0, yT)]),
                            {"joint": "glued", "side": "inside", "attached_to": "cover_front",
                             "glued_to": ft, "fold_stage": "cover_joint"}))
        crease((x0, yF + g), (x0, yT), EdgeRole.JOINT_CREASE, "cover_front", sq)

    # outline, counter-clockwise from the front wall's lower left corner -----
    def side(x0, e, cx0):
        """One side from the front to the back of the blank (end_2 order)."""
        xo, xc = x0 + e * He, cx0 + e * Hl
        y1 = yF - c
        return [(x0, -He), (x0 + e * R, -He), (x0 + e * R, -g), (x0, -g), (x0, c), (xo, c),
                (xo, Bp - c), (x0, Bp - c), (x0, Bp + g), (x0 + e * R, Bp + g),
                (x0 + e * R, yR - T), (x0, yR - T), (x0, yR), (cx0, yR), (xc, yR),
                (xc, y1), (cx0, y1), (cx0, yF), (cx0, yF + g), (cx0 + e * R, yF + g),
                (cx0 + e * R, yT), (cx0, yT)]

    ring = [(p, None) for p in side(Ap, 1.0, Ap + Cw)]
    ring += [(p, None) for p in reversed(side(0.0, -1.0, -Cw))]
    edges.extend(ring_edges(ring))

    why = msg("the triangle's corner sits on the crease its wall hinges on: one "
              "board with the wall, which the slab model splits at the diagonal")
    expected = [["base", f"end_tri_{e}", why] for e in ("end_1", "end_2")]
    expected += [["cover", f"cover_end_{k}_tri_{e}", why] for e in ("end_1", "end_2")
                 for k in ("rear", "front")]

    metadata = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "outside",
        "erection": "M",  # as listed in the ECMA code
        "dimensions": dimensions,
        "input": {"A": A, "B": B, "H": H},
        "board_thickness": T,
        "allowances": {"length": aA, "width": aB, "height": aH},
        "crease_to_crease": {"A": Ap, "B": Bp, "H": Hp},
        "stages": STAGES,
        "cover": {"length": Ap + 2 * Cw, "depth": Ld, "wall_height": Hl},
        "joint": {"type": "glued", "corner_flap_length": R, "corner_flap_clearance": g},
        "grain": None if grain == "unspecified" else {
            "axis": "y" if grain == "vertical" else "x", "kind": "MD",
            "label": "fibre (machine) direction"},
        "expected_overlaps": expected,
        "unconfirmed": ["corner_flap_length"],
        "params": {
            "dimensions": dimensions,
            "length_allowance": aA,
            "width_allowance": aB,
            "height_allowance": aH,
            "corner_flap_length": R,
            "corner_flap_clearance": g,
            "grain": grain,
        },
    }
    return FlatPattern(STYLE, panels, edges, metadata)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="ECMA",
    length=Dimension("A (along the lid hinge)", "ECMA A: the base's side along the "
                     "lid hinge (front and rear walls)"),
    width=Dimension("B (front to back)", "ECMA B: the base's other side (end walls)"),
    height=Dimension("H", "ECMA H: wall height, base to lid"),
    params=(
        Param("dimensions", "Dimensions are", kind="choice", default="crease",
              choices=("crease", "inside"), main=True,
              tooltip="crease: A, B, H crease centre to crease centre (the ECMA "
                      "convention); inside: inner dimensions of the closed tray"),
        Param("length_allowance", "A allowance",
              tooltip="Added to A to get the base length on the blank",
              auto="0 for crease, T for inside"),
        Param("width_allowance", "B allowance",
              tooltip="Added to B to get the base width on the blank",
              auto="0 for crease, T for inside"),
        Param("height_allowance", "H allowance",
              tooltip="Added to H to get the wall height on the blank",
              auto="0 for crease, T for inside"),
        Param("corner_flap_length", "Corner flap length",
              tooltip="How far each glued corner square reaches along its end wall",
              auto="min(H, B/2 - T)", unconfirmed=True),
        Param("corner_flap_clearance", "Corner flap clearance",
              tooltip="How far each corner square stops short of the crease next "
                      "to its hinge", auto="T"),
        Param("grain", "Grain (MD)", kind="choice", default="unspecified",
              choices=("unspecified", "vertical", "horizontal"),
              tooltip="Fibre (machine) direction on the blank as drawn: vertical "
                      "runs front to back. ECMA gives the symbol, not a rule"),
    ),
)
