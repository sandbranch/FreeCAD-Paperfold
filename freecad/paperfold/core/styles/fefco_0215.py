"""FEFCO 0215: slotted case with a tuck-in lid and a snap-lock bottom.

Source: FEFCO Code 12th edition (2022), p. 22 (erection M), vector drawing
read at 330 dpi: panels L, W, L, W with the joint tab at the left of the
first L panel; at the top the first L panel carries a lid W deep with a
short tuck along its far edge, each W panel a dust flap (about 0.36 W
deep on the drawing), the second L panel nothing; at the bottom the
"1-2-3" snap lock of ``_snaplock`` (as 0216). Dimensions inside L x W x H,
drawn from the inside, every bend a valley.

First principles (mid-plane hinges): the dust flaps fold in first, half a
caliper inside the crease line (``fold_layer`` -0.5, as 0201's inner
flaps), the lid closes over them half a caliper outside (+0.5), and its
tuck goes down inside the second L panel. Lid depth W + allowance - T/2
Lid depth W + allowance - T puts the tuck's mid-plane one caliper inside
the second L panel's, so it lies against the wall (``tuck_report``:
clearance 0). The dust flaps stop 1.5T further from that wall than half
a slot, T/2 clear of the tuck. The tuck is
T short of each lid side (clears the W walls; FEFCO draws it full width),
with rounded corners as drawn (``tuck_corners="round"``, radius about a
quarter of the tuck's depth on the drawing; "cut" gives the 45 degree cuts
of the first version), dust flaps stop half a slot from each corner. Allowances T, T, 2.5T (bottom 1.5T thick inside, dust
flaps T/2 under the crease line).

Unconfirmed: dust flap depth (0.36 x W, capped at L/2 - T), tuck length
(0.15 x W, at most H/2) and corner size (radius 0.25 x tuck length, or
a 0.3 x tuck length cut), and the
parameters of 0201 and the snap lock.
"""

from __future__ import annotations

import math

from ..messages import error, out_of_range

from dataclasses import replace

from .. import grain as _grain
from ..params import Param
from ..pattern import Edge, EdgeRole, Fold, LineType, Panel, PanelKind, path_edges
from . import _snaplock, fefco_0201, fefco_0216

STYLE = "FEFCO 0215"
NAME = "Slotted case with a tuck-in lid and a snap-lock bottom"
FOLD_ANGLE = 90.0


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    slot_width: float | None = None,
    joint_gap: float = fefco_0201.DEFAULT_JOINT_GAP,
    glue_flap_width: float = fefco_0201.DEFAULT_GLUE_FLAP_WIDTH,
    glue_tab_taper: float = fefco_0201.DEFAULT_GLUE_TAB_TAPER,
    joint_side: str = "inside",
    lid_depth: float | None = None,
    tuck_length: float | None = None,
    tuck_corner: float | None = None,
    tuck_corners: str = "round",
    dust_flap_length: float | None = None,
    snap_l_depth: float | None = None,
    snap_tongue_length: float | None = None,
    snap_tongue_width: float | None = None,
    snap_notch_clearance: float | None = None,
    snap_w_depth: float | None = None,
    snap_w_tongue_width: float | None = None,
    snap_w_shoulder: float | None = None,
) -> "FlatPattern":  # noqa: F821
    """Flat blank of a FEFCO 0215 from inside L x W x H: the 0201 body
    parameters, the lid (depth, tuck length and corner cut, dust flap
    length) and the snap lock's (see ``_snaplock``)."""
    kw = dict(snap_l_depth=snap_l_depth, snap_tongue_length=snap_tongue_length,
              snap_tongue_width=snap_tongue_width,
              snap_notch_clearance=snap_notch_clearance, snap_w_depth=snap_w_depth,
              snap_w_tongue_width=snap_w_tongue_width, snap_w_shoulder=snap_w_shoulder)
    pat = fefco_0216.build(
        STYLE, NAME, length, width, height, board_thickness, top=None, aH_default=2.5,
        length_allowance=length_allowance, width_allowance=width_allowance,
        height_allowance=height_allowance, slot_width=slot_width, joint_gap=joint_gap,
        glue_flap_width=glue_flap_width, glue_tab_taper=glue_tab_taper,
        joint_side=joint_side, snap_kwargs=fefco_0216.snap_kwargs(kw))
    m = pat.metadata
    T = float(board_thickness)
    Lp, Wp, Hp = (m["score_to_score"][k] for k in ("length", "width", "height"))
    s = m["slot_width"]
    c = s / 2

    def pick(v, d):
        return d if v is None else float(v)

    Ld = pick(lid_depth, Wp - T)
    Tl = pick(tuck_length, min(0.15 * Wp, Hp / 2))
    if tuck_corners not in ("round", "cut"):
        raise error("tuck_corners must be 'round' or 'cut'")
    rounded = tuck_corners == "round"
    k = pick(tuck_corner, (0.25 if rounded else 0.3) * Tl)
    walls = [p for p in pat.panels if p.kind is PanelKind.PANEL]
    l1 = walls[0]
    Lw = l1.bbox[2] - l1.bbox[0]
    Dd = pick(dust_flap_length, min(0.36 * Wp, Lp / 2 - T))
    checks = (
        ("lid_depth", Wp - 2 * T <= Ld <= Wp + 1e-9),
        ("tuck_length", 0 < Tl < Hp - T),
        ("tuck_corner", 0 <= k < Tl and 2 * k < Lw - 2 * c - 2 * T),
        ("dust_flap_length", 0 < Dd and 2 * Dd <= Lp - 2 * T),
    )
    for nm, ok in checks:
        if not ok:
            raise out_of_range(nm)

    # replace the open top edge with the lid, dust flaps and plain L2 top
    y = Hp
    cuts = [e for e in pat.edges if e.line_type is LineType.CUT
            and abs(e.start[1] - y) < 1e-9 and abs(e.end[1] - y) < 1e-9]
    assert len(cuts) == 1, cuts
    pat.edges.remove(cuts[0])
    path: list[tuple[float, float]] = []  # right to left (counter-clockwise ring)
    runs: list[list[tuple[float, float]]] = []  # finished straight runs
    arcs: list[Edge] = []
    new_panels = []

    def crease(p, q, a, b):
        pat.edges.append(Edge(p, q, LineType.CREASE, Fold.VALLEY, FOLD_ANGLE,
                              EdgeRole.FLAP_CREASE, (a, b)))

    for w in reversed(walls):
        x0, _, x1, _ = w.bbox
        a, b = x0 + c, x1 - c
        if w is l1:
            lid, tuck = f"{w.name}_top", f"{w.name}_top_tuck"
            yl = y + Ld
            new_panels.append(Panel(lid, PanelKind.FLAP, [(a, y), (b, y), (b, yl), (a, yl)],
                                    {"closure": "top", "role": "lid", "parent": w.name,
                                     "fold_layer": 0.5, "fold_stage": "lid"}))
            ta, tb = a + T, b - T
            yt = yl + Tl
            if rounded and k > 0:
                # quarter circles, sampled for the panel, exact in the cut
                n = 8
                right = [(tb - k + k * math.cos(math.pi / 2 * i / n),
                          yt - k + k * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
                left = [(ta + k + k * math.cos(math.pi / 2 * (1 + i / n)),
                         yt - k + k * math.sin(math.pi / 2 * (1 + i / n))) for i in range(n + 1)]
                tpoly = [(ta, yl), (tb, yl), *right, *left]
                arcs.append(Edge((tb, yt - k), (tb - k, yt), LineType.CUT,
                                 role=EdgeRole.OUTLINE, center=(tb - k, yt - k),
                                 clockwise=False))
                arcs.append(Edge((ta + k, yt), (ta, yt - k), LineType.CUT,
                                 role=EdgeRole.OUTLINE, center=(ta + k, yt - k),
                                 clockwise=False))
            else:
                tpoly = [(ta, yl), (tb, yl), (tb, yt - k), (tb - k, yt),
                         (ta + k, yt), (ta, yt - k)]
            new_panels.append(Panel(tuck, PanelKind.FLAP, tpoly,
                                    {"closure": "top", "role": "tuck", "parent": lid,
                                     "fold_stage": "tuck"}))
            crease((a, y), (b, y), w.name, lid)
            crease((ta, yl), (tb, yl), lid, tuck)
            if rounded and k > 0:
                # the straight runs between the arcs (path_edges would join
                # the sampled points into chords)
                path += [(x1, y), (b, y), (b, yl), (tb, yl), (tb, yt - k)]
                runs.append(path)
                runs.append([(tb - k, yt), (ta + k, yt)])
                path = [(ta, yt - k), (ta, yl), (a, yl), (a, y), (x0, y)]
            else:
                path += [(x1, y), (b, y), (b, yl), (tb, yl), *tpoly[2:], (ta, yl),
                         (a, yl), (a, y), (x0, y)]
        elif w.metadata["side"] == "width":
            nm = f"{w.name}_top"
            # clear of the tuck, which comes down inside the second L panel
            if w is walls[1]:
                b = x1 - c - 1.5 * T
            else:
                a = x0 + c + 1.5 * T
            new_panels.append(Panel(nm, PanelKind.FLAP, [(a, y), (b, y), (b, y + Dd), (a, y + Dd)],
                                    {"closure": "top", "role": "dust", "parent": w.name,
                                     "fold_layer": -0.5, "fold_stage": "dust"}))
            crease((a, y), (b, y), w.name, nm)
            path += [(x1, y), (b, y), (b, y + Dd), (a, y + Dd), (a, y), (x0, y)]
        else:
            path += [(x1, y), (x0, y)]
    pat.panels.extend(new_panels)
    for run in [*runs, path]:
        pat.edges.extend(path_edges(run))
    pat.edges.extend(arcs)

    m["stages"] = ["body", "joint", *_snaplock.STAGES, "dust", "tuck", "lid"]
    m["lid"] = {"depth": Ld, "tuck_length": Tl, "tuck_corner": k, "tuck_corners": tuck_corners,
                "dust_flap_length": Dd}
    m["unconfirmed"] = [*m["unconfirmed"], "tuck_length", "tuck_corner", "dust_flap_length"]
    params = dict(m["params"])
    params.pop("flap_gap", None)
    m.pop("flap_gap", None)
    params.update(lid_depth=Ld, tuck_length=Tl, tuck_corner=k, tuck_corners=tuck_corners,
                  dust_flap_length=Dd)
    m["params"] = params
    return pat


LID_PARAMS = (
    Param("lid_depth", "Lid depth",
          tooltip="Depth of the lid from its hinge to the tuck crease",
          auto="W + allowance - T (the tuck lies against the far wall)"),
    Param("tuck_length", "Tuck flap length",
          tooltip="Depth of the lid's tuck flap", auto="0.15 x W, at most H/2",
          unconfirmed=True),
    Param("tuck_corners", "Tuck corners", kind="choice", default="round",
          choices=("round", "cut"),
          tooltip="Rounded corners as the 12th edition draws them, or 45 degree cuts"),
    Param("tuck_corner", "Tuck corner size",
          tooltip="Radius of each rounded tuck corner, or the size of each 45 degree cut",
          auto="0.25 x tuck length (round), 0.3 x (cut)", unconfirmed=True),
    Param("dust_flap_length", "Dust flap length",
          tooltip="Depth of the dust flaps on the W panels, under the lid",
          auto="0.36 x W, at most L/2 - T", unconfirmed=True),
)


def _params():
    out = [p for p in fefco_0216.SCHEMA.params
           if p.name not in ("flap_gap", "flute_direction")]
    snap = [p for p in out if p.name.startswith("snap_")]
    body = [p for p in out if not p.name.startswith("snap_")]
    body = [replace(p, auto="2.5T (three layers in the bottom, dust flaps T/2 in)")
            if p.name == "height_allowance" else p for p in body]
    return tuple(body) + LID_PARAMS + tuple(snap)


SCHEMA = replace(fefco_0216.SCHEMA, code=STYLE, name=NAME, params=_params())

generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
