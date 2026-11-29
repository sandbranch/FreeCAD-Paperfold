"""ECMA B20.01.00.50: tray with fold-over ends locked by nibs and a tuck-in
lid hinged on the rear wall.

Confirmed in the ECMA Code of Folding Carton Design Styles (rev. Sept 2009,
"ECMA Codes EN 2022")
    * Group B, non long seam glued cartons (trays). The code reads with
      the group B tables (pp. 34 to 35): 20 = tray with fold-over end
      walls (the group B matrix row, the other B20 styles on pp. 38 to 39
      are its siblings), 01 = "locking flaps system with fold over ends
      with nib locks", 00 = no dust flaps, 50 = "tuck in flap cover
      system". Erection M/A, drawing on p. 39 (read from the page's vector
      paths, ``pdftocairo -svg``, and a 600 dpi render).
    * Layout as drawn: a base; a front wall and a rear wall on its long
      sides, each with a corner flap at both ends hinged on the end
      creases' continuation; on the short sides an end wall H with a
      fold-over panel H beyond a single crease (the rim), its free edge
      tapered at the ends and carrying two nibs, which go into two slots
      cut along the base's end crease; the lid hinged on the rear wall,
      as deep as the base, with a short tuck (a quarter of H) with corners
      rounded to its full depth. The lid has no side flaps.
    * Drawn measurements (base 62.4 x 33.3 pt, H 16.6 pt): corner flap reach
      H (= half the base depth on that drawing), its base-side edge
      slanting up 0.27 H towards the tip; fold-over ends tapered 0.125 H;
      nibs a fifth of the base depth wide, centred at 0.3 and 0.7 of it,
      0.05 H long with 45 degree sides; tuck 0.25 H deep, corner radius =
      its depth.
    * Dimensions crease centre to crease centre (p. 6), drawn printed side
      up (outside, p. 8), so every inward fold is a MOUNTAIN fold. p. 7
      (cartons with a cover) puts A parallel to the hinge of the flap that
      closes last, so here A is along the lid hinge (the base's long side)
      and B front to back. The p. 39 drawing writes the letters the other
      way round (B along the hinge); the p. 7 rule is followed.

First-principles geometry (mid-plane hinges, as for the other styles)
    * Layers at each end, from the outside in: end wall 0, corner flaps -1,
      fold-over -2 (it turns 180 degrees over the rim and covers the
      corner flaps, as the 3D sketch shows it inside the end wall).
    * End walls, their fold-overs and the corner flaps stop T under the
      lid (end wall H - T to the rim; corner flap top edge H - T), so the
      closed lid rests on the front and rear walls without running into
      them. The fold-over is H - 2T long, so its edge stops T/2 above the
      base's inside face, and its nibs (1.5T long) reach through the slots
      to the base's outside face. Slots 3T deep from the crease (the nib
      lies 1.5T to 2.5T in) and T longer than the nib.
    * End walls and fold-overs T short of the front and rear creases (as
      the B40 tray's end walls); corner flaps T clear of the base crease at
      the hinge.
    * Lid depth B - T, so the tuck lies one caliper inside the front wall;
      the tuck stops 3T short of each end (clears the fold-overs by T/2).
    * With ``dimensions="inside"``: A + 5T (fold-overs 2.5T in at each
      end), B + T, H + T (base face to lid underside).

Unconfirmed defaults (explicit parameters; the ECMA drawing is unscaled)
    * ``corner_flap_length`` = min(H, B/2 - T); ``corner_flap_slant`` =
      0.27 H; ``fold_over_taper`` = 0.125 H, at most half the way from the
      fold-over's end to the first nib's slot
    * ``nib_width`` = B/5; ``nib_length`` = 1.5T (drawn 0.05 H, which is
      about one caliper at carton sizes)
    * ``tuck_length`` = 0.25 H, ``tuck_corner_radius`` = tuck length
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
    arc_points,
    rect,
    ring_edges,
)

STYLE = "ECMA B20.01.00.50"
NAME = "Tray with nib-locked fold-over ends and tuck-in lid"

FOLD_ANGLE = 90.0
_INWARD = Fold.MOUNTAIN  # viewed from the outside (printed side up)
STAGES = ["body", "corner", "ends", "fold_over", "lid", "tuck"]
NIB_CENTRES = (0.3, 0.7)  # nib centres as fractions of B, as drawn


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
    corner_flap_slant: float | None = None,
    fold_over_taper: float | None = None,
    nib_width: float | None = None,
    nib_length: float | None = None,
    tuck_length: float | None = None,
    tuck_corner_radius: float | None = None,
    grain: str = "unspecified",
    arc_segments: int = 16,
) -> FlatPattern:
    """Flat blank of an ECMA B20.01.00.50 tray with lid.

    Parameters
    ----------
    length, width, height
        ECMA A (along the lid hinge), B (front to back) and H.
    board_thickness
        Paperboard caliper T in mm.
    dimensions
        ``"crease"`` (ECMA: crease centre to crease centre) or
        ``"inside"`` (inner size of the closed tray).
    length_allowance, width_allowance, height_allowance
        Added to A, B, H for the crease-to-crease sizes; defaults 0 for
        ``"crease"``, 5T, T and T for ``"inside"``.
    corner_flap_length
        How far each corner flap reaches along the end wall.
    corner_flap_slant
        How far the corner flap's base-side edge rises from its hinge
        (T above the base crease) to its tip.
    fold_over_taper
        How far each end of a fold-over panel's free edge is cut back.
    nib_width, nib_length
        Width of each of the two nibs on a fold-over's free edge and how
        far it reaches beyond it (into the slot in the base).
    tuck_length, tuck_corner_radius
        Depth of the lid's tuck flap and the radius of its two corners.
    grain
        Fibre (machine) direction on the blank as drawn: ``"vertical"``
        (front to back), ``"horizontal"`` (along A) or ``"unspecified"``.
    arc_segments
        Points per arc in panel polygons (cut edges keep exact arcs).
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

    aA = pick(length_allowance, 5 * T if inside else 0.0)
    aB = pick(width_allowance, T if inside else 0.0)
    aH = pick(height_allowance, T if inside else 0.0)
    Ap, Bp, Hp = A + aA, B + aB, H + aH
    c = T  # end walls and fold-overs short of the front/rear creases
    g = T  # corner flap clear of the base crease at the hinge
    He = Hp - T  # end wall, base crease to rim
    Hf = Hp - 2 * T  # fold-over, rim to free edge
    Ds = 3 * T  # slot depth into the base
    Fr = pick(corner_flap_length, min(Hp, Bp / 2 - T))
    sl = pick(corner_flap_slant, 0.27 * Hp)
    nw = pick(nib_width, Bp / 5)
    nl = pick(nib_length, 1.5 * T)
    Tl = pick(tuck_length, 0.25 * Hp)
    Ld = Bp - T  # lid depth to the tuck crease
    ct = 3 * T  # tuck short of each end
    rt = pick(tuck_corner_radius, min(Tl, (Ap - 2 * ct) / 2))
    top = Hp - T  # corner flap top edge, from the base crease
    nibs = [(f * Bp - nw / 2, f * Bp + nw / 2) for f in NIB_CENTRES]
    slots = [(a - T / 2, b + T / 2) for a, b in nibs]
    ch = min(nl, nw / 2)  # 45 degree nib sides
    # taper as drawn, at most half the way to the first slot (tall trays)
    tf = pick(fold_over_taper, min(0.125 * Hp, (slots[0][0] - c) / 2))

    checks = (
        ("allowances", min(Ap, Bp, Hp) > 0 and Hf > 0),
        ("height", Hp > 4 * T),
        ("corner_flap_length", 0 < Fr <= Bp / 2 - T / 2 + 1e-9),
        ("corner_flap_slant", g <= sl + 1e-9 and max(g, sl) < top - 1e-9),
        ("fold_over_taper", 0 <= tf and slots[0][0] - c > tf + 1e-9),
        ("nib_width", 0 < nw and slots[0][1] < slots[1][0] - T and slots[0][0] > c + T),
        ("nib_length", 0 < nl < Hf),
        ("tuck_length", 0 < Tl < Hp - T),
        ("tuck_corner_radius", 0 <= rt <= Tl + 1e-9 and 2 * rt <= Ap - 2 * ct),
        ("length", Ap > 2 * Ds + 2 * ct),
        ("grain", grain in ("unspecified", "vertical", "horizontal")),
        ("arc_segments", arc_segments >= 1),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)

    panels: list[Panel] = []
    edges: list[Edge] = []

    def crease(p, q, role, a, b, angle=FOLD_ANGLE):
        edges.append(Edge(p, q, LineType.CREASE, _INWARD, angle, role, (a, b)))

    def cut(p, q):
        edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE))

    # x along A, y front to back: front wall below the base, rear wall, lid
    # and tuck above it; end walls left and right.
    yR1 = Bp + Hp  # rear wall top = lid crease
    yL1 = yR1 + Ld  # tuck crease
    yT1 = yL1 + Tl

    # base, with the four slots notched into its ends --------------------------
    base = [(0.0, 0.0), (Ap, 0.0)]
    for a, b in slots:
        base += [(Ap, a), (Ap - Ds, a), (Ap - Ds, b), (Ap, b)]
    base += [(Ap, Bp), (0.0, Bp)]
    for a, b in reversed(slots):
        base += [(0.0, b), (Ds, b), (Ds, a), (0.0, a)]
    panels.append(Panel("base", PanelKind.PANEL, base, {"side": "base"}))
    panels.append(Panel("front", PanelKind.PANEL, rect(0.0, -Hp, Ap, 0.0),
                        {"side": "front", "fold_stage": "body"}))
    panels.append(Panel("rear", PanelKind.PANEL, rect(0.0, Bp, Ap, yR1),
                        {"side": "rear", "fold_stage": "body"}))
    crease((0.0, 0.0), (Ap, 0.0), EdgeRole.PANEL_CREASE, "base", "front")
    crease((0.0, Bp), (Ap, Bp), EdgeRole.PANEL_CREASE, "base", "rear")

    # corner flaps: on the front and rear walls at both ends, hinged on the
    # end creases' continuation, top edge T under the wall top
    for wall, y0, s in (("front", 0.0, -1.0), ("rear", Bp, 1.0)):
        for end, x0, e in (("end_1", 0.0, -1.0), ("end_2", Ap, 1.0)):
            name = f"corner_flap_{wall}_{end}"
            poly = [(x0, y0 + s * g), (x0 + e * Fr, y0 + s * max(g, sl)),
                    (x0 + e * Fr, y0 + s * top), (x0, y0 + s * top)]
            if s * e < 0:
                poly.reverse()
            panels.append(Panel(name, PanelKind.FLAP, poly,
                                {"role": "corner", "closure": end, "parent": wall,
                                 "fold_layer": -1.0, "fold_stage": "corner"}))
            crease((x0, y0 + s * g), (x0, y0 + s * top), EdgeRole.FLAP_CREASE, wall, name)

    # end walls (slots split their creases) and fold-overs with nibs ----------
    for end, x0, e in (("end_1", 0.0, -1.0), ("end_2", Ap, 1.0)):
        wall, over = f"end_wall_{end}", f"fold_over_{end}"
        xr, xf = x0 + e * He, x0 + e * (He + Hf)  # rim crease, free edge
        panels.append(Panel(wall, PanelKind.PANEL, rect(min(x0, xr), c, max(x0, xr), Bp - c),
                            {"side": end, "fold_stage": "ends", "inside_measure": False}))
        ys = [c] + [v for ab in slots for v in ab] + [Bp - c]
        for u, v in zip(ys[0::2], ys[1::2]):
            crease((x0, u), (x0, v), EdgeRole.PANEL_CREASE, "base", wall)
        xd = x0 - e * Ds  # the slot's far side, in the base
        for u, v in slots:
            cut((x0, u), (x0, v))
            cut((x0, u), (xd, u))
            cut((xd, u), (xd, v))
            cut((xd, v), (x0, v))
        # fold-over free edge, from y = c + taper up to Bp - c - taper, nibs out
        free = [(xf, c + tf)]
        for a, b in nibs:
            free += [(xf, a), (xf + e * nl, a + ch), (xf + e * nl, b - ch), (xf, b)]
        free += [(xf, Bp - c - tf)]
        poly = [(xr, c)] + free + [(xr, Bp - c)]
        # a narrow nib is a triangle: drop its repeated tip
        poly = [q for k, q in enumerate(poly)
                if k == 0 or abs(q[0] - poly[k - 1][0]) > 1e-9 or abs(q[1] - poly[k - 1][1]) > 1e-9]
        if e < 0:
            poly.reverse()
        panels.append(Panel(over, PanelKind.PANEL, poly,
                            {"side": end, "parent": wall, "fold_layer": 2.0,
                             "fold_stage": "fold_over"}))
        crease((xr, c), (xr, Bp - c), EdgeRole.FLAP_CREASE, wall, over, angle=180.0)

    # lid and tuck ---------------------------------------------------------------
    panels.append(Panel("lid", PanelKind.FLAP, rect(0.0, yR1, Ap, yL1),
                        {"role": "lid", "closure": "lid", "parent": "rear",
                         "fold_stage": "lid"}))
    crease((0.0, yR1), (Ap, yR1), EdgeRole.FLAP_CREASE, "rear", "lid")
    x0, x1 = ct, Ap - ct
    # tuck outline from (x0, yL1) round to (x1, yL1), tagged for arcs
    tuck_run = [((x0, yL1), None)]
    if rt > 0:
        tuck_run += [((x0, yT1 - rt), ((x0 + rt, yT1 - rt), True)),
                     ((x0 + rt, yT1), None), ((x1 - rt, yT1), ((x1 - rt, yT1 - rt), True)),
                     ((x1, yT1 - rt), None)]
    else:
        tuck_run += [((x0, yT1), None), ((x1, yT1), None)]
    tuck_run.append(((x1, yL1), None))
    tuck_poly = [tuck_run[0][0]]
    for (p, tag), (q, _) in zip(tuck_run, tuck_run[1:]):
        tuck_poly.extend(arc_points(tag[0], p, q, tag[1], arc_segments) if tag else [q])
    tuck_poly = [pt for k, pt in enumerate(tuck_poly)
                 if k == 0 or abs(pt[0] - tuck_poly[k - 1][0]) > 1e-9
                 or abs(pt[1] - tuck_poly[k - 1][1]) > 1e-9]
    tuck_poly.reverse()  # counter-clockwise
    panels.append(Panel("tuck", PanelKind.FLAP, tuck_poly,
                        {"role": "tuck", "closure": "lid", "parent": "lid",
                         "fold_stage": "tuck"}))
    crease((x0, yL1), (x1, yL1), EdgeRole.FLAP_CREASE, "lid", "tuck")

    # outline, counter-clockwise from the front wall's lower left corner --------
    def end_run(x0, e):
        """Outline along one end from the front to the rear (end_2) as
        points; end_1 is reversed by the caller."""
        xr, xf = x0 + e * He, x0 + e * (He + Hf)
        pts = [(x0, -top), (x0 + e * Fr, -top), (x0 + e * Fr, -max(g, sl)), (x0, -g),
               (x0, c), (xr, c), (xf, c + tf)]
        for a, b in nibs:
            pts += [(xf, a), (xf + e * nl, a + ch), (xf + e * nl, b - ch), (xf, b)]
        pts += [(xf, Bp - c - tf), (xr, Bp - c), (x0, Bp - c), (x0, Bp + g),
                (x0 + e * Fr, Bp + max(g, sl)), (x0 + e * Fr, Bp + top), (x0, Bp + top)]
        return pts

    ring: list = [((0.0, -Hp), None), ((Ap, -Hp), None)]
    ring += [(p, None) for p in end_run(Ap, 1.0)]
    ring += [((Ap, yR1), None), ((Ap, yL1), None)]
    # the tuck, right to left (reverse of its run, arcs turning back)
    rev = []
    for k in range(len(tuck_run) - 1, -1, -1):
        tag = tuck_run[k - 1][1] if k else None
        rev.append((tuck_run[k][0], None if tag is None else (tag[0], not tag[1])))
    ring += rev
    ring += [((0.0, yL1), None), ((0.0, yR1), None)]
    ring += [(p, None) for p in reversed(end_run(0.0, -1.0))]
    edges.extend(ring_edges(ring))

    metadata = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "outside",
        "erection": "M/A",  # as listed in the ECMA code
        "dimensions": dimensions,
        "input": {"A": A, "B": B, "H": H},
        "board_thickness": T,
        "allowances": {"length": aA, "width": aB, "height": aH},
        "crease_to_crease": {"A": Ap, "B": Bp, "H": Hp},
        "stages": STAGES,
        "end_wall": {"height": He, "fold_over": Hf, "slot_depth": Ds,
                     "nibs": [list(n) for n in nibs], "slots": [list(s) for s in slots]},
        "lid": {"depth": Ld, "tuck_length": Tl, "tuck_corner_radius": rt,
                "tuck_end_clearance": ct},
        "grain": None if grain == "unspecified" else {
            "axis": "y" if grain == "vertical" else "x", "kind": "MD",
            "label": "fibre (machine) direction"},
        "unconfirmed": ["corner_flap_length", "corner_flap_slant", "fold_over_taper",
                        "nib_width", "nib_length", "tuck_length", "tuck_corner_radius"],
        "params": {
            "dimensions": dimensions,
            "length_allowance": aA,
            "width_allowance": aB,
            "height_allowance": aH,
            "corner_flap_length": Fr,
            "corner_flap_slant": sl,
            "fold_over_taper": tf,
            "nib_width": nw,
            "nib_length": nl,
            "tuck_length": Tl,
            "tuck_corner_radius": rt,
            "grain": grain,
            "arc_segments": int(arc_segments),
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
              auto="0 for crease, 5T for inside"),
        Param("width_allowance", "B allowance",
              tooltip="Added to B to get the base width on the blank",
              auto="0 for crease, T for inside"),
        Param("height_allowance", "H allowance",
              tooltip="Added to H to get the wall height on the blank",
              auto="0 for crease, T for inside"),
        Param("corner_flap_length", "Corner flap length",
              tooltip="How far each corner flap reaches along the end wall",
              auto="min(H, B/2 - T)", unconfirmed=True),
        Param("corner_flap_slant", "Corner flap slant",
              tooltip="How far the corner flap's edge on the base side rises "
                      "towards its tip", auto="0.27 x H", unconfirmed=True),
        Param("fold_over_taper", "Fold-over taper",
              tooltip="How far each end of the fold-over panels' free edge is "
                      "cut back", auto="0.125 x H, at most half the way to the first nib",
              unconfirmed=True),
        Param("nib_width", "Nib width",
              tooltip="Width of each of the two nibs on a fold-over's edge",
              auto="B/5", unconfirmed=True),
        Param("nib_length", "Nib length",
              tooltip="How far each nib reaches past the fold-over's edge, into "
                      "its slot in the base", auto="1.5T", unconfirmed=True),
        Param("tuck_length", "Tuck flap length",
              tooltip="Depth of the lid's tuck flap", auto="0.25 x H",
              unconfirmed=True),
        Param("tuck_corner_radius", "Tuck corner radius",
              tooltip="Radius of the tuck flap's two corners",
              auto="tuck length, at most half the tuck's width", unconfirmed=True),
        Param("grain", "Grain (MD)", kind="choice", default="unspecified",
              choices=("unspecified", "vertical", "horizontal"),
              tooltip="Fibre (machine) direction on the blank as drawn: vertical "
                      "runs front to back. ECMA gives the symbol, not a rule"),
        Param("arc_segments", "Arc samples", kind="int", default=16, minimum=1,
              tooltip="Points per arc in panel polygons (the cut edges keep "
                      "exact arcs)"),
    ),
)
