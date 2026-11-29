"""FEFCO 0427: one-piece folder with double end walls and a tuck-in lid
(the common die-cut mailer / e-commerce box).

FEFCO Code 12th edition (2022), p. 53, read at 330 dpi, the default: the
same layout with two locking tabs and slots per end (centred a quarter of
B from each wall) instead of one, and lid side flaps about H deep with
rounded corners (``lid_flap_shape``, measured on the page's vector paths)
instead of the 11th edition's half-height tapered ones; ``edition="2007"`` or
``lock_tab_count=1`` gives the 11th edition's single tab. 0427.1, new in
the 12th edition, the two-piece variant, is built here too
(``_variant="0427.1"``, see :mod:`fefco_0427_1`).

Confirmed in the FEFCO code (International Fibreboard Case Code, 11th ed.,
2007, p. 44, layout 0427, erection M): one blank, no manufacturer's joint.
Across the layout: front wall H, base B, rear wall H, lid B and the lid's
front tuck flap with rounded corners; L runs the other way. At both L ends
of the base a double end wall: an outer panel, a pair of creases close
together (the rim), an inner panel ending in a locking tab, and a slot for
that tab at the base crease. The front and rear walls carry ears at both
ends, the lid carries tapered side flaps at both ends. Dimensions inside
L x B x H (p. 5), drawn from the inside (p. 5), so every crease here is a
valley (inward bend).

First-principles geometry (mid-plane hinges, as for the other styles)
    * Layers in each end wall, from outside in: outer panel, ear (one
      caliper in), inner panel (two in), lid side flap (three in). So the
      rim is 2T wide, and inside L is measured between the inner panels'
      faces: ``length_allowance`` = 5T (2.5T per end). The ears and lid
      side flaps hinge on the drawn crease line, as FEFCO draws them, and
      lie one and three calipers in (``fold_layer``); the board takes the
      difference at the crease.
    * ``width_allowance`` = T (single front and rear walls),
      ``height_allowance`` = T (base face to lid underside).
    * The lid rests on the end walls' rims: outer end panel H - T (to the
      rim), inner panel H - 1.5T (from the rim down to the base's face),
      locking tab T long (through the base), slot 3T deep from the crease
      (the tab lies 1.5T to 2.5T in) and T wider than the tab.
    * Lid depth B - T, so the tuck lies one caliper inside the front wall
      (as for the ECMA tuck); the tuck is 3T short of each end (clears the
      inner end panels by T/2).
    * End panels T in from the front and rear wall creases, ears T clear
      of the base and 2T clear of the wall top (T/2 under the rim), lid
      side flaps T in from the rear crease and 2T from the tuck crease.

Unconfirmed defaults (explicit parameters)
    * ``ear_length`` = B/2 - T (the most that leaves 2T between the ears;
      FEFCO's drawing shows a little under half B)
    * ``lid_flap_length`` = H + allowance - T, ``lid_flap_taper`` = 0.18
      and ``lid_flap_corner_radius`` = 0.15 x lid flap length (12th
      edition, as drawn); 11th edition ("tapered"): 0.5 x the
      score-to-score height, taper 0.35 x, square corners
    * ``tuck_length`` = height - 2T (FEFCO draws the tuck nearly full
      depth), ``tuck_corner_radius`` = 0.6 x tuck length
    * ``lock_tab_width`` = min(0.3 x B, 40 mm)
    No public source was found for these.
"""

from __future__ import annotations

import math

from ..messages import error, out_of_range

from .. import grain as _grain

from ..params import FEFCO_EDITIONS, Dimension, Param, StyleSchema
from ..pattern import (
    Edge,
    EdgeRole,
    FlatPattern,
    Fold,
    LineType,
    Panel,
    PanelKind,
    arc_points,
    polygon_area,
    rect,
    simplify_ring,
)
from . import _slotted

STYLE = "FEFCO 0427"
NAME = "Folder with double end walls and tuck-in lid (mailer)"
STYLE_0421 = "FEFCO 0421"
NAME_0421 = "Folder with double end walls and plain tuck-in lid"
STYLE_04271 = "FEFCO 0427.1"
NAME_04271 = "Two-piece folder with double end walls and tuck-in lid"

FOLD_ANGLE = 90.0
EDITIONS = FEFCO_EDITIONS
STAGES = ["body", "ears", "end", "rim", "inner", "lid_flaps", "lid"]
STAGES_04271 = ["body", "ears", "assemble", "end", "rim", "inner", "lid_flaps", "lid"]
BLANK_GAP = 20.0  # mm between the 0427.1 body and lid blanks on the drawing
LID_FLAP_SHAPES = ("auto", "rounded", "tapered")


def _fillet_reach(r: float, d: float, depth: float) -> float:
    """Distance from a lid side flap's free corner to the tangent points of
    a fillet of radius ``r`` (slant cut back ``d`` over ``depth``)."""
    return r * math.tan(math.atan2(depth, d) / 2)


def _reverse_run(run: list) -> list:
    """A run of (point, tag of the segment to the next point) in reverse
    order: each arc moves to its other end and turns the other way; the
    new last point gets a line (its segment leaves the run)."""
    out = []
    for k in range(len(run) - 1, -1, -1):
        tag = run[k - 1][1] if k else None
        out.append((run[k][0], None if tag is None else (tag[0], not tag[1])))
    return out


def _tuck_parts(panels, crease, xL1, xT1, ty0, ty1, Tl, r, inset, ears, cut_corners,
                Er, Rr, g, arc_segments) -> list:
    """Add the tuck (crease at x = xL1, free edge at xT1, from ty0 to
    ty1 along L) and its ears; returns the tuck's outline path, segments
    (start, end, arc centre or None) from (xL1, ty0) round to (xL1, ty1)."""
    if ears:
        xe, R = xL1 + g, Rr
        lo, hi = ty0 - Er, ty1 + Er
        tuck_path = [((xL1, ty0), (xe, ty0), None), ((xe, ty0), (xe, lo), None),
                     ((xe, lo), (xT1 - R, lo), None),
                     ((xT1 - R, lo), (xT1, lo + R), (xT1 - R, lo + R)),
                     ((xT1, lo + R), (xT1, hi - R), None),
                     ((xT1, hi - R), (xT1 - R, hi), (xT1 - R, hi - R)),
                     ((xT1 - R, hi), (xe, hi), None), ((xe, hi), (xe, ty1), None),
                     ((xe, ty1), (xL1, ty1), None)]
        tuck_path = [seg for seg in tuck_path if abs(seg[0][0] - seg[1][0]) > 1e-9
                     or abs(seg[0][1] - seg[1][1]) > 1e-9]
    elif cut_corners:
        # side slanting in at angle th from the hinge end, filleted (radius
        # r) into the free edge; the fillet centre is r from both lines
        import math

        yc = inset  # the fillet centre's (and the free edge's) inset
        rr = math.hypot(yc, Tl - r)
        if not (rr > 0 and r <= rr):
            raise out_of_range("tuck_corner_inset")
        th = math.acos(r / rr) - math.atan2(Tl - r, yc)  # slant angle
        if th < -1e-9:
            raise out_of_range("tuck_corner_inset")
        sn, cs = math.sin(th), math.cos(th)
        t1 = (Tl - r + r * sn, yc - r * cs)  # where the slant meets the fillet
        a0, a1 = (xL1 + t1[0], ty0 + t1[1]), (xL1 + t1[0], ty1 - t1[1])
        tuck_path = [((xL1, ty0), a0, None)]
        if r > 0:
            tuck_path.append((a0, (xT1, ty0 + yc), (xT1 - r, ty0 + yc)))
        tuck_path.append(((xT1, ty0 + yc), (xT1, ty1 - yc), None))
        if r > 0:
            tuck_path.append(((xT1, ty1 - yc), a1, (xT1 - r, ty1 - yc)))
        tuck_path.append((a1, (xL1, ty1), None))
        tuck_path = [seg for seg in tuck_path if abs(seg[0][0] - seg[1][0]) > 1e-9
                     or abs(seg[0][1] - seg[1][1]) > 1e-9]
    elif r > 0:
        tuck_path = [((xL1, ty0), (xT1 - r, ty0), None),
                     ((xT1 - r, ty0), (xT1, ty0 + r), (xT1 - r, ty0 + r)),
                     ((xT1, ty0 + r), (xT1, ty1 - r), None),
                     ((xT1, ty1 - r), (xT1 - r, ty1), (xT1 - r, ty1 - r)),
                     ((xT1 - r, ty1), (xL1, ty1), None)]
    else:
        tuck_path = [((xL1, ty0), (xT1, ty0), None), ((xT1, ty0), (xT1, ty1), None),
                     ((xT1, ty1), (xL1, ty1), None)]
    if ears:
        tuck_poly = rect(xL1, ty0, xT1, ty1)
    else:
        tuck_poly = [(xL1, ty0)]
        for p, q, cen in tuck_path:
            tuck_poly.extend(arc_points(cen, p, q, False, arc_segments) if cen else [q])
        tuck_poly.pop()  # last point is (xL1, ty1), keep it once
        tuck_poly.append((xL1, ty1))
    panels.append(Panel("tuck", PanelKind.FLAP, tuck_poly,
                        {"role": "tuck", "closure": "lid", "parent": "lid",
                         "fold_stage": "lid_flaps"}))
    crease((xL1, ty1), (xL1, ty0), EdgeRole.FLAP_CREASE, "lid", "tuck")
    if ears:
        # each ear, counter-clockwise; the arcs as in the tuck path
        for end, yc in (("end_1", ty0), ("end_2", ty1)):
            if end == "end_1":
                pts = [(xe, lo), (xT1 - R, lo)]
                pts += arc_points((xT1 - R, lo + R), (xT1 - R, lo), (xT1, lo + R), False,
                                  arc_segments) if R > 0 else []
                pts += [(xT1, yc), (xe, yc)]
            else:
                pts = [(xe, yc), (xT1, yc), (xT1, hi - R)]
                pts += arc_points((xT1 - R, hi - R), (xT1, hi - R), (xT1 - R, hi), False,
                                  arc_segments) if R > 0 else []
                pts += [(xe, hi)]
            poly = []
            for pt in pts:
                if not poly or abs(pt[0] - poly[-1][0]) > 1e-9 or abs(pt[1] - poly[-1][1]) > 1e-9:
                    poly.append(pt)
            if abs(poly[0][0] - poly[-1][0]) < 1e-9 and abs(poly[0][1] - poly[-1][1]) < 1e-9:
                poly.pop()
            nm = f"tuck_ear_{end}"
            panels.append(Panel(nm, PanelKind.FLAP, poly,
                                {"role": "tuck_ear", "closure": "lid", "parent": "tuck",
                                 "fold_layer": -1.0, "fold_stage": "lid_flaps"}))
            a, b = ((xe, yc), (xT1, yc)) if end == "end_2" else ((xT1, yc), (xe, yc))
            crease(a, b, EdgeRole.FLAP_CREASE, "tuck", nm)
    return tuck_path


def _build(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    ear_length: float | None = None,
    ear_lead_in_width: float | None = None,
    ear_lead_in_depth: float | None = None,
    lid_flap_length: float | None = None,
    lid_flap_taper: float | None = None,
    lid_flap_shape: str = "auto",
    lid_flap_corner_radius: float | None = None,
    tuck_length: float | None = None,
    tuck_corner_radius: float | None = None,
    tuck_ears: str = "yes",
    tuck_corners: str = "round",
    tuck_corner_inset: float | None = None,
    tuck_ear_length: float | None = None,
    tuck_ear_radius: float | None = None,
    lock_tabs: str = "yes",
    lock_tab_width: float | None = None,
    lock_tab_count: int | None = None,
    edition: str = "2022",
    lid_wall_ear_length: float | None = None,
    arc_segments: int = 16,
    _variant: str = "0427",
) -> FlatPattern:
    """Flat blank of a 0427 mailer from inside L x B x H.

    Parameters
    ----------
    length, width, height
        Inside L (along the hinge of the lid), B (front to back), H.
    board_thickness
        Board caliper T in mm.
    length_allowance, width_allowance, height_allowance
        Added to L, B, H for the crease-to-crease base and wall sizes;
        defaults 5T, T, T (see the module docstring).
    ear_length
        How far the ears on the front and rear walls reach into the end
        walls.
    ear_lead_in_width, ear_lead_in_depth
        The lead-in at each ear's tip, as the 12th edition draws it (p. 51
        and p. 53): the ear's edge on the base side steps back to
        min(0.1 H, width) (at least the clearance T) at ``depth`` from the
        tip, then slants out to ``width`` from the base crease at the tip,
        so the ear slides past the base into the end wall. Width T or less:
        no lead-in (the 11th edition's plain ear).
    lid_flap_length, lid_flap_taper
        Depth of the lid's side flaps and how far each side is cut back at
        the tip.
    lid_flap_shape, lid_flap_corner_radius
        ``"rounded"``: side flaps about H deep (H + allowance - T, so the tip
        stays clear of the base), sides slanting in 0.18 of the depth, the
        free corners rounded (radius 0.15 of the depth), as the 12th
        edition draws 0427 and 0427.1 (p. 53, measured on the vector
        paths); ``"tapered"``: half the wall height deep, sides cut back
        0.35 of the depth, square corners, as the 11th edition draws 0427;
        ``"auto"`` (default): rounded, or tapered for ``edition="2007"``.
        The corner radius applies to either shape (0 = square).
    tuck_length, tuck_corner_radius
        Depth of the lid's front tuck flap and the radius of its corners
        (the corner radius is used only without tuck ears).
    tuck_corners, tuck_corner_inset
        Without tuck ears: ``"round"`` corners (radius
        ``tuck_corner_radius``) or ``"cut"`` corners as the 12th edition
        draws 0421: the sides slant in from the hinge ends and are rounded
        (``tuck_corner_radius``) into the free edge, which starts
        ``tuck_corner_inset`` in from each end (drawn: inset about half the
        tuck depth, radius about a quarter, a slant of about 16 degrees).
    tuck_ears, tuck_ear_length, tuck_ear_radius
        ``"yes"`` (as FEFCO draws it): the tuck has an ear at each end,
        hinged on the end crease line, which folds in along the end wall;
        how far it reaches along B and the radius of its far lower corner
        (equal to the reach and the ear's depth, the default, it is a
        quarter circle, so tuck and ears together read as the near
        semicircular end of the drawing).
    lock_tabs
        ``"yes"``: inner end panels end in a locking tab that goes into a
        slot in the base; ``"no"``: plain inner panels, no slots.
    lock_tab_width
        Width of each locking tab.
    lock_tab_count
        Locking tabs per inner end panel: 1 (centred, as the 11th edition
        draws 0427) or 2 (centred at a quarter of B from each wall, as the
        12th edition draws 0427 and 0421). Default from ``edition``.
    edition
        FEFCO Code edition whose drawing sets the defaults: ``"2022"``
        (12th, two locking tabs per end) or ``"2007"`` (11th, one).
    lid_wall_ear_length
        0427.1 only: how far the ears of the lid piece's rear wall reach
        into the end walls.
    arc_segments
        Points per arc in panel polygons (cut edges keep exact arcs).
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    if lock_tabs not in ("yes", "no"):
        raise error("lock_tabs must be 'yes' or 'no'")
    if tuck_ears not in ("yes", "no"):
        raise error("tuck_ears must be 'yes' or 'no'")
    two = _variant == "0427.1"  # body and a separate lid piece
    flaps = _variant in ("0427", "0427.1")  # 0421: a plain lid, no side flaps
    if edition not in EDITIONS:
        raise error("edition must be '2022' or '2007'")
    if lock_tab_count is None:
        lock_tab_count = 2 if edition == "2022" else 1
    if int(lock_tab_count) not in (1, 2):
        raise out_of_range("lock_tab_count")
    ntab = int(lock_tab_count)

    def pick(v, default):
        return default if v is None else float(v)

    # Layers in the end wall from the outside in: outer panel 0, ears, inner
    # panel k, lid side flaps k + 1. 0427.1 has one more ear layer (the lid
    # piece's rear wall ears, outside the body's).
    nk = 3 if two else 2
    aL = pick(length_allowance, (2 * nk + 1) * T)
    aB = pick(width_allowance, T)
    aH = pick(height_allowance, T)
    Lp, Bp, Hp = L + aL, W + aB, H + aH
    El = pick(ear_length, Bp / 2 - T)
    # ear lead-in as drawn: 0427 and 0427.1 (p. 53) tip 0.2 H in over the
    # last quarter of the ear, 0421 (p. 51) 0.15 H over the last third;
    # the 11th edition's ears are plain
    if _variant == "0421":
        wl_auto, ld_auto = 0.15 * Hp, 0.33 * El
    else:
        wl_auto, ld_auto = (0.2 * Hp if edition == "2022" else 0.0), 0.25 * El
    wl = pick(ear_lead_in_width, wl_auto)
    ld = pick(ear_lead_in_depth, ld_auto)
    lead = wl > T + 1e-9 and ld > 1e-9
    s1 = max(T, min(0.1 * Hp, wl))  # where the lead-in starts, from the base crease
    if lid_flap_shape not in LID_FLAP_SHAPES:
        raise error("lid_flap_shape must be 'auto', 'rounded' or 'tapered'")
    shape = lid_flap_shape
    if shape == "auto":
        shape = "tapered" if (edition == "2007" and not two) else "rounded"
    rounded = shape == "rounded"
    Fl = pick(lid_flap_length, Hp - T if rounded else 0.5 * Hp)
    d = pick(lid_flap_taper, (0.18 if rounded else 0.35) * Fl)
    fr = pick(lid_flap_corner_radius, 0.15 * Fl if rounded else 0.0)
    Tl = pick(tuck_length, Hp - 2 * T)
    if tuck_corners not in ("round", "cut"):
        raise error("tuck_corners must be 'round' or 'cut'")
    cut_corners = tuck_corners == "cut"
    r = pick(tuck_corner_radius, (0.27 if cut_corners else 0.6) * Tl)
    inset = pick(tuck_corner_inset, 0.5 * Tl)
    ears = tuck_ears == "yes"
    g = T  # tuck ear clearance under the lid
    Ed = Tl - g  # ear depth along the hinge
    Er = pick(tuck_ear_length, min(Ed, Bp - 3 * T))
    Rr = pick(tuck_ear_radius, min(Er, Ed))
    wt = pick(lock_tab_width, min(0.3 * Bp, 40.0) if ntab == 1 else min(0.2 * Bp, 30.0))
    tabs = lock_tabs == "yes"

    He = Hp - T  # outer end panel, base crease to rim
    Hi = Hp - 1.5 * T  # inner end panel, rim to the base's face
    rim_w = nk * T  # the rim spans the layers inside the outer panel
    Tt = T  # locking tab length
    Ds = (nk + 1) * T  # slot depth from the crease
    Ld = Bp if two else Bp - T  # lid depth to the tuck crease
    c = T  # end panel relief at the wall creases
    ty0, ty1 = (nk + 1) * T, Lp - (nk + 1) * T  # tuck extent along L
    e = 2 * T if two else 0.0  # 0427.1: body walls end this far in from the end creases
    Es = pick(lid_wall_ear_length, min(0.35 * Bp, El))
    ly_lid = T if two else 0.0  # 0427.1: lid piece T in from the end creases

    xF0, xF1 = 0.0, Hp
    xB1 = xF1 + Bp
    # 0427.1: the body's rear wall stops T short, its top edge T/2 under the
    # lid, which hinges on the lid piece's wall outside it
    xR1 = xB1 + (Hp - T if two else Hp)
    if two:  # the lid piece, right of the body: its rear wall, lid, tuck
        xs0 = xR1 + BLANK_GAP
        xs1 = xs0 + Hp
        xL1 = xs1 + Ld
        fa = xs1 + 2 * T  # lid side flap hinge, clear of the body's rear wall
    else:
        xL1 = xR1 + Ld
        fa = xR1 + T  # lid side flap hinge
    xT1 = xL1 + Tl
    fb = xL1 - T
    xm = (xF1 + xB1) / 2
    tab_x = [xm] if ntab == 1 else [xF1 + Bp / 4, xB1 - Bp / 4]  # tab centres
    slots = [(t - wt / 2 - T / 2, t + wt / 2 + T / 2) for t in tab_x]
    sx0, sx1 = slots[0][0], slots[-1][1]  # outermost slot edges

    checks = (
        # the ears span the wall less T at the base and 2T at the top; the
        # 0427.1 body's rear wall is T lower
        ("allowances", min(Lp, Bp, Hp) > 0 and Hp > (4 if two else 3) * T),
        ("ear_length", 0 < El <= Bp / 2 - T / 2 + 1e-9),
        ("ear_lead_in_width", 0 <= wl and (not lead or wl < (xR1 - xB1) - 2 * T)),
        ("ear_lead_in_depth", 0 <= ld < El),
        ("lid_flap_length", not flaps or 0 < Fl <= Hp - T + 1e-9),
        ("lid_flap_taper", not flaps or 0 <= d < (fb - fa) / 2),
        ("lid_flap_corner_radius", not flaps or (
            fr >= 0 and 2 * _fillet_reach(fr, d, Fl) <= fb - fa - 2 * d + 1e-9
            and _fillet_reach(fr, d, Fl) <= math.hypot(d, Fl) + 1e-9)),
        ("tuck_length", 0 < Tl < Hp - T / 2),
        ("tuck_corner_radius", 0 <= r <= Tl and 2 * r <= ty1 - ty0),
        ("tuck_corner_inset", not cut_corners or (r <= inset and 2 * inset < ty1 - ty0)),
        ("tuck_ear_length", not ears or 0 < Er <= Bp - 2 * T),
        ("tuck_ear_radius", not ears or (Ed > 0 and 0 <= Rr <= min(Er, Ed) + 1e-9)),
        ("lid_wall_ear_length", not two or 0 < Es <= Bp - T),
        ("lock_tab_width", not tabs or (0 < wt and sx1 - sx0 < Bp - 2 * c
                                        and (ntab == 1 or slots[0][1] < slots[1][0] - T))),
        # the tuck ears fold in one caliper inside each end: 3T between
        ("length", ty1 - ty0 > (3 * T if ears else 0) and Lp > 2 * Ds + T),
        ("arc_segments", arc_segments >= 1),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)

    panels: list[Panel] = []
    edges: list[Edge] = []

    def crease(p, q, role, a, b):
        edges.append(Edge(p, q, LineType.CREASE, Fold.VALLEY, FOLD_ANGLE, role, (a, b)))

    def cut(p, q):
        edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE))

    # Base (first, so the fold preview keeps it put) ---------------------------
    if tabs:
        base_poly = [(xF1, 0.0)]
        for a, b in slots:
            base_poly += [(a, 0.0), (a, Ds), (b, Ds), (b, 0.0)]
        base_poly += [(xB1, 0.0), (xB1, Lp)]
        for a, b in reversed(slots):
            base_poly += [(b, Lp), (b, Lp - Ds), (a, Lp - Ds), (a, Lp)]
        base_poly += [(xF1, Lp)]
    else:
        base_poly = rect(xF1, 0.0, xB1, Lp)
    panels.append(Panel("base", PanelKind.PANEL, base_poly, {"side": "base"}))
    panels.append(Panel("front", PanelKind.PANEL, rect(xF0, e, xF1, Lp - e), {"side": "front"}))
    panels.append(Panel("rear", PanelKind.PANEL, rect(xB1, e, xR1, Lp - e), {"side": "rear"}))
    crease((xF1, e), (xF1, Lp - e), EdgeRole.PANEL_CREASE, "front", "base")
    crease((xB1, e), (xB1, Lp - e), EdgeRole.PANEL_CREASE, "base", "rear")

    # Lid and tuck --------------------------------------------------------------
    def add_lid(x0: float, parent: str) -> list:
        """Lid from x0 to the tuck crease, tuck and tuck ears; returns the
        tuck's outline path."""
        panels.append(Panel("lid", PanelKind.FLAP, rect(x0, ly_lid, xL1, Lp - ly_lid),
                            {"role": "lid", "closure": "lid", "parent": parent,
                             "fold_stage": "lid"}))
        crease((x0, ly_lid), (x0, Lp - ly_lid), EdgeRole.FLAP_CREASE, parent, "lid")
        return add_tuck()

    def add_tuck() -> list:
        return _tuck_parts(panels, crease, xL1, xT1, ty0, ty1, Tl, r, inset, ears,
                           cut_corners, Er, Rr, g, arc_segments)

    tuck_path = [] if two else add_lid(xR1, "rear")

    def ear_floor(wall: str) -> list:
        """A body ear's edge on the base side, (x, v) from the hinge (v =
        -e) to the tip (v = El - e), v measured out from the end crease."""
        xf, dirn = (xF1, -1.0) if wall == "front" else (xB1, 1.0)
        pts = [(xf + dirn * T, -e)]
        if lead:
            pts += [(xf + dirn * T, El - e - ld)]
            if s1 > T + 1e-9:  # no step on a low wall (0.1 H under T)
                pts += [(xf + dirn * s1, El - e - ld)]
            pts += [(xf + dirn * wl, El - e)]
        else:
            pts += [(xf + dirn * T, El - e)]
        return pts

    def flap_run(y0, s) -> list:
        """A lid side flap's free outline from (fa, y0) to (fb, y0), as
        (point, tag of the segment to the next point) in that order."""
        def Y(v):
            return y0 + s * v
        if fr <= 0:
            return [((fa, y0), None), ((fa + d, Y(Fl)), None), ((fb - d, Y(Fl)), None),
                    ((fb, y0), None)]
        sl = math.hypot(d, Fl)
        ux, uy = d / sl, Fl / sl
        t = _fillet_reach(fr, d, Fl)
        cw = s > 0  # end_2 runs left to right turning right
        return [((fa, y0), None),
                ((fa + d - t * ux, Y(Fl - t * uy)), ((fa + d + t, Y(Fl - fr)), cw)),
                ((fa + d + t, Y(Fl)), None),
                ((fb - d - t, Y(Fl)), ((fb - d - t, Y(Fl - fr)), cw)),
                ((fb - d + t * ux, Y(Fl - t * uy)), None),
                ((fb, y0), None)]

    def flap_poly(y0, s) -> list:
        """The flap's panel polygon (arcs sampled), counter-clockwise."""
        run = flap_run(y0, s)
        poly = [run[0][0]]
        for (p, tag), (q, _) in zip(run, run[1:]):
            poly.extend(arc_points(tag[0], p, q, tag[1], arc_segments) if tag else [q])
        return poly if s < 0 else list(reversed(poly))

    # Per end: ears, double end wall, lid side flap ------------------------------
    for end, y0, s in (("end_1", 0.0, -1.0), ("end_2", Lp, 1.0)):
        def Y(v):
            return y0 + s * v

        def box(xa, va, xb, vb):
            return rect(xa, min(Y(va), Y(vb)), xb, max(Y(va), Y(vb)))

        for wall, xa, xb in (("front", xF0 + 2 * T, xF1 - T),
                             ("rear", xB1 + T, xR1 - 2 * T)):
            nm = f"ear_{wall}_{end}"
            # 0427.1: hinged where the shortened wall ends, two calipers in
            # (inside the lid piece's ears); 0427: on the end crease line,
            # one caliper in
            if lead:
                top = xa if wall == "front" else xb
                epoly = [(x, Y(v)) for x, v in ear_floor(wall)] + [(top, Y(El - e)),
                                                                   (top, Y(-e))]
                if polygon_area(epoly) < 0:
                    epoly.reverse()
            else:
                epoly = box(xa, -e, xb, El - e)
            panels.append(Panel(nm, PanelKind.FLAP, epoly,
                                {"role": "ear", "closure": end, "parent": wall,
                                 "fold_layer": 0.0 if two else -1.0, "fold_stage": "ears"}))
            crease((xa, Y(-e)), (xb, Y(-e)), EdgeRole.FLAP_CREASE, wall, nm)

        outer, rim, inner = f"end_outer_{end}", f"end_rim_{end}", f"end_inner_{end}"
        a, b = xF1 + c, xB1 - c
        panels.append(Panel(outer, PanelKind.PANEL, box(a, 0.0, b, He),
                            {"side": end, "fold_stage": "end"}))
        if tabs:
            xs = [a] + [v for ab in slots for v in ab] + [b]
            for u, v in zip(xs[0::2], xs[1::2]):
                crease((u, y0), (v, y0), EdgeRole.FLAP_CREASE, "base", outer)
            for u, v in slots:
                cut((u, y0), (v, y0))
                cut((u, y0), (u, Y(-Ds)))
                cut((u, Y(-Ds)), (v, Y(-Ds)))
                cut((v, Y(-Ds)), (v, y0))
        else:
            crease((a, y0), (b, y0), EdgeRole.FLAP_CREASE, "base", outer)
        panels.append(Panel(rim, PanelKind.FLAP, box(a, He, b, He + rim_w),
                            {"role": "rim", "closure": end, "parent": outer,
                             "fold_stage": "rim", "inside_measure": False}))
        crease((a, Y(He)), (b, Y(He)), EdgeRole.FLAP_CREASE, outer, rim)
        vi = He + rim_w + Hi
        if tabs:
            ipoly = [(a, He + rim_w), (b, He + rim_w), (b, vi)]
            for t in reversed(tab_x):
                ipoly += [(t + wt / 2, vi), (t + wt / 2, vi + Tt), (t - wt / 2, vi + Tt),
                          (t - wt / 2, vi)]
            ipoly += [(a, vi)]
        else:
            ipoly = [(a, He + rim_w), (b, He + rim_w), (b, vi), (a, vi)]
        ipoly = [(x, Y(v)) for x, v in ipoly]
        if s < 0:
            ipoly = list(reversed(ipoly))
        panels.append(Panel(inner, PanelKind.PANEL, ipoly,
                            {"side": end, "fold_stage": "inner", "lock_tab": tabs}))
        crease((a, Y(He + rim_w)), (b, Y(He + rim_w)), EdgeRole.FLAP_CREASE, rim, inner)

        if not flaps or two:
            continue
        nm = f"lid_flap_{end}"
        panels.append(Panel(nm, PanelKind.FLAP, flap_poly(y0, s),
                            {"role": "dust", "closure": "lid", "parent": "lid",
                             "fold_layer": -3.0, "fold_stage": "lid_flaps"}))
        crease((fa, y0), (fb, y0), EdgeRole.FLAP_CREASE, "lid", nm)

    # Outline, counter-clockwise from the front wall's lower free corner ----------
    def end_run(y0, s):
        """Outline along one end, left to right, as (point, tag of the
        segment to the next point); the caller reverses the top one
        (s = +1) with :func:`_reverse_run`."""
        def Y(v):
            return y0 + s * v

        vi = He + rim_w + Hi
        if two:
            w = Y(-e)  # where the shortened walls end
            pts = [(xF0, w), (xF0 + 2 * T, w), (xF0 + 2 * T, Y(El - e))]
            pts += [(x, Y(v)) for x, v in reversed(ear_floor("front"))]
            pts += [(xF1, w), (xF1, y0), (xF1 + c, y0), (xF1 + c, Y(vi))]
            for t in (tab_x if tabs else ()):
                pts += [(t - wt / 2, Y(vi)), (t - wt / 2, Y(vi + Tt)),
                        (t + wt / 2, Y(vi + Tt)), (t + wt / 2, Y(vi))]
            pts += [(xB1 - c, Y(vi)), (xB1 - c, y0), (xB1, y0), (xB1, w)]
            pts += [(x, Y(v)) for x, v in ear_floor("rear")]
            pts += [(xR1 - 2 * T, Y(El - e)), (xR1 - 2 * T, w), (xR1, w)]
            return [(p, None) for p in pts]
        pts = [(xF0, y0), (xF0 + 2 * T, y0), (xF0 + 2 * T, Y(El))]
        pts += [(x, Y(v)) for x, v in reversed(ear_floor("front"))]
        pts += [(xF1 + c, y0), (xF1 + c, Y(vi))]
        if tabs:
            for t in tab_x:
                pts += [(t - wt / 2, Y(vi)), (t - wt / 2, Y(vi + Tt)),
                        (t + wt / 2, Y(vi + Tt)), (t + wt / 2, Y(vi))]
        pts += [(xB1 - c, Y(vi)), (xB1 - c, y0)]
        pts += [(x, Y(v)) for x, v in ear_floor("rear")]
        pts += [(xR1 - 2 * T, Y(El)), (xR1 - 2 * T, y0)]
        run = [(p, None) for p in pts]
        if flaps:
            run += flap_run(y0, s)
        return run + [((xL1, y0), None)]

    def outline(ring) -> None:
        """Cut edges round a ring of (point, tag of the segment leaving it:
        None for a line, (centre, clockwise) for an arc)."""
        ring = simplify_ring(ring)
        for k, (p, tag) in enumerate(ring):
            q = ring[(k + 1) % len(ring)][0]
            if tag is None:
                edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE))
            else:
                cen, cw = tag
                edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE, center=cen,
                                  clockwise=cw))

    ring: list[tuple[tuple[float, float], object]] = end_run(0.0, -1.0)
    for p, q, cen in tuck_path:  # up the tuck side
        ring.append((p, (cen, False) if cen else None))
    if not two:
        ring.append(((xL1, ty1), None))
    ring.extend(_reverse_run(end_run(Lp, 1.0)))
    outline(ring)

    place = None
    if two:
        # The lid piece: its rear wall stands outside the body's rear wall
        # (bottom edge at xs0, lid crease at xs1), T in from each end
        # crease, with ears that fold in one caliper in, between the outer
        # end panel and the body's ears; then lid, tuck and lid side flaps.
        nbody = len(panels)
        ly0, ly1 = T, Lp - T
        panels.append(Panel("lid_wall", PanelKind.PANEL, rect(xs0, ly0, xs1, ly1),
                            {"side": "rear", "inside_measure": False}))
        for end, y0, s in (("end_1", ly0, -1.0), ("end_2", ly1, 1.0)):
            nm = f"ear_lid_wall_{end}"
            panels.append(Panel(nm, PanelKind.FLAP,
                                rect(xs0 + T, min(y0, y0 + s * Es), xs1 - 2 * T,
                                     max(y0, y0 + s * Es)),
                                {"role": "ear", "closure": end, "parent": "lid_wall",
                                 "fold_layer": 0.0, "fold_stage": "ears"}))
            crease((xs0 + T, y0), (xs1 - 2 * T, y0), EdgeRole.FLAP_CREASE, "lid_wall", nm)
        tuck_path = add_lid(xs1, "lid_wall")
        for end, y0, s in (("end_1", ly0, -1.0), ("end_2", ly1, 1.0)):
            nm = f"lid_flap_{end}"
            panels.append(Panel(nm, PanelKind.FLAP, flap_poly(y0, s),
                                {"role": "dust", "closure": "lid", "parent": "lid",
                                 "fold_layer": -float(nk), "fold_stage": "lid_flaps"}))
            crease((fa, y0), (fb, y0), EdgeRole.FLAP_CREASE, "lid", nm)
        for q in panels[nbody:]:
            q.metadata["piece"] = "lid"
        for q in panels[:nbody]:
            q.metadata["piece"] = "body"

        def lid_run(y0, s):
            def Y(v):
                return y0 + s * v
            return ([(p, None) for p in ((xs0, y0), (xs0 + T, y0), (xs0 + T, Y(Es)),
                                         (xs1 - 2 * T, Y(Es)), (xs1 - 2 * T, y0))]
                    + flap_run(y0, s) + [((xL1, y0), None)])

        ring = lid_run(ly0, -1.0)
        for p, q, cen in tuck_path:
            ring.append((p, (cen, False) if cen else None))
        ring.append(((xL1, ty1), None))
        ring.extend(_reverse_run(lid_run(ly1, 1.0)))
        outline(ring)
        # Folded, the lid piece lies with its rear wall flat and the lid
        # rising to +z; turn it so the wall stands at x = xB1 + T (one
        # caliper outside the body's rear wall, inside face towards the
        # box), its bottom edge at z = 0 and the lid crease at z = Hp, where
        # the body's lid would hinge.
        place = [0.0, 0.0, -1.0, xB1 + T, 0.0, 1.0, 0.0, 0.0,
                 1.0, 0.0, 0.0, -xs0, 0.0, 0.0, 0.0, 1.0]

    metadata = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "inside",
        "erection": "M",
        "inside": {"length": L, "width": W, "height": H},
        "board_thickness": T,
        "allowances": {"length": aL, "width": aB, "height": aH},
        "crease_to_crease": {"length": Lp, "width": Bp, "height": Hp},
        "stages": STAGES_04271 if two else STAGES,
        "end_wall": {"outer": He, "rim": rim_w, "inner": Hi, "slot_depth": Ds,
                     "lock_tab_length": Tt},
        "lid": {"depth": Ld, "flap_length": Fl, "flap_taper": d,
                "flap_shape": shape, "flap_corner_radius": fr,
                "tuck_length": Tl, "tuck_corner_radius": r,
                "tuck_ears": ears, "tuck_ear_length": Er if ears else 0.0,
                "tuck_ear_radius": Rr if ears else 0.0},
        "unconfirmed": ["ear_length", "lid_flap_length", "lid_flap_taper",
                        "lid_flap_corner_radius",
                        "tuck_length", "tuck_corner_radius", "lock_tab_width"],
        "params": {
            "length_allowance": aL,
            "width_allowance": aB,
            "height_allowance": aH,
            "ear_length": El,
            "ear_lead_in_width": wl,
            "ear_lead_in_depth": ld,
            "lid_flap_length": Fl,
            "lid_flap_taper": d,
            "lid_flap_shape": lid_flap_shape,
            "lid_flap_corner_radius": fr,
            "tuck_length": Tl,
            "tuck_corner_radius": r,
            "tuck_ears": tuck_ears,
            "tuck_corners": tuck_corners,
            "tuck_corner_inset": inset,
            "tuck_ear_length": Er,
            "tuck_ear_radius": Rr,
            "lock_tabs": lock_tabs,
            "lock_tab_width": wt,
            "lock_tab_count": ntab,
            "edition": edition,
            "arc_segments": int(arc_segments),
        },
    }
    if two:
        metadata["style"], metadata["name"] = STYLE_04271, NAME_04271
        metadata["pieces"] = {"body": {"base": "base"},
                              "lid": {"base": "lid_wall", "place": place}}
        metadata["lid_wall"] = {"height": Hp, "ear_length": Es, "end_inset": T}
        metadata["wall_end_inset"] = e
        metadata["params"].pop("edition")
        metadata["params"]["lid_wall_ear_length"] = Es
        metadata["unconfirmed"].append("lid_wall_ear_length")
        return FlatPattern(STYLE_04271, panels, edges, metadata)
    if not flaps:
        metadata["style"], metadata["name"] = STYLE_0421, NAME_0421
        for k in ("flap_length", "flap_taper", "flap_shape", "flap_corner_radius",
                  "tuck_ear_length", "tuck_ear_radius"):
            metadata["lid"].pop(k, None)
        metadata["lid"]["tuck_ears"] = False
        for k in ("lid_flap_length", "lid_flap_taper", "lid_flap_shape",
                  "lid_flap_corner_radius", "tuck_ears", "tuck_ear_length",
                  "tuck_ear_radius", "edition"):
            metadata["params"].pop(k)
        metadata["unconfirmed"] = [u for u in metadata["unconfirmed"]
                                   if not u.startswith("lid_flap")]
        return FlatPattern(STYLE_0421, panels, edges, metadata)
    return FlatPattern(STYLE, panels, edges, metadata)


def generate(*args, **kwargs) -> FlatPattern:
    return _build(*args, **kwargs)


LOCK_TAB_COUNT = Param("lock_tab_count", "Locking tabs per end", kind="int",
                       minimum=1, auto="2 (12th edition), 1 (11th edition)",
                       tooltip="Locking tabs on each inner end panel: 1 (centred) or "
                               "2 (at a quarter of B from each wall)")
EDITION = Param("edition", "FEFCO Code edition", kind="choice", default="2022",
                choices=EDITIONS,
                tooltip="Which edition's drawing sets the defaults that differ: "
                        "2022 (12th) or 2007 (11th)")


def _public_signature(fn, drop=()):
    import inspect

    sig = inspect.signature(fn)
    return sig.replace(parameters=[p for p in sig.parameters.values()
                                   if not p.name.startswith("_") and p.name not in drop])


generate.__signature__ = _public_signature(_build, drop=("lid_wall_ear_length",))
generate.__doc__ = _build.__doc__

SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="FEFCO",
    length=Dimension("Length L (inside)", "Inside length, along the lid's hinge"),
    width=Dimension("Width W (inside)", "Inside depth, front wall to rear wall"),
    height=Dimension("Height H (inside)", "Inside height, base to lid"),
    params=(
        Param("length_allowance", "Length allowance",
              tooltip="Added to L for the base length between the end creases",
              auto="5T (double end walls, 2.5T per end)"),
        Param("width_allowance", "Width allowance",
              tooltip="Added to B for the base width between the wall creases",
              auto="T (one board caliper)"),
        Param("height_allowance", "Height allowance",
              tooltip="Added to H for the wall height", auto="T (one board caliper)"),
        Param("ear_length", "Ear length",
              tooltip="How far the front and rear walls' ears reach into the "
                      "end walls", auto="B/2 - T", unconfirmed=True),
        Param("ear_lead_in_width", "Ear lead-in width",
              tooltip="How far in from the base crease each ear's tip edge ends, "
                      "its base side slanting out to there (T or less: plain ear)",
              auto="0.2 x height (12th edition), 0 (11th)", unconfirmed=True),
        Param("ear_lead_in_depth", "Ear lead-in depth",
              tooltip="How far back from the ear's tip the lead-in slant starts",
              auto="0.25 x ear length", unconfirmed=True),
        Param("lid_flap_length", "Lid side flap length",
              tooltip="Depth of the lid's side flaps",
              auto="height + allowance - T (rounded), 0.5 x that height (tapered)",
              unconfirmed=True),
        Param("lid_flap_taper", "Lid side flap taper",
              tooltip="How far each side of the lid flaps is cut back at the tip",
              auto="0.18 x lid flap length (rounded), 0.35 x (tapered)",
              unconfirmed=True),
        Param("lid_flap_shape", "Lid side flap shape", kind="choice", default="auto",
              choices=LID_FLAP_SHAPES,
              tooltip="rounded: about H deep with rounded corners, as the 12th "
                      "edition draws it; tapered: half the height deep, as the "
                      "11th edition draws it; auto: by the edition"),
        Param("lid_flap_corner_radius", "Lid side flap corner radius",
              tooltip="Radius of the lid side flaps' two free corners (0: square)",
              auto="0.15 x lid flap length (rounded), 0 (tapered)", unconfirmed=True),
        Param("tuck_length", "Tuck flap length",
              tooltip="Depth of the lid's front tuck flap", auto="height - 2T",
              unconfirmed=True),
        Param("tuck_corner_radius", "Tuck corner radius",
              tooltip="Radius of the tuck flap's two corners",
              auto="0.6 x tuck length", unconfirmed=True),
        Param("tuck_ears", "Tuck ears", kind="choice", default="yes",
              choices=("yes", "no"),
              tooltip="The tuck has an ear at each end that folds in along the "
                      "end wall, as FEFCO draws it (no: a plain tuck with "
                      "rounded corners)"),
        Param("tuck_ear_length", "Tuck ear reach",
              tooltip="How far each tuck ear reaches along B from the front",
              auto="tuck length - T, at most B - 2T", unconfirmed=True),
        Param("tuck_corners", "Tuck corners", kind="choice", default="round",
              choices=("round", "cut"),
              tooltip="Without tuck ears: round corners, or cut corners (sides "
                      "slanting in from the hinge ends, rounded into the free "
                      "edge) as the 12th edition draws 0421"),
        Param("tuck_corner_inset", "Tuck corner inset",
              tooltip="With cut corners: how far in from each end the tuck's free "
                      "edge starts", auto="0.5 x tuck length", unconfirmed=True),
        Param("tuck_ear_radius", "Tuck ear radius",
              tooltip="Radius of the tuck ear's far lower corner; equal to the "
                      "reach and the ear depth it is a quarter circle",
              auto="min(reach, tuck length - T)", unconfirmed=True),
        Param("lock_tabs", "Locking tabs", kind="choice", default="yes",
              choices=("yes", "no"),
              tooltip="Inner end panels lock into slots in the base"),
        Param("lock_tab_width", "Locking tab width",
              tooltip="Width of each locking tab", auto="min(0.3 B, 40)",
              unconfirmed=True),
        LOCK_TAB_COUNT,
        EDITION,
        Param("arc_segments", "Arc samples", kind="int", default=16, minimum=1,
              tooltip="Points per arc in panel polygons (the cut edges keep "
                      "exact arcs)"),
    ),
)


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
