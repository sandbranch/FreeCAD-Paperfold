"""Snap-lock ("1-2-3") bottom, shared by FEFCO 0215 and 0216.

Source: FEFCO Code 12th edition (2022), pp. 22 to 23, vector drawings read
at 330 dpi (the 11th edition's pp. 29 to 30 were too coarse to settle the
geometry). Both styles draw the same bottom on a slotted body (panels L,
W, L, W from the joint, all drawn from the inside):

    * first L panel ("L1"): a full-depth rectangular flap with a notch in
      the middle of its free edge;
    * second L panel ("L2"): a flap tapering from the full width at the
      crease (slanted sides from the corners) to a tongue in the middle,
      the tongue as long as the notch is deep and a little narrower;
    * each W panel: a flap at full depth only on the half next to L2 (its
      "tongue"), the half next to L1 cut back by a slant from the corner
      at the crease to a shoulder.

All four flaps are drawn the same depth, about 0.63 W (142 of 225 drawing
units, the panel L 300); notch and tongue 28 deep, notch 115 and tongue
109 wide; the W flaps' full-depth part is half the panel, their shoulder
at two thirds of the depth.

How it closes ("1-2-3", first principles from the drawing's proportions):
1, the W flaps fold in first and lie outermost; 2, L1 folds over them;
3, L2 folds last, innermost, and its tongue is pushed under L1. With
L1 depth = W/2 + tongue length (0.625 W, the drawing's 0.63) the tongue's
shoulders land exactly on the bottom of L1's notch: L2's neck passes
through the notch and the tongue reaches one tongue length under L1, which
is what locks the bottom. The W tongues lie under the notch (visible in
it from inside, as the 3D sketch shows).

Model (mid-plane hinges, as everywhere here): layers +1 (W flaps,
outside), 0 (L1), -1 (L2, inside), so the bottom is 3T thick at the lock.
The tongue's dip under L1 is a bend in real board; the slab model keeps
L2 flat on the inner layer, so the check sees no interference there, and
``lock_report`` measures the engagement in plan instead (tongue area under
L1, neck clear of the notch's sides). Flaps start half a slot from each
corner, as the slotted flaps do.

Unconfirmed parameters (the drawing is generic; only its proportions are
used): L flap depth, tongue length and width, notch clearance, W flap
depth, tongue width and shoulder depth.
"""

from __future__ import annotations

from ..messages import out_of_range

from dataclasses import asdict, dataclass

from ..params import Param
from ..pattern import Edge, EdgeRole, Fold, LineType, Panel, PanelKind, polygon_area

STAGES = ["snap_w", "snap_l1", "snap_l2"]
LAYERS = {"snap_w": 1.0, "snap_l1": 0.0, "snap_l2": -1.0}


@dataclass(frozen=True)
class Span:
    """One panel along the bottom crease, left to right on the drawing.
    ``role`` is "L1", "W", "L2"; ``tongue`` ("left"/"right") is the side of
    a W flap's full-depth part (towards L2)."""

    panel: str
    role: str
    x0: float
    x1: float
    tongue: str = "right"


@dataclass(frozen=True)
class Resolved:
    snap_l_depth: float
    snap_tongue_length: float
    snap_tongue_width: float
    snap_notch_clearance: float
    snap_w_depth: float
    snap_w_tongue_width: float
    snap_w_shoulder: float

    def as_params(self) -> dict:
        return asdict(self)


def resolve(Lw: float, Ww: float, Wp: float, T: float, c: float, *, l_depth=None,
            tongue_length=None, tongue_width=None, notch_clearance=None, w_depth=None,
            w_tongue_width=None, w_shoulder=None) -> Resolved:
    """Defaults from the L flap's width ``Lw``, the W flap's width ``Ww``,
    the crease-to-crease width ``Wp``, caliper ``T`` and corner clearance
    ``c`` (half a slot)."""
    def pick(v, d):
        return d if v is None else float(v)

    t = pick(tongue_length, 0.125 * Wp)
    DL = pick(l_depth, Wp / 2 + t)
    tw = pick(tongue_width, 0.36 * Lw)
    g = pick(notch_clearance, T)
    DW = pick(w_depth, min(DL, Lw / 2 - T))
    wt = pick(w_tongue_width, 0.5 * Ww)
    Ds = pick(w_shoulder, 2.0 / 3.0 * DW)
    checks = (
        ("snap_tongue_length", 0 < t < DL / 2),
        ("snap_l_depth", (Wp + t) / 2 < DL < Wp - T),
        ("snap_tongue_width", 0 < tw and tw + 2 * g < Lw - 2 * c - 2 * T),
        ("snap_notch_clearance", g >= 0),
        ("snap_w_depth", 0 < DW and 2 * DW < Lw - T / 2),
        ("snap_w_tongue_width", 0 < wt < Ww - 2 * c),
        ("snap_w_shoulder", 0 <= Ds <= DW),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)
    return Resolved(DL, t, tw, g, DW, wt, Ds)


def bottom(spans: list[Span], y0: float, r: Resolved, c: float, inward: Fold,
           angle: float = 90.0):
    """Panels, creases and the outline path of the closure. The flaps hang
    below ``y0``; the path runs left to right from ``(spans[0].x0, y0)`` to
    ``(spans[-1].x1, y0)``."""
    DL, t, tw, g = r.snap_l_depth, r.snap_tongue_length, r.snap_tongue_width, \
        r.snap_notch_clearance
    DW, wt, Ds = r.snap_w_depth, r.snap_w_tongue_width, r.snap_w_shoulder
    panels: list[Panel] = []
    edges: list[Edge] = []
    path: list[tuple[float, float]] = [(spans[0].x0, y0)]

    for sp in spans:
        W = sp.x1 - sp.x0
        a, b = c, W - c  # the flap's extent along the crease
        m = W / 2

        def P(u, v, sp=sp):
            return (sp.x0 + u, y0 - v)

        if sp.role == "L1":
            nw = tw + 2 * g
            outline = [(a, 0), (a, DL), (m - nw / 2, DL), (m - nw / 2, DL - t),
                       (m + nw / 2, DL - t), (m + nw / 2, DL), (b, DL), (b, 0)]
        elif sp.role == "L2":
            outline = [(a, 0), (m - tw / 2, DL - t), (m - tw / 2, DL), (m + tw / 2, DL),
                       (m + tw / 2, DL - t), (b, 0)]
        else:
            if sp.tongue == "right":
                outline = [(a, 0), (b - wt, Ds), (b - wt, DW), (b, DW), (b, 0)]
            else:
                outline = [(a, 0), (a, DW), (a + wt, DW), (a + wt, Ds), (b, 0)]
        stage = {"L1": "snap_l1", "L2": "snap_l2"}.get(sp.role, "snap_w")
        name = f"{sp.panel}_bottom"
        poly = [P(u, v) for u, v in outline]
        if polygon_area(poly) < 0:
            poly.reverse()
        panels.append(Panel(name, PanelKind.FLAP, poly,
                            {"closure": "bottom", "role": f"snap_{sp.role.lower()}",
                             "parent": sp.panel, "fold_layer": LAYERS[stage],
                             "fold_stage": stage}))
        edges.append(Edge(P(a, 0), P(b, 0), LineType.CREASE, inward, angle,
                          EdgeRole.FLAP_CREASE, (sp.panel, name)))
        path.extend(P(u, v) for u, v in [(0, 0)] + outline + [(W, 0)])
    return panels, edges, path


def _clip_convex(subject, clip):
    """Sutherland-Hodgman: polygon ``subject`` clipped by convex ``clip``
    (both counter-clockwise)."""
    out = list(subject)
    for i in range(len(clip)):
        a, b = clip[i], clip[(i + 1) % len(clip)]
        inp, out = out, []
        if not inp:
            break

        def side(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])

        for j in range(len(inp)):
            p, q = inp[j], inp[(j + 1) % len(inp)]
            sp, sq = side(p), side(q)
            if sp >= 0:
                out.append(p)
            if (sp >= 0) != (sq >= 0):
                f = sp / (sp - sq)
                out.append((p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1])))
    return out


def lock_report(pattern) -> dict:
    """The lock in plan view, on the closed bottom: across W, ``u`` from the
    L1 wall; along L, ``x`` from L1's left end. Returns the tongue's area
    under L1 (``engaged_area``, should be tongue width x tongue length), its
    reach under L1 (``engaged_depth``) and the side clearance of L2's neck
    in L1's notch (``neck_clearance``, >= 0: the neck passes the notch)."""
    md = pattern.metadata["snap_lock"]
    Wp = pattern.metadata["score_to_score"]["width"]
    DL, t, tw, g = md["snap_l_depth"], md["snap_tongue_length"], \
        md["snap_tongue_width"], md["snap_notch_clearance"]
    # L1 occupies u in [0, DL] less the notch; the tongue u in [Wp - DL, Wp - DL + t]
    shoulder = Wp - DL + t  # where L2's shoulders lie
    notch_bottom = DL - t
    tip = Wp - DL
    depth = max(0.0, min(notch_bottom, shoulder) - tip)
    return {"engaged_depth": depth, "engaged_area": depth * tw,
            "neck_clearance": g, "shoulder_to_notch": shoulder - notch_bottom}


PARAMS = (
    Param("snap_l_depth", "Snap lock L flap depth",
          tooltip="Depth of the two long-side bottom flaps (across W)",
          auto="W/2 + tongue length (the tongue's shoulders on the notch bottom)",
          unconfirmed=True),
    Param("snap_tongue_length", "Snap lock tongue length",
          tooltip="Length of the second L flap's tongue, which goes under the "
                  "first L flap; also the depth of the first L flap's notch",
          auto="0.125 x W", unconfirmed=True),
    Param("snap_tongue_width", "Snap lock tongue width",
          tooltip="Width of the second L flap's tongue (the notch is wider by "
                  "twice the notch clearance)", auto="0.36 x L", unconfirmed=True),
    Param("snap_notch_clearance", "Snap lock notch clearance",
          tooltip="Clearance on each side of the tongue's neck in the notch",
          auto="T", unconfirmed=True),
    Param("snap_w_depth", "Snap lock W flap depth",
          tooltip="Depth of the short-side bottom flaps (along L)",
          auto="L flap depth, at most L/2 - T", unconfirmed=True),
    Param("snap_w_tongue_width", "Snap lock W flap tongue width",
          tooltip="Width of the full-depth part of each short-side flap, on "
                  "the side towards the second L panel", auto="W/2",
          unconfirmed=True),
    Param("snap_w_shoulder", "Snap lock W flap shoulder",
          tooltip="Depth of the short-side flap where its slanted edge meets "
                  "the full-depth part", auto="2/3 x W flap depth", unconfirmed=True),
)
