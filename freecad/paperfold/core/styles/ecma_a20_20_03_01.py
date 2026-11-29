"""ECMA A20.20.03.01: reverse tuck end folding carton.

Written from the ECMA code's published conventions and first-principles
geometry, not from any pattern book. What each number rests on:

Confirmed in the ECMA Code of Folding Carton Design Styles (revised
edition September 2009, as published by ECMA in "ECMA Codes EN 2022")
    * The code: group A (long-seam-glued, rectangular surfaces), bottom
      closure 20 and top closure 20 ("tuck in flap closure system"), the
      bottom tuck flap on panel 03 and the top tuck flap on panel 01.
      "Panels are numbered from the glue seam from 1 to 4" (Group A
      matrix, p. 17). The former code is A2120 (conversion table).
      A tuck flap on panels 1 and 3, which face each other, is what makes
      the two ends tuck in opposite directions: a reverse tuck end.
    * Dimensions are A x B x H in mm, "taken from centre to centre of the
      folding or creasing lines", preferably on the flat blank (p. 6).
    * A is the base dimension "parallel to the hinge of the flap which
      closes last" (the lid), B the other base dimension, H "the
      perpendicular distance between the flaps which are closed first at
      the top and the bottom (the side flaps)" (p. 7).
    * Drawings are "printed side up (i.e. the outer side of the finished
      carton)" (p. 8). So this pattern is viewed from the outside and every
      inward fold is a mountain fold; line codes are CL, FL, PL (p. 6).
    * The generic layout on p. 25 (glue flap on panel 1, dust flaps on the
      two B panels at both ends, their slanted edge facing the panel the
      tuck flap slides down) is the topology used here. ECMA drawings are
      unscaled and generic (p. 8), so no proportions were taken from them.

First-principles defaults (geometry, not quoted figures)
    * Panels are exactly A, B, A, B and the side-flap creases H apart,
      because ECMA dimensions are already crease-centre values. With
      ``dimensions="inside"`` one caliper T is added to each (a wall's mid
      plane sits T/2 outside its inner face, on both sides).
    * ``dust_flap_clearance`` = T: relief at the dust flap hinge's plain
      end. Hinges sit on the walls' mid-planes, so a dust flap starting T
      from the corner crease clears the wall's inner face by T/2.
    * ``dust_flap_tuck_clearance`` = dust_flap_clearance + T: relief at the
      end facing the panel the tuck slides down. The tuck lies one caliper
      inside that panel, so this end needs one caliper more to clear the
      tuck by the same T/2. (Until milestone 6 both ends had T, which the
      fold preview showed puts the dust flap's root T/2 into the tuck; the
      dust flap hinge is now Bp - 3T long.)
    * ``tuck_side_clearance`` = T, by the same argument across A.
    * ``tuck_seam_clearance`` = tuck_side_clearance + T on the tuck's side
      next to panel 4 (the glue seam). The glue flap lies one caliper
      inside panel 4, so that side of the tuck needs one caliper more, the
      same argument as for the dust flaps. With T on both sides the fold
      check found the bottom tuck running into the glue flap (1.2 mm^3 at
      60 x 30 x 120, T 0.5); 2T was adopted as the default on 2026-11-28.
    * ``lid_depth`` = Bp - T: the lid hinges on panel 1's mid-plane and its
      tuck flap must lie one caliper inside panel 3.
    * ``lid_crease_offset`` = T: the lid closes on top of the dust flaps,
      one caliper above their creases, so the A panels run T past the side
      flap creases at both ends. 0 puts every end crease on one line.

Unconfirmed defaults (explicit parameters; override them per converter)
    * ``tuck_length`` = min(max(B/2, 10 mm), 0.4 H)
    * ``tuck_corner_radius`` = 0.4 x tuck_length
    * ``dust_flap_length`` = min((A - T)/2 - T, B): no longer than the two
      dust flaps can be without meeting; the cap at B is cosmetic.
    * ``dust_flap_taper`` = 0.25 x the dust flap's hinge length
    * ``glue_flap_width`` = min(15 mm, B/2); ``glue_flap_taper`` =
      0.3 x glue_flap_width
    * ``joint_gap`` = T: how much panel 4 is shortened at its free edge.
    No public source was found for any of these.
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
    simplify_ring,
)

STYLE = "ECMA A20.20.03.01"
NAME = "Reverse tuck end carton"
FORMER_CODE = "A2120"

FOLD_ANGLE = 90.0
_INWARD = Fold.MOUNTAIN  # viewed from the outside (printed side up)


STRAIGHT_STYLE = "ECMA A20.20.01.01"
STRAIGHT_NAME = "Straight tuck end carton"
STRAIGHT_FORMER_CODE = "A2320"


def _build(
    straight: bool,
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    dimensions: str = "crease",
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    lid_crease_offset: float | None = None,
    lid_depth: float | None = None,
    tuck_length: float | None = None,
    tuck_corner_radius: float | None = None,
    tuck_side_clearance: float | None = None,
    tuck_seam_clearance: float | None = None,
    dust_flap_length: float | None = None,
    dust_flap_clearance: float | None = None,
    dust_flap_tuck_clearance: float | None = None,
    dust_flap_taper: float | None = None,
    glue_flap_width: float | None = None,
    glue_flap_taper: float | None = None,
    joint_gap: float | None = None,
    arc_segments: int = 16,
    grain: str = "unspecified",
) -> FlatPattern:
    """Build the flat blank of a reverse (or, with ``straight``, straight)
    tuck end carton.

    Parameters
    ----------
    length, width, height
        ECMA A, B and H in mm. A runs along the lid hinge.
    board_thickness
        Paperboard caliper T in mm.
    dimensions
        ``"crease"`` (default, the ECMA convention: A, B, H are crease
        centre to crease centre) or ``"inside"`` (inner dimensions of the
        erected carton; the allowances then default to T each).
    length_allowance, width_allowance, height_allowance
        Added to A, B, H to get the panel sizes on the blank. Defaults 0
        for ``"crease"`` and T for ``"inside"``.
    lid_crease_offset, lid_depth
        How far the lid creases sit beyond the side flap creases, and the
        lid's depth from its hinge to the tuck flap crease.
    tuck_length, tuck_corner_radius, tuck_side_clearance, tuck_seam_clearance
        Tuck flap depth, the radius of its two free corners, and how much
        narrower than the lid it is on its plain side and on the side next
        to the glue seam (panel 4).
    dust_flap_length, dust_flap_clearance, dust_flap_tuck_clearance, dust_flap_taper
        Dust (side) flap depth, the relief left at the plain end of its
        hinge and at the end facing the tuck flap, and how far its slanted
        (tuck side) edge is set back at the tip.
    glue_flap_width, glue_flap_taper
        Glue flap width, and how far each end of its free edge is cut back.
    joint_gap
        Panel 4 is shortened by this much at its free edge.
    arc_segments
        Points per arc in panel polygons (the edges keep the exact arcs).
    grain
        Fibre (machine) direction of the board on the blank as drawn:
        ``"vertical"`` (along H), ``"horizontal"`` (across the panels) or
        ``"unspecified"``. ECMA marks it with the MD / CD fibre direction
        symbol (p. 6) but gives no rule for choosing it, so there is no
        default; the exporters draw an arrow when it is set.
    """
    A, B, H, T = (float(v) for v in (length, width, height, board_thickness))
    for name, v in (("length", A), ("width", B), ("height", H), ("board_thickness", T)):
        if not v > 0:
            raise error("{name} must be positive, got {value}", name=name, value=v)
    if dimensions not in ("crease", "inside"):
        raise error("dimensions must be 'crease' or 'inside'")
    base = 0.0 if dimensions == "crease" else T

    def pick(v: float | None, default: float) -> float:
        return default if v is None else float(v)

    aA = pick(length_allowance, base)
    aB = pick(width_allowance, base)
    aH = pick(height_allowance, base)
    Ap, Bp, Hp = A + aA, B + aB, H + aH
    if min(Ap, Bp, Hp) <= 0:
        raise error("allowances leave no panel")

    o = pick(lid_crease_offset, T)
    Ld = pick(lid_depth, Bp - T)
    Tl = pick(tuck_length, min(max(0.5 * Bp, 10.0), 0.4 * Hp))
    r = pick(tuck_corner_radius, 0.4 * Tl)
    ct = pick(tuck_side_clearance, T)
    cs = pick(tuck_seam_clearance, ct + T)
    c = pick(dust_flap_clearance, T)
    cu = pick(dust_flap_tuck_clearance, c + T)
    Dl = pick(dust_flap_length, min(0.5 * (Ap - T) - T, Bp))
    G = pick(glue_flap_width, min(15.0, 0.5 * Bp))
    tg = pick(glue_flap_taper, 0.3 * G)
    jg = pick(joint_gap, T)

    checks = (
        # a closure stacks up to two calipers inside each end
        ("height", Hp > 4 * T),
        ("lid_crease_offset", o >= 0),
        ("lid_depth", Ld > 0),
        ("tuck_length", 0 < Tl < Hp),
        ("tuck_side_clearance", 0 <= ct and Ap - ct - cs > 0),
        ("tuck_seam_clearance", 0 <= cs and Ap - ct - cs > 0),
        ("tuck_corner_radius", 0 <= r <= Tl and 2 * r <= Ap - ct - cs),
        ("dust_flap_clearance", 0 <= c and Bp - 2 * c > 0),
        ("dust_flap_tuck_clearance", 0 <= cu and Bp - c - cu > 0),
        ("dust_flap_length", 0 < Dl and 2 * Dl <= Ap - T + 1e-9),
        ("glue_flap_width", G > 0),
        ("glue_flap_taper", 0 <= tg < Hp / 2),
        ("joint_gap", 0 <= jg < Bp - c),
        ("arc_segments", arc_segments >= 1),
        ("grain", grain in ("unspecified", "vertical", "horizontal")),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)

    x0, x1, x2, x3 = 0.0, Ap, Ap + Bp, 2 * Ap + Bp
    x4 = 2 * Ap + 2 * Bp - jg
    # Right end of panel 4's dust flap hinges: flush with the free edge
    # unless the clearance asks for more than the joint gap gives. The tuck
    # lands on panel 3 at the top and on panel 1 at the bottom, so the
    # tuck side relief cu is at x2 / x3 on top and at x1 / the seam below.
    def free_end(clear):
        return x4 if jg - clear >= -1e-9 else x4 + jg - clear

    # Straight tuck (A20.20.01.01): both tucks on panel 1, both land on
    # panel 3, so the bottom closure is the top one mirrored.
    r4t, r4b = free_end(c), free_end(c if straight else cu)
    spans = {
        "panel_2_top": (x1 + c, x2 - cu), "panel_4_top": (x3 + cu, r4t),
        "panel_2_bottom": (x1 + cu, x2 - c), "panel_4_bottom": (x3 + c, r4b),
    }
    if straight:
        spans["panel_2_bottom"] = (x1 + c, x2 - cu)
        spans["panel_4_bottom"] = (x3 + cu, r4b)
    dust_w = {k: b - a for k, (a, b) in spans.items()}
    if min(dust_w.values()) <= 0:
        raise error("dust flap clearance leaves no dust flap")
    d = pick(dust_flap_taper, 0.25 * min(dust_w.values()))
    if not 0 <= d < min(dust_w.values()):
        raise out_of_range("dust_flap_taper")
    yb, yt = -o, Hp + o  # ends of the A panels (lid creases)

    panels: list[Panel] = []
    edges: list[Edge] = []

    def crease(p, q, role, a, b):
        edges.append(Edge(p, q, LineType.CREASE, _INWARD, FOLD_ANGLE, role, (a, b)))

    # Glue flap and body ------------------------------------------------------
    panels.append(
        Panel("glue_flap", PanelKind.GLUE_TAB,
              [(0.0, 0.0), (0.0, Hp), (-G, Hp - tg), (-G, tg)],
              {"joint": "glued", "side": "inside", "attached_to": "panel_1"})
    )
    crease((0.0, 0.0), (0.0, Hp), EdgeRole.JOINT_CREASE, "glue_flap", "panel_1")
    body = [
        ("panel_1", "A", rect(x0, yb, x1, yt)),
        ("panel_2", "B", rect(x1, 0.0, x2, Hp)),
        ("panel_3", "A", rect(x2, yb, x3, yt)),
        ("panel_4", "B", rect(x3, 0.0, x4, Hp)),
    ]
    for k, (name, side, poly) in enumerate(body, start=1):
        panels.append(Panel(name, PanelKind.PANEL, poly, {"side": side, "ecma_panel": k}))
    for x, a, b in ((x1, "panel_1", "panel_2"), (x2, "panel_2", "panel_3"),
                    (x3, "panel_3", "panel_4")):
        crease((x, 0.0), (x, Hp), EdgeRole.PANEL_CREASE, a, b)

    # Tuck closures: lid plus tuck flap -------------------------------------------
    def tuck_closure(where, parent, xa, xb, y0, s, ca, cb):
        """Lid hinged at y0 on [xa, xb], growing in direction s (+1 up, -1 down);
        the tuck is ca narrower at xa and cb at xb."""
        lid, tuck = f"lid_{where}", f"tuck_{where}"
        yl = y0 + s * Ld
        ye = yl + s * Tl
        panels.append(Panel(lid, PanelKind.FLAP, _ccw(rect(xa, min(y0, yl), xb, max(y0, yl))),
                            {"closure": where, "role": "lid", "parent": parent}))
        crease((xa, y0), (xb, y0), EdgeRole.FLAP_CREASE, parent, lid)
        ta, tb = xa + ca, xb - cb
        crease((ta, yl), (tb, yl), EdgeRole.FLAP_CREASE, lid, tuck)
        # tuck outline from (ta, yl) round to (tb, yl), as segments and arcs
        path = _tuck_path(ta, tb, yl, ye, r, s)
        poly = [(ta, yl)]
        for p, q, cen in path:
            poly.extend(arc_points(cen, p, q, s > 0, arc_segments) if cen else [q])
        panels.append(Panel(tuck, PanelKind.FLAP, _ccw(poly),
                            {"closure": where, "role": "tuck", "parent": lid}))
        return path

    # The seam side: x0 on panel 1's lid (next to the glue flap crease), x3
    # on panel 3's lid (next to panel 4, which the glue flap lies inside).
    top_path = tuck_closure("top", "panel_1", x0, x1, yt, +1, cs, ct)
    if straight:
        bot_path = tuck_closure("bottom", "panel_1", x0, x1, yb, -1, cs, ct)
    else:
        bot_path = tuck_closure("bottom", "panel_3", x2, x3, yb, -1, ct, cs)

    # Dust flaps -----------------------------------------------------------------
    def dust(where, parent, xa, xb, y0, s, taper_left):
        name = f"{parent}_dust_{where}"
        y1 = y0 + s * Dl
        if taper_left:
            poly = [(xa, y0), (xb, y0), (xb, y1), (xa + d, y1)]
        else:
            poly = [(xa, y0), (xb, y0), (xb - d, y1), (xa, y1)]
        panels.append(Panel(name, PanelKind.FLAP, _ccw(poly),
                            {"closure": where, "role": "dust", "parent": parent}))
        crease((xa, y0), (xb, y0), EdgeRole.FLAP_CREASE, parent, name)

    # The slanted edge faces the panel the tuck flap slides down: panel 3 at
    # the top, panel 1 at the bottom.
    dust("top", "panel_2", *spans["panel_2_top"], Hp, +1, taper_left=False)
    dust("top", "panel_4", *spans["panel_4_top"], Hp, +1, taper_left=True)
    dust("bottom", "panel_2", *spans["panel_2_bottom"], 0.0, -1, taper_left=not straight)
    dust("bottom", "panel_4", *spans["panel_4_bottom"], 0.0, -1, taper_left=straight)

    # Outline, counter-clockwise from panel 1's bottom left corner. Each entry
    # is (point, tag) where tag describes the segment leaving the point:
    # None for a line, or the arc's (centre, clockwise).
    ring: list[tuple[tuple[float, float], object]] = []

    def go(*pts):
        for p in pts:
            ring.append((p, None))

    def go_path(start, path):
        # path is a list of (p, q, centre); entries before start already added
        ring.append((start, path[0][2] and (path[0][2], False)))
        for p, q, cen in path[1:]:
            ring.append((p, (cen, False) if cen else None))

    if straight:
        go((x0, yb), (x0, yb - Ld))
        go_path((x0 + cs, yb - Ld), bot_path)
        go((x1 - ct, yb - Ld), (x1, yb - Ld), (x1, yb), (x1, 0.0), (x1 + c, 0.0),
           (x1 + c, -Dl), (x2 - cu - d, -Dl), (x2 - cu, 0.0), (x2, 0.0), (x2, yb),
           (x3, yb), (x3, 0.0), (x3 + cu, 0.0), (x3 + cu + d, -Dl), (r4b, -Dl),
           (r4b, 0.0))
    else:
        go((x0, yb), (x1, yb), (x1, 0.0), (x1 + cu, 0.0), (x1 + cu + d, -Dl),
           (x2 - c, -Dl), (x2 - c, 0.0), (x2, 0.0), (x2, yb), (x2, yb - Ld))
        go_path((x2 + ct, yb - Ld), bot_path)
        go((x3 - cs, yb - Ld), (x3, yb - Ld), (x3, yb), (x3, 0.0), (x3 + c, 0.0),
           (x3 + c, -Dl), (r4b - d, -Dl), (r4b, 0.0))
    if r4b < x4:
        go((x4, 0.0))
    go((x4, Hp))
    if r4t < x4:
        go((r4t, Hp))
    go((r4t, Hp + Dl), (x3 + cu + d, Hp + Dl), (x3 + cu, Hp), (x3, Hp), (x3, yt),
       (x2, yt), (x2, Hp), (x2 - cu, Hp), (x2 - cu - d, Hp + Dl), (x1 + c, Hp + Dl),
       (x1 + c, Hp), (x1, Hp), (x1, yt + Ld))
    go_path((x1 - ct, yt + Ld), _reverse_path(top_path))
    go((x0 + cs, yt + Ld), (x0, yt + Ld), (x0, Hp), (-G, Hp - tg), (-G, tg), (0.0, 0.0))
    ring = simplify_ring(ring)
    for k, (p, tag) in enumerate(ring):
        q = ring[(k + 1) % len(ring)][0]
        if tag is None:
            edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE))
        else:
            cen, cw = tag
            edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE, center=cen,
                              clockwise=cw))

    style = STRAIGHT_STYLE if straight else STYLE
    metadata = {
        "style": style,
        "name": STRAIGHT_NAME if straight else NAME,
        "former_code": STRAIGHT_FORMER_CODE if straight else FORMER_CODE,
        "units": "mm",
        "viewed_from": "outside",
        "erection": "M/A",  # as listed in the ECMA code
        "dimensions": dimensions,
        "input": {"A": A, "B": B, "H": H},
        "board_thickness": T,
        "allowances": {"length": aA, "width": aB, "height": aH},
        "crease_to_crease": {"A": Ap, "B": Bp, "H": Hp},
        "lid": {"crease_offset": o, "depth": Ld},
        "tuck": {"length": Tl, "corner_radius": r, "side_clearance": ct,
                 "seam_clearance": cs},
        "dust_flap": {"length": Dl, "clearance": c, "tuck_clearance": cu, "taper": d},
        "joint": {
            "type": "glued",
            "panel": "panel_1",
            "side": "inside",
            "gap": jg,
            "glue_flap_width": G,
            "glue_flap_taper": tg,
        },
        "grain": None if grain == "unspecified" else {
            "axis": "y" if grain == "vertical" else "x", "kind": "MD",
            "label": "fibre (machine) direction"},
        "unconfirmed": [
            "tuck_length", "tuck_corner_radius", "dust_flap_length",
            "dust_flap_taper", "glue_flap_width", "glue_flap_taper", "joint_gap",
        ],
        # every keyword argument as actually used, defaults resolved
        "params": {
            "dimensions": dimensions,
            "length_allowance": aA,
            "width_allowance": aB,
            "height_allowance": aH,
            "lid_crease_offset": o,
            "lid_depth": Ld,
            "tuck_length": Tl,
            "tuck_corner_radius": r,
            "tuck_side_clearance": ct,
            "tuck_seam_clearance": cs,
            "dust_flap_length": Dl,
            "dust_flap_clearance": c,
            "dust_flap_tuck_clearance": cu,
            "dust_flap_taper": d,
            "glue_flap_width": G,
            "glue_flap_taper": tg,
            "joint_gap": jg,
            "arc_segments": int(arc_segments),
            "grain": grain,
        },
    }
    return FlatPattern(style, panels, edges, metadata)


def generate(*args, **kwargs) -> FlatPattern:
    return _build(False, *args, **kwargs)


def generate_straight(*args, **kwargs) -> FlatPattern:
    return _build(True, *args, **kwargs)


def _signature():
    import inspect

    sig = inspect.signature(_build)
    return sig.replace(parameters=list(sig.parameters.values())[1:])


generate.__signature__ = generate_straight.__signature__ = _signature()
generate.__doc__ = generate_straight.__doc__ = _build.__doc__


def _tuck_path(ta, tb, yl, ye, r, s):
    """Tuck flap outline from (ta, yl) to (tb, yl) via its free edge at ye.

    Returns a list of (start, end, centre) with centre None for lines. The
    path runs counter-clockwise when s = -1 (bottom flap, traversed left to
    right below the crease) and clockwise when s = +1; callers reverse it.
    """
    if r <= 0:
        return [((ta, yl), (ta, ye), None), ((ta, ye), (tb, ye), None),
                ((tb, ye), (tb, yl), None)]
    yr = ye - s * r
    return [
        ((ta, yl), (ta, yr), None),
        ((ta, yr), (ta + r, ye), (ta + r, yr)),
        ((ta + r, ye), (tb - r, ye), None),
        ((tb - r, ye), (tb, yr), (tb - r, yr)),
        ((tb, yr), (tb, yl), None),
    ]


def _reverse_path(path):
    return [(q, p, cen) for p, q, cen in reversed(path)]


def _ccw(poly):
    from ..pattern import polygon_area

    return poly if polygon_area(poly) > 0 else list(reversed(poly))


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="ECMA",
    length=Dimension("A (along the lid hinge)",
                     "ECMA A: panel length along the hinge of the lid"),
    width=Dimension("B", "ECMA B: the other base dimension"),
    height=Dimension("H (between the end creases)",
                     "ECMA H: height between the side flap creases"),
    params=(
        Param("dimensions", "Dimensions are", kind="choice", default="crease",
              choices=("crease", "inside"), main=True,
              tooltip="crease: A, B, H crease centre to crease centre (the ECMA "
                      "convention); inside: inner dimensions of the carton"),
        Param("length_allowance", "A allowance",
              tooltip="Added to A to get the panel size on the blank",
              auto="0 for crease, T for inside"),
        Param("width_allowance", "B allowance",
              tooltip="Added to B to get the panel size on the blank",
              auto="0 for crease, T for inside"),
        Param("height_allowance", "H allowance",
              tooltip="Added to H to get the panel size on the blank",
              auto="0 for crease, T for inside"),
        Param("lid_crease_offset", "Lid crease offset",
              tooltip="How far the lid creases sit beyond the side flap creases",
              auto="T"),
        Param("lid_depth", "Lid depth",
              tooltip="Depth of the lid from its hinge to the tuck flap crease",
              auto="B - T"),
        Param("tuck_length", "Tuck flap length",
              tooltip="Depth of the tuck flap",
              auto="min(max(B/2, 10), 0.4 H)", unconfirmed=True),
        Param("tuck_corner_radius", "Tuck corner radius",
              tooltip="Radius of the tuck flap's two free corners",
              auto="0.4 x tuck length", unconfirmed=True),
        Param("tuck_side_clearance", "Tuck side clearance",
              tooltip="How much narrower than the lid the tuck flap is on its "
                      "plain side",
              auto="T"),
        Param("tuck_seam_clearance", "Tuck seam side clearance",
              tooltip="How much narrower than the lid the tuck flap is on the "
                      "side next to the glue seam, where the glue flap lies one "
                      "caliper inside panel 4",
              auto="tuck side clearance + T"),
        Param("dust_flap_length", "Dust flap length",
              tooltip="Depth of the dust (side) flaps",
              auto="min((A - T)/2 - T, B)", unconfirmed=True),
        Param("dust_flap_clearance", "Dust flap clearance",
              tooltip="Relief at the plain end of the dust flap hinge", auto="T"),
        Param("dust_flap_tuck_clearance", "Dust flap tuck clearance",
              tooltip="Relief at the end of the dust flap hinge facing the "
                      "tuck flap, which lies one caliper inside that wall",
              auto="dust flap clearance + T"),
        Param("dust_flap_taper", "Dust flap taper",
              tooltip="How far the dust flap's slanted edge is set back at the tip",
              auto="0.25 x hinge length", unconfirmed=True),
        Param("glue_flap_width", "Glue flap width",
              tooltip="Width of the glue flap", auto="min(15, B/2)",
              unconfirmed=True),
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
        Param("arc_segments", "Arc samples", kind="int", default=16, minimum=1,
              tooltip="Points per arc in panel polygons (the cut edges keep "
                      "exact arcs)"),
    ),
)
