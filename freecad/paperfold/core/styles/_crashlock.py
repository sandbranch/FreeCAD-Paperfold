"""Shared crash-lock (automatic, 2 point glued) bottom closure.

Used by FEFCO 0711 and ECMA A60.20.00.03. Both codes draw the same
topology (FEFCO p. 61, ECMA p. 29): on the two long-side panels ("L"
flaps here; ECMA's A panels) a deep flap with a 45 degree crease from one
wall corner and a notch near the middle; on the two short-side panels
("B" flaps) a shallower flap with a 45 degree edge at one corner and a
slightly slanted edge at the other. The part of an L flap on the corner
side of the 45 degree crease (the glue area) is glued to the B flap of
the neighbouring panel, which is what makes the bottom erect by itself
when the flat tube is opened.

Geometry, first principles
    * The 45 degree crease lies on the line through the wall corner: the
      four hinges at that corner (the two flap creases, the wall corner
      and the diagonal) then meet in one point, the condition for the
      bottom to fold flat with the tube and back. Its start is cut back
      by ``corner_clearance`` along the flap edge (the small nick both
      drawings show).
    * The diagonal is flat (0 degrees) in the erected box and folds 180
      degrees only in the knocked-down tube; its knocked-down direction
      is outward relative to the L flap (the glue area turns back over the
      L flap's outer face so that the B flap, folded inwards against its
      own panel, can be glued to it). So the glued B flap lies on the
      inner side of the glue area once erected: B flaps one layer in
      (``fold_layer`` -1/2), L flaps one layer out (+1/2), two layers in
      all, like a 0201 closure, so the height allowance stays 2T.
    * The notch: the diagonal ends at ``lock_offset`` from its corner, the
      notch (``lock_width`` wide) starts there and runs to the flap's free
      edge; the glue area is everything on the corner side of the diagonal
      and the notch. With the default offset (half the panel less the notch
      width, when the flap is deep enough) the two L flaps' notches sit side
      by side at the middle, as in both drawings, and the B flap is as deep
      as the glue area is wide, so the glue area lies on it.
    * Flaps on the inner layer stop ``corner_clearance`` short of the walls
      they would otherwise run into (half a caliper would touch).

Cut details both drawings show (FEFCO p. 61 at 800 dpi, ECMA p. 29 at
900 dpi), all parameters, none affecting the fold
    * ``corner_nick``: the diagonal starts as a cut from the corner and
      becomes a crease at ``corner_nick`` (measured along the flap's
      crease); the glue area's corner is cut off perpendicular to the
      diagonal, back to the flap's side. ``corner_nick`` = corner
      clearance gives the plain corner.
    * ``notch_chamfer``: a 45 degree chamfer on the glue side of the notch
      at the free edge. FEFCO draws it small (about 0.45 x the notch
      width), ECMA runs it the full notch depth, continuing the diagonal.
    * ``lead_in_width`` / ``lead_in_depth``: the notch's other side (the
      main flap) slants out to the free edge, so the other flap's edge is
      guided into the notch. FEFCO about 1.05 x 0.45 notch widths
      (a shallow slant), ECMA one by one notch width (45 degrees).
    * ``l_flap_taper``: the L flap's outer side set back at the free edge;
      ECMA about 0.1 x the flap depth, FEFCO straight.
    * ``b_corner_radius``: the B flap's two free-edge corners rounded; the
      FEFCO Code 12th edition (p. 92, vector paths) draws both with a
      radius of about 0.066 x the B flap depth, the 11th edition and ECMA
      sharp.
    ``profile`` ("fefco", "fefco2022" or "ecma") picks the defaults; all
    zero (nick = clearance) is the plain outline.

What the flat-slab fold check cannot show: the two L flaps interweave
(each passes over the other on one side of the notches), so their
overlap is listed as expected (``metadata["expected_overlaps"]``).

Unconfirmed defaults (no public source was found): ``l_depth`` 0.75 x the
B panel width, ``lock_width`` min(0.15 x L panel, 0.25 x l_depth),
``b_flap_taper`` 0.25 x B flap depth.
"""

from __future__ import annotations

from ..messages import out_of_range, msg

from dataclasses import dataclass

from ..pattern import Edge, EdgeRole, Fold, LineType, Panel, PanelKind, polygon_area

STAGES = ("crash_outer", "crash_inner")
DETAILS = ["crash_corner_nick", "crash_notch_chamfer", "crash_lead_in_width",
           "crash_lead_in_depth", "crash_l_flap_taper", "crash_b_corner_radius"]


@dataclass(frozen=True)
class Span:
    """One panel along the bottom crease, left to right on the drawing.

    role ``"L"`` carries a glued diagonal flap, ``"B"`` a plain flap.
    ``corner`` is the side (``"left"``/``"right"``) of the L flap's
    diagonal or of the B flap's 45 degree edge.
    """

    panel: str
    role: str
    x0: float
    x1: float
    corner: str


@dataclass(frozen=True)
class Resolved:
    l_depth: float
    b_depth: float
    lock_width: float
    lock_offset: float
    corner_clearance: float
    b_flap_taper: float
    corner_nick: float = 0.0
    notch_chamfer: float = 0.0
    lead_in_width: float = 0.0
    lead_in_depth: float = 0.0
    l_flap_taper: float = 0.0
    b_corner_radius: float = 0.0

    def as_params(self) -> dict:
        return {"crash_l_depth": self.l_depth, "crash_b_depth": self.b_depth,
                "crash_lock_width": self.lock_width,
                "crash_lock_offset": self.lock_offset,
                "crash_corner_clearance": self.corner_clearance,
                "crash_b_flap_taper": self.b_flap_taper,
                "crash_corner_nick": self.corner_nick,
                "crash_notch_chamfer": self.notch_chamfer,
                "crash_lead_in_width": self.lead_in_width,
                "crash_lead_in_depth": self.lead_in_depth,
                "crash_l_flap_taper": self.l_flap_taper,
                "crash_b_corner_radius": self.b_corner_radius}


# Detail defaults read off each drawing, as (fraction, of what)
PROFILES = {
    "fefco": {"nick": 0.13, "chamfer": ("w", 0.45), "lead_w": 1.05, "lead_d": 0.45,
              "taper": 0.0, "b_radius": 0.0},
    # FEFCO Code 12th edition (2022), p. 92, read at 330 dpi: the chamfer
    # runs the full notch depth, the lead-in is shallower, the L flap's
    # outer side tapers; the B flap's free-edge corners are rounded (radius
    # 1.94 pt on a 29.26 pt deep flap, from the page's vector paths)
    "fefco2022": {"nick": 0.13, "chamfer": ("depth", 1.0), "lead_w": 1.0, "lead_d": 0.57,
                  "taper": 0.09, "b_radius": 0.066},
    "ecma": {"nick": 0.16, "chamfer": ("depth", 1.0), "lead_w": 1.0, "lead_d": 1.0,
             "taper": 0.1, "b_radius": 0.0},
}


def resolve(Lw: float, Bw: float, T: float, *, l_depth=None, b_depth=None,
            lock_width=None, lock_offset=None, corner_clearance=None,
            b_flap_taper=None, corner_nick=None, notch_chamfer=None,
            lead_in_width=None, lead_in_depth=None, l_flap_taper=None,
            b_corner_radius=None, profile: str = "fefco") -> Resolved:
    """Defaults from the L panel width ``Lw`` and B panel width ``Bw``;
    the cut details' defaults from ``profile`` (see the module doc)."""
    def pick(v, d):
        return d if v is None else float(v)

    c = pick(corner_clearance, T)
    DL = pick(l_depth, 0.75 * Bw)
    w = pick(lock_width, min(0.15 * Lw, 0.25 * DL))
    Dd = pick(lock_offset, min(Lw / 2 - w, 0.75 * DL))
    DB = pick(b_depth, Dd)
    e = pick(b_flap_taper, 0.25 * DB)
    pr = PROFILES[profile]
    nd = DL - Dd  # notch depth
    k = pick(corner_nick, max(c, min(pr["nick"] * DL, 0.5 * Dd, (c + DL) / 2 - T)))
    tl = pick(l_flap_taper, pr["taper"] * DL)
    kind, f = pr["chamfer"]
    ch = pick(notch_chamfer, min(f * (w if kind == "w" else nd), nd, Dd - c))
    room = Lw - c - tl - Dd - w  # free edge beside the notch, main side
    li_w = pick(lead_in_width, min(pr["lead_w"] * w, 0.5 * room))
    li_d = pick(lead_in_depth, min(pr["lead_d"] * w, nd))
    rb = pick(b_corner_radius, pr["b_radius"] * DB)
    tb = _b_corner_tangents(Bw, c, DB, e, rb)
    checks = (
        ("crash_corner_clearance", 0 <= c < min(Lw, Bw) / 4),
        ("crash_l_depth", Bw / 2 < DL < Bw - 2 * T),
        ("crash_lock_width", w > 0),
        ("crash_lock_offset", c < Dd < DL and Dd + w < Lw - c),
        ("crash_b_depth", 0 < DB < Lw / 2 - T / 2 and c + DB + c < Bw),
        ("crash_b_flap_taper", 0 <= e and c + DB + e + c < Bw),
        ("crash_corner_nick", c - 1e-9 <= k < Dd and 2 * k - c < DL),
        ("crash_l_flap_taper", 0 <= tl < Lw - c - Dd - w),
        ("crash_notch_chamfer", 0 <= ch <= min(nd, Dd - c) + 1e-9),
        ("crash_lead_in_width", 0 <= li_w <= room + 1e-9),
        ("crash_lead_in_depth", 0 <= li_d <= nd + 1e-9 and (li_d > 0) == (li_w > 0)),
        ("crash_b_corner_radius", rb >= 0 and tb is not None),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)
    return Resolved(DL, DB, w, Dd, c, e, k, ch, li_w, li_d, tl, rb)


def _b_corner_tangents(Bw, c, DB, e, r):
    """Tangent lengths (45 degree corner, taper corner) of the B flap's
    corner fillets, or None when they do not fit on the edges."""
    import math

    if r <= 0:
        return (0.0, 0.0)
    if not (DB > 0 and Bw - 2 * c - DB - e > 0):
        return None
    t1 = r * math.tan(math.radians(45.0) / 2)  # free edge turns 45 degrees onto the slant
    turn = math.pi / 2 - math.atan2(e, DB)  # free edge onto the tapered side
    t2 = r * math.tan(turn / 2)
    free = Bw - 2 * c - DB - e
    if t1 + t2 > free + 1e-9 or t1 > DB * math.sqrt(2) + 1e-9 or t2 > math.hypot(e, DB) + 1e-9:
        return None
    return (t1, t2)


def _fillet(a, p, b, r):
    """Round the corner p of the polyline a, p, b with radius r: (tangent
    point on ap, tangent point on pb, centre)."""
    import math

    d1 = (p[0] - a[0], p[1] - a[1])
    d2 = (b[0] - p[0], b[1] - p[1])
    n1, n2 = math.hypot(*d1), math.hypot(*d2)
    d1, d2 = (d1[0] / n1, d1[1] / n1), (d2[0] / n2, d2[1] / n2)
    turn = math.acos(max(-1.0, min(1.0, d1[0] * d2[0] + d1[1] * d2[1])))
    t = r * math.tan(turn / 2)
    t1 = (p[0] - d1[0] * t, p[1] - d1[1] * t)
    t2 = (p[0] + d2[0] * t, p[1] + d2[1] * t)
    bis = (d2[0] - d1[0], d2[1] - d1[1])
    nb = math.hypot(*bis)
    h = r / math.cos(turn / 2)
    cen = (p[0] + bis[0] / nb * h, p[1] + bis[1] / nb * h)
    return t1, t2, cen


def _rounded(pts, corners, r):
    """A polyline (u, v) with the corners at the given indices rounded:
    returns ((u, v), arc centre or None) pairs, the centre tagging the arc
    that leaves the point."""
    out = []
    for i, p in enumerate(pts):
        if i in corners and r > 0:
            t1, t2, cen = _fillet(pts[i - 1], p, pts[i + 1], r)
            out += [(t1, cen), (t2, None)]
        else:
            out.append((p, None))
    return out


def _tag(a, b, cen):
    """Path tag of the segment a to b: None (line) or (centre, clockwise)
    for the short arc about cen."""
    if cen is None:
        return None
    cross = (a[0] - cen[0]) * (b[1] - cen[1]) - (a[1] - cen[1]) * (b[0] - cen[0])
    return (cen, cross < 0)


def _arc_samples(a, b, cen, n=16):
    """Points on the short arc from a to b about cen, excluding a,
    including b."""
    import math

    r = math.hypot(a[0] - cen[0], a[1] - cen[1])
    a0 = math.atan2(a[1] - cen[1], a[0] - cen[0])
    a1 = math.atan2(b[1] - cen[1], b[0] - cen[0])
    sw = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    return [(cen[0] + r * math.cos(a0 + sw * k / n), cen[1] + r * math.sin(a0 + sw * k / n))
            for k in range(1, n)] + [b]


def _dedupe(pts):
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > 1e-9 or abs(p[1] - out[-1][1]) > 1e-9:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < 1e-9 and abs(out[0][1] - out[-1][1]) < 1e-9:
        out.pop()
    return out


def bottom(spans: list[Span], y0: float, r: Resolved, inward: Fold, angle: float = 90.0):
    """Panels, edges (creases only) and the outline path of the closure.

    The flaps hang below ``y0`` (smaller y). The path runs left to right
    from ``(spans[0].x0, y0)`` to ``(spans[-1].x1, y0)``, as ``(point,
    tag)`` pairs: tag ``None`` for a line to the next point, ``(centre,
    clockwise)`` for an arc (the rounded B flap corners); see
    :func:`pattern.path_edges`.
    """
    outward = Fold.VALLEY if inward is Fold.MOUNTAIN else Fold.MOUNTAIN
    c, DL, w, Dd, DB, e = (r.corner_clearance, r.l_depth, r.lock_width, r.lock_offset,
                           r.b_depth, r.b_flap_taper)
    k, ch, liw, lid, tl, rb = (r.corner_nick, r.notch_chamfer, r.lead_in_width,
                               r.lead_in_depth, r.l_flap_taper, r.b_corner_radius)
    panels: list[Panel] = []
    edges: list[Edge] = []
    path: list = [((spans[0].x0, y0), None)]
    l_flaps: list[tuple[str, str]] = []

    for sp in spans:
        W = sp.x1 - sp.x0
        left = sp.corner == "left"

        def P(u, v, sp=sp, left=left):
            return ((sp.x0 + u) if left else (sp.x1 - u), y0 - v)

        def poly(pts):
            out = [P(u, v) for u, v in _dedupe(pts)]
            return out if polygon_area(out) > 0 else list(reversed(out))

        def run(pts):
            """outline points given in u order from the corner side, (0, 0)
            first, each plain or as ((u, v), arc centre or None); added left
            to right without the span's left end point, which the previous
            span (or the start) already put in"""
            tagged = [q if isinstance(q[0], tuple) else (q, None) for q in pts]
            segs = []  # (start, end, centre) mapped to the drawing
            for (a, cen), (b, _) in zip(tagged, tagged[1:]):
                if abs(a[0] - b[0]) > 1e-9 or abs(a[1] - b[1]) > 1e-9:
                    segs.append((P(*a), P(*b), P(*cen) if cen else None))
            if not left:
                segs = [(b, a, cen) for a, b, cen in reversed(segs)]
            path[-1] = (path[-1][0], _tag(*segs[0]))
            for (a, b, cen), nxt in zip(segs, segs[1:] + [None]):
                path.append((b, _tag(*nxt) if nxt else None))

        if sp.role == "L":
            main, glue = f"{sp.panel}_bottom", f"{sp.panel}_bottom_glue"
            panels.append(Panel(main, PanelKind.FLAP, poly(
                [(c, 0), (W - c, 0), (W - c - tl, DL), (Dd + w + liw, DL),
                 (Dd + w, DL - lid), (Dd + w, Dd), (Dd, Dd), (c, c)]),
                {"closure": "bottom", "role": "crash_l", "parent": sp.panel,
                 "fold_layer": 0.5, "fold_stage": "crash_outer"}))
            panels.append(Panel(glue, PanelKind.FLAP, poly(
                [(k, k), (Dd, Dd), (Dd, DL - ch), (Dd - ch, DL), (c, DL),
                 (c, 2 * k - c)]),
                {"closure": "bottom", "role": "crash_glue", "parent": main,
                 "fold_layer": 0.5, "fold_stage": "crash_outer"}))
            a, b = P(c, 0), P(W - c, 0)
            edges.append(Edge(a, b, LineType.CREASE, inward, angle, EdgeRole.FLAP_CREASE,
                              (sp.panel, main)))
            edges.append(Edge(P(k, k), P(Dd, Dd), LineType.CREASE, outward, 0.0,
                              EdgeRole.OTHER, (main, glue)))
            pts = [(0, 0), (c, 0), (c, c), (k, k), (c, 2 * k - c), (c, DL),
                   (Dd - ch, DL), (Dd, DL - ch), (Dd, Dd), (Dd + w, Dd),
                   (Dd + w, DL - lid), (Dd + w + liw, DL), (W - c - tl, DL),
                   (W - c, 0), (W, 0)]
            l_flaps.append((main, glue))
        else:
            name = f"{sp.panel}_bottom"
            # path order, corner side first; corners 2 and 3 rounded
            pts = _rounded([(0, 0), (c, 0), (c + DB, DB), (W - c - e, DB), (W - c, 0),
                            (W, 0)], (2, 3), rb)
            if rb > 0:
                outline = []
                for (a, cen), (b, _) in zip(pts[1:-1], pts[2:-1]):
                    outline.append(a)
                    if cen:
                        outline += _arc_samples(a, b, cen)[:-1]
                outline.append(pts[-2][0])
            else:
                outline = [(c, 0), (W - c, 0), (W - c - e, DB), (c + DB, DB)]
            panels.append(Panel(name, PanelKind.FLAP, poly(outline),
                {"closure": "bottom", "role": "crash_b", "parent": sp.panel,
                 "fold_layer": -0.5, "fold_stage": "crash_inner"}))
            edges.append(Edge(P(c, 0), P(W - c, 0), LineType.CREASE, inward, angle,
                              EdgeRole.FLAP_CREASE, (sp.panel, name)))
        run(pts)

    why = msg("crash lock: the two long-side flaps interweave at their notches "
           "(each passes over the other on one side), which flat slabs cannot "
           "show")
    expected = []
    for i, fa in enumerate(l_flaps):
        for fb in l_flaps[i + 1:]:
            for pa in fa:
                for pb in fb:
                    expected.append([pa, pb, why])
    return panels, edges, path, expected
