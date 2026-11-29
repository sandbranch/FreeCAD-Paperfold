"""FEFCO 0426: one-piece folder with a double front wall, ears on the end
walls and a tuck-in lid with rounded side flaps.

FEFCO Code 12th edition (2022), p. 53, read at 330 dpi, the default: the
same layout with three lock tabs and slots instead of two (centres read
off the drawing at 0.21, 0.5 and 0.79 of L); ``edition="2007"`` or
``lock_tab_count=2`` gives the 11th edition's two.

Read from the FEFCO code (International Fibreboard Case Code, 11th ed.,
2007, p. 44, layout 0426, erection M), zoomed to 500 dpi: one blank, no
manufacturer's joint. Across the layout, left to right: an inner front
panel whose free edge carries two lock tabs, a pair of close creases (the
rim), the outer front panel, base B, rear wall H, lid B and a tuck with
rounded corners; L runs the other way. Two short slots straddle the front
crease opposite the lock tabs. At both L ends of the base an end wall H,
as wide as the base, with an ear hinged on each of its side creases. The
front column, the rear wall and the lid stop a little short of the base's
end creases; the ears stop short of the base; the lid carries a side flap
at each end, rounded at both corners, the corner on the tuck side with
the larger radius. It is the 0427 construction turned through 90 degrees:
the double wall is the front wall, and the ears belong to the end walls.
Dimensions inside L x B x H (p. 5), drawn from the inside (p. 5), so every
crease is a valley.

First-principles geometry (mid-plane hinges, as for the other styles)
    * Front wall layers, from outside in: outer panel, ear (one caliper
      in), inner panel (two in). So the front ears are trapped between
      the two front panels, the inner panel's lock tabs hold the sandwich
      shut, and the rim is 2T wide. The rear ears lie one caliper inside
      the single rear wall. Both are hinged on the end wall's side creases,
      which coincide with the base's side creases, as FEFCO draws them.
    * ``width_allowance`` = 3T (inner front face 2.5T in, rear wall face
      T/2 in), ``length_allowance`` = T (single end walls),
      ``height_allowance`` = T (base face to the lid's underside).
    * Front column, rear wall and lid stop T short of the base's end
      creases, so they clear the end walls; the lid's side flaps hinge
      there, T inside the end walls, and so lie right against them.
    * End wall and outer front panel H - T (the lid rests on the rim and
      the end walls), inner front panel H - 1.5T down to the base's face,
      lock tabs T long, slots 3T deep from the front crease (the tab lies
      1.5T to 2.5T in) and T wider than the tab.
    * Ears T clear of the base and T short of the end wall's top (the
      front ears pass T/2 under the rim; FEFCO draws their top flush).
    * Lid depth B - 3T, so the tuck lies against the inner front panel;
      the tuck is 2T short of each lid end (T clear of the side flaps;
      FEFCO draws it as wide as the lid). Side flaps start 2T in from the
      rear crease (T/2 clear of the rear ears) and run to the tuck crease.

Unconfirmed defaults (explicit parameters), proportions read off the
drawing where it shows one
    * ``ear_length`` (front ears) = L/2 - T; ``rear_ear_length`` = the
      same, but at most H + T (FEFCO draws the rear ears shorter: on the
      blank they must stop short of the lid's side flaps)
    * ``lid_flap_length`` = H - 2T (drawn nearly full height),
      ``lid_flap_radius_rear`` = 0.4 x flap length,
      ``lid_flap_radius_front`` = 0.6 x flap length (both capped to fit)
    * ``tuck_length`` = height - 2T, ``tuck_corner_radius`` = 0.45 x tuck
      length
    * ``lock_tab_width`` = min(0.12 x L, 40 mm), ``lock_tab_offset`` (tab
      centre from each base end) = 0.16 x L
    No public source was found for these.
"""

from __future__ import annotations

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
    rect,
    ring_edges,
)
from . import _slotted

STYLE = "FEFCO 0426"
NAME = "Folder with double front wall, eared end walls and tuck-in lid"

FOLD_ANGLE = 90.0
STAGES = ["end", "ears", "body", "rim", "inner", "lid_flaps", "lid"]


def _seg_poly(segs, n):
    """Polygon points of a closed chain of (start, end, centre) segments,
    arcs counter-clockwise and sampled with ``n`` points."""
    pts = []
    for p, q, cen in segs:
        if cen is None:
            pts.append(p)
        else:
            pts.extend(arc_points(cen, p, q, False, n)[:-1])
    out = []
    for pt in pts:
        if not out or abs(pt[0] - out[-1][0]) > 1e-9 or abs(pt[1] - out[-1][1]) > 1e-9:
            out.append(pt)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < 1e-9 and abs(out[0][1] - out[-1][1]) < 1e-9:
        out.pop()
    return out


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    ear_length: float | None = None,
    rear_ear_length: float | None = None,
    lid_flap_length: float | None = None,
    lid_flap_radius_rear: float | None = None,
    lid_flap_radius_front: float | None = None,
    tuck_length: float | None = None,
    tuck_corner_radius: float | None = None,
    lock_tabs: str = "yes",
    lock_tab_width: float | None = None,
    lock_tab_offset: float | None = None,
    lock_tab_count: int | None = None,
    edition: str = "2022",
    arc_segments: int = 16,
) -> FlatPattern:
    """Flat blank of a 0426 folder from inside L x B x H.

    Parameters
    ----------
    length, width, height
        Inside L (along the lid's hinge), B (front to back), H.
    board_thickness
        Board caliper T in mm.
    length_allowance, width_allowance, height_allowance
        Added to L, B, H for the crease-to-crease base and wall sizes;
        defaults T, 3T, T (see the module docstring).
    ear_length, rear_ear_length
        How far the end walls' ears reach along L, on the front side
        (between the front panels) and on the rear side (inside the rear
        wall).
    lid_flap_length, lid_flap_radius_rear, lid_flap_radius_front
        Depth of the lid's side flaps and the radii of their two corners.
    tuck_length, tuck_corner_radius
        Depth of the lid's tuck and the radius of its corners.
    lock_tabs, lock_tab_width, lock_tab_offset, lock_tab_count
        ``"yes"``: the inner front panel ends in lock tabs that go into
        slots in the base, the outer two each ``lock_tab_offset`` (centre)
        from a base end, a third (``lock_tab_count`` 3) in the middle;
        ``"no"``: plain inner panel, no slots.
    edition
        FEFCO Code edition whose drawing sets the defaults: ``"2022"``
        (12th, p. 53: three lock tabs) or ``"2007"`` (11th, p. 44: two).
    arc_segments
        Points per arc in panel polygons (cut edges keep exact arcs).
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    if lock_tabs not in ("yes", "no"):
        raise error("lock_tabs must be 'yes' or 'no'")
    if edition not in FEFCO_EDITIONS:
        raise error("edition must be '2022' or '2007'")
    ntab = (3 if edition == "2022" else 2) if lock_tab_count is None else int(lock_tab_count)
    if ntab not in (2, 3):
        raise out_of_range("lock_tab_count")

    def pick(v, default):
        return default if v is None else float(v)

    aL = pick(length_allowance, T)
    aB = pick(width_allowance, 3 * T)
    aH = pick(height_allowance, T)
    Lp, Bp, Hp = L + aL, W + aB, H + aH
    c = T  # front column, rear wall and lid short of the base's end creases
    He = Hp - T  # end wall and outer front panel (to the rim)
    Hi = Hp - 1.5 * T  # inner front panel, rim to the base's face
    Tt = T  # lock tab length
    Ds = 3 * T  # slot depth from the front crease
    Ld = Bp - 3 * T  # lid depth to the tuck crease
    El = pick(ear_length, Lp / 2 - T)
    Er = pick(rear_ear_length, min(Lp / 2 - T, Hp + T))
    Fl = pick(lid_flap_length, Hp - 2 * T)
    fw = Ld - 2 * T  # lid side flap hinge length
    rr = pick(lid_flap_radius_rear, min(0.4 * Fl, 0.4 * fw))
    rf = pick(lid_flap_radius_front, min(0.6 * Fl, 0.6 * fw))
    Tl = pick(tuck_length, Hp - 2 * T)
    rt = pick(tuck_corner_radius, 0.45 * Tl)
    tabs = lock_tabs == "yes"
    wt = pick(lock_tab_width, min(0.12 * Lp, 40.0))
    po = pick(lock_tab_offset, (0.21 if ntab == 3 else 0.16) * Lp)
    ty0, ty1 = 2 * T, Lp - 2 * T  # tuck extent along L

    # x stations across the blank, left to right
    xI0 = 0.0  # inner front panel's free edge (tabs stick out to -Tt)
    xI1 = Hi
    xO0 = xI1 + 2 * T  # rim
    xF1 = xO0 + He  # front crease
    xB1 = xF1 + Bp
    xR1 = xB1 + Hp
    xL1 = xR1 + Ld
    xT1 = xL1 + Tl
    fa, fb = xR1 + 2 * T, xL1  # lid side flap hinge
    sw = wt + T  # slot width

    checks = (
        ("allowances", min(Lp, Bp, Hp) > 0 and Hp > 3 * T and Bp > 6 * T),
        ("ear_length", 0 < El <= Lp / 2 - T / 2 + 1e-9),
        ("rear_ear_length", 0 < Er <= min(Lp / 2 - T / 2, Hp + 2 * T) + 1e-9),
        ("lid_flap_length", 0 < Fl < Hp - T / 2),
        ("lid_flap_radius_rear", 0 <= rr <= Fl + 1e-9),
        ("lid_flap_radius_front", 0 <= rf <= Fl + 1e-9 and rr + rf <= fw + 1e-9),
        ("tuck_length", 0 < Tl < Hp - T / 2),
        ("tuck_corner_radius", 0 <= rt <= Tl + 1e-9 and 2 * rt <= ty1 - ty0 + 1e-9),
        ("lock_tab_width", not tabs or wt > 0),
        ("lock_tab_offset", not tabs or (po - sw / 2 >= c + T - 1e-9
                                         and po + sw / 2 <= Lp / 2 - T / 2 + 1e-9
                                         and (ntab == 2 or po + sw + T <= Lp / 2 + 1e-9))),
        ("length", Lp > 4 * T and ty1 > ty0),
        ("arc_segments", arc_segments >= 1),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)

    panels: list[Panel] = []
    edges: list[Edge] = []

    def crease(p, q, role, a, b):
        edges.append(Edge(p, q, LineType.CREASE, Fold.VALLEY, FOLD_ANGLE, role, (a, b)))

    centres = [po, Lp / 2, Lp - po] if ntab == 3 else [po, Lp - po]
    tab_ys = [(m - wt / 2, m + wt / 2) for m in centres]
    slot_ys = [(m - sw / 2, m + sw / 2) for m in centres]

    # Base (first, so the fold preview keeps it put) ---------------------------
    if tabs:
        base_poly = [(xF1, 0.0), (xB1, 0.0), (xB1, Lp), (xF1, Lp)]
        for s0, s1 in reversed(slot_ys):
            base_poly += [(xF1, s1), (xF1 + Ds, s1), (xF1 + Ds, s0), (xF1, s0)]
    else:
        base_poly = rect(xF1, 0.0, xB1, Lp)
    panels.append(Panel("base", PanelKind.PANEL, base_poly, {"side": "base"}))

    # Front double wall ----------------------------------------------------------
    panels.append(Panel("front_outer", PanelKind.PANEL, rect(xO0, c, xF1, Lp - c),
                        {"side": "front", "fold_stage": "body"}))
    if tabs:
        ys = [c, *(v for pair in slot_ys for v in pair), Lp - c]
        for k in range(0, len(ys), 2):
            crease((xF1, ys[k + 1]), (xF1, ys[k]), EdgeRole.PANEL_CREASE,
                   "front_outer", "base")
        for s0, s1 in slot_ys:  # each slot an interior loop touching the crease
            for p, q in (((xF1, s0), (xF1 + Ds, s0)), ((xF1 + Ds, s0), (xF1 + Ds, s1)),
                         ((xF1 + Ds, s1), (xF1, s1)), ((xF1, s1), (xF1, s0))):
                edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE))
    else:
        crease((xF1, Lp - c), (xF1, c), EdgeRole.PANEL_CREASE, "front_outer", "base")
    panels.append(Panel("front_rim", PanelKind.FLAP, rect(xI1, c, xO0, Lp - c),
                        {"role": "rim", "closure": "front", "parent": "front_outer",
                         "fold_stage": "rim", "inside_measure": False}))
    crease((xO0, Lp - c), (xO0, c), EdgeRole.FLAP_CREASE, "front_outer", "front_rim")
    ipoly = [(xI0, c), (xI1, c), (xI1, Lp - c), (xI0, Lp - c)]
    if tabs:
        for y0, y1 in reversed(tab_ys):
            ipoly += [(xI0, y1), (xI0 - Tt, y1), (xI0 - Tt, y0), (xI0, y0)]
    panels.append(Panel("front_inner", PanelKind.PANEL, ipoly,
                        {"side": "front", "fold_stage": "inner", "lock_tab": tabs}))
    crease((xI1, Lp - c), (xI1, c), EdgeRole.FLAP_CREASE, "front_rim", "front_inner")

    # Rear wall, lid, tuck -------------------------------------------------------
    panels.append(Panel("rear", PanelKind.PANEL, rect(xB1, c, xR1, Lp - c),
                        {"side": "rear", "fold_stage": "body"}))
    crease((xB1, c), (xB1, Lp - c), EdgeRole.PANEL_CREASE, "base", "rear")
    panels.append(Panel("lid", PanelKind.FLAP, rect(xR1, c, xL1, Lp - c),
                        {"role": "lid", "closure": "lid", "parent": "rear",
                         "fold_stage": "lid"}))
    crease((xR1, c), (xR1, Lp - c), EdgeRole.FLAP_CREASE, "rear", "lid")
    tuck_segs = []
    if rt > 0:
        tuck_segs = [((xL1, ty0), (xT1 - rt, ty0), None),
                     ((xT1 - rt, ty0), (xT1, ty0 + rt), (xT1 - rt, ty0 + rt)),
                     ((xT1, ty0 + rt), (xT1, ty1 - rt), None),
                     ((xT1, ty1 - rt), (xT1 - rt, ty1), (xT1 - rt, ty1 - rt)),
                     ((xT1 - rt, ty1), (xL1, ty1), None)]
    else:
        tuck_segs = [((xL1, ty0), (xT1, ty0), None), ((xT1, ty0), (xT1, ty1), None),
                     ((xT1, ty1), (xL1, ty1), None)]
    panels.append(Panel("tuck", PanelKind.FLAP,
                        _seg_poly(tuck_segs + [((xL1, ty1), (xL1, ty0), None)],
                                  arc_segments),
                        {"role": "tuck", "closure": "lid", "parent": "lid",
                         "fold_stage": "lid_flaps"}))
    crease((xL1, ty1), (xL1, ty0), EdgeRole.FLAP_CREASE, "lid", "tuck")

    # Per end: end wall, its ears, the lid's side flap -----------------------------
    def end_segments(y0, s):
        """Outline segments (start, end, centre) along one end, in the
        direction of increasing x, for the bottom end (s = -1); for the top
        end (s = +1) the caller reverses them. Returns the segments and the
        panels of this end as (name, kind, segments-of-a-closed-chain)."""
        def P(x, v):
            return (x, y0 + s * v)

        def run(points):
            return [(points[k], points[k + 1], None) for k in range(len(points) - 1)]

        segs = run([P(xI0, -c), P(xF1, -c), P(xF1, 0.0), P(xF1, T), P(xF1 - El, T),
                    P(xF1 - El, He - T), P(xF1, He - T), P(xF1, He), P(xB1, He),
                    P(xB1, He - T), P(xB1 + Er, He - T), P(xB1 + Er, T), P(xB1, T),
                    P(xB1, 0.0), P(xB1, -c), P(fa, -c)])
        tip = Fl - c
        flap = []
        if rr > 0:
            flap += [(P(fa, -c), P(fa, tip - rr), None),
                     (P(fa, tip - rr), P(fa + rr, tip), P(fa + rr, tip - rr))]
        else:
            flap += [(P(fa, -c), P(fa, tip), None)]
        if rf > 0:
            flap += [(P(fa + rr, tip), P(fb - rf, tip), None),
                     (P(fb - rf, tip), P(fb, tip - rf), P(fb - rf, tip - rf)),
                     (P(fb, tip - rf), P(fb, -c), None)]
        else:
            flap += [(P(fa + rr, tip), P(fb, tip), None), (P(fb, tip), P(fb, -c), None)]
        segs += flap + run([P(xL1, -c), P(xL1, -ty0)])
        return segs, flap

    def reverse(segs):
        return [(q, p, cen) for p, q, cen in reversed(segs)]

    for end, y0, s in (("end_1", 0.0, -1.0), ("end_2", Lp, 1.0)):
        def Y(v):
            return y0 + s * v

        def box(xa, va, xb, vb):
            return rect(xa, min(Y(va), Y(vb)), xb, max(Y(va), Y(vb)))

        wall = f"end_{end}"
        panels.append(Panel(wall, PanelKind.PANEL, box(xF1, 0.0, xB1, He),
                            {"side": end, "fold_stage": "end"}))
        a, b = ((xF1, y0), (xB1, y0)) if s < 0 else ((xB1, y0), (xF1, y0))
        crease(a, b, EdgeRole.FLAP_CREASE, "base", wall)
        for side, xa, xb, xh in (("front", xF1 - El, xF1, xF1), ("rear", xB1, xB1 + Er, xB1)):
            nm = f"ear_{side}_{end}"
            panels.append(Panel(nm, PanelKind.FLAP, box(xa, T, xb, He - T),
                                {"role": "ear", "closure": end, "parent": wall,
                                 "fold_layer": -1.0, "fold_stage": "ears"}))
            crease((xh, Y(T)), (xh, Y(He - T)), EdgeRole.FLAP_CREASE, wall, nm)

        _, flap = end_segments(y0, s)
        chain = flap if s < 0 else reverse(flap)
        p0, p1 = chain[-1][1], chain[0][0]
        nm = f"lid_flap_{end}"
        panels.append(Panel(nm, PanelKind.FLAP,
                            _seg_poly(chain + [(p0, p1, None)], arc_segments),
                            {"role": "dust", "closure": "lid", "parent": "lid",
                             "fold_stage": "lid_flaps"}))
        crease(p0, p1, EdgeRole.FLAP_CREASE, "lid", nm)

    # Outline, counter-clockwise: bottom end left to right, up the tuck, top
    # end right to left, down the inner front panel's free edge with its tabs
    bottom, _ = end_segments(0.0, -1.0)
    top, _ = end_segments(Lp, 1.0)
    left = [(xI0, Lp - c)]
    if tabs:
        for y0, y1 in reversed(tab_ys):
            left += [(xI0, y1), (xI0 - Tt, y1), (xI0 - Tt, y0), (xI0, y0)]
    left.append((xI0, c))
    segs = bottom + tuck_segs + reverse(top)
    segs += [(left[k], left[k + 1], None) for k in range(len(left) - 1)]
    ring = [(p, None if cen is None else (cen, False)) for p, q, cen in segs]
    edges.extend(ring_edges(ring))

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
        "stages": STAGES,
        "front_wall": {"outer": He, "rim": 2 * T, "inner": Hi, "slot_depth": Ds,
                       "lock_tab_length": Tt},
        "lid": {"depth": Ld, "flap_length": Fl, "flap_radius_rear": rr,
                "flap_radius_front": rf, "tuck_length": Tl, "tuck_corner_radius": rt},
        "unconfirmed": ["ear_length", "rear_ear_length", "lid_flap_length",
                        "lid_flap_radius_rear", "lid_flap_radius_front", "tuck_length",
                        "tuck_corner_radius", "lock_tab_width", "lock_tab_offset"],
        "params": {
            "length_allowance": aL,
            "width_allowance": aB,
            "height_allowance": aH,
            "ear_length": El,
            "rear_ear_length": Er,
            "lid_flap_length": Fl,
            "lid_flap_radius_rear": rr,
            "lid_flap_radius_front": rf,
            "tuck_length": Tl,
            "tuck_corner_radius": rt,
            "lock_tabs": lock_tabs,
            "lock_tab_width": wt,
            "lock_tab_offset": po,
            "lock_tab_count": ntab,
            "edition": edition,
            "arc_segments": int(arc_segments),
        },
    }
    return FlatPattern(STYLE, panels, edges, metadata)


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
              auto="T (single end walls)"),
        Param("width_allowance", "Width allowance",
              tooltip="Added to B for the base width between the wall creases",
              auto="3T (double front wall)"),
        Param("height_allowance", "Height allowance",
              tooltip="Added to H for the wall height", auto="T (one board caliper)"),
        Param("ear_length", "Front ear length",
              tooltip="How far the end walls' front ears reach along L, between "
                      "the two front panels", auto="L/2 - T", unconfirmed=True),
        Param("rear_ear_length", "Rear ear length",
              tooltip="How far the end walls' rear ears reach along L, inside the "
                      "rear wall", auto="L/2 - T, at most H + T", unconfirmed=True),
        Param("lid_flap_length", "Lid side flap length",
              tooltip="Depth of the lid's side flaps", auto="height - 2T",
              unconfirmed=True),
        Param("lid_flap_radius_rear", "Lid flap radius (rear)",
              tooltip="Radius of the side flap's corner on the hinge side",
              auto="0.4 x flap length", unconfirmed=True),
        Param("lid_flap_radius_front", "Lid flap radius (front)",
              tooltip="Radius of the side flap's corner on the tuck side",
              auto="0.6 x flap length", unconfirmed=True),
        Param("tuck_length", "Tuck flap length",
              tooltip="Depth of the lid's front tuck flap", auto="height - 2T",
              unconfirmed=True),
        Param("tuck_corner_radius", "Tuck corner radius",
              tooltip="Radius of the tuck flap's two corners",
              auto="0.45 x tuck length", unconfirmed=True),
        Param("lock_tabs", "Locking tabs", kind="choice", default="yes",
              choices=("yes", "no"),
              tooltip="The inner front panel locks into two slots in the base"),
        Param("lock_tab_width", "Locking tab width",
              tooltip="Width of each locking tab", auto="min(0.12 L, 40)",
              unconfirmed=True),
        Param("lock_tab_offset", "Locking tab position",
              tooltip="Distance from each base end to the outer locking tabs' centres",
              auto="0.21 L with three tabs, 0.16 L with two", unconfirmed=True),
        Param("lock_tab_count", "Locking tabs", kind="int", minimum=2,
              auto="3 (12th edition), 2 (11th edition)",
              tooltip="Locking tabs on the inner front panel: 2 or 3 (the third "
                      "in the middle)"),
        Param("edition", "FEFCO Code edition", kind="choice", default="2022",
              choices=FEFCO_EDITIONS,
              tooltip="Which edition's drawing sets the defaults that differ: "
                      "2022 (12th) or 2007 (11th)"),
        Param("arc_segments", "Arc samples", kind="int", default=16, minimum=1,
              tooltip="Points per arc in panel polygons (the cut edges keep "
                      "exact arcs)"),
    ),
)


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
