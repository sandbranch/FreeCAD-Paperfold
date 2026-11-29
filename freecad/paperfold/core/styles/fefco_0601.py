"""FEFCO 0601: rigid (Bliss style) box: a body of front wall, base, rear
wall and lid, and two separate end pieces held between the body's end
flaps.

Source: FEFCO Code, 12th edition (2022), p. 82, layout 0601 (A), blank
read at 600 dpi and 3D sketch at 900 dpi. The 11th edition's sketch
(2007, p. 57) left open whether the body's flaps lie outside or inside
the end pieces and which way the end pieces' strips fold; the 12th
edition's sketch settles both:

    * Body, across: a narrow strip on the front wall, front wall H+, base
      W+, rear wall H+, lid W+; L runs the other way. Front wall, base and
      rear wall carry an end flap at each end, the flaps' ends mitred at
      45 degrees towards each other at the base creases.
    * Two end pieces W x H ("x2"), each with a strip along one long edge,
      its two corners cut at 45 degrees.
    * The 3D sketch shows the near end as a three-sided frame with mitred
      corners round a recessed panel: the body's flaps lie on the outside
      of the end piece. Along the top of both end walls and of the front
      wall it shows a horizontal band: the end pieces' strips and the front
      wall's strip fold inwards and lie flat under the lid (ledges).
    * Dimensions inside L x W x H (FEFCO p. 5), drawn from the inside, so
      every crease is a valley.

First-principles geometry (mid-plane hinges)
    * Walls ``W + T`` apart crease to crease (W+), wall height H + T
      (H+; base face to the lid's underside is H). The end pieces sit one
      caliper inside the flaps and W wide (between the walls' faces), so
      the body is ``L + 3T`` long.
    * Layers under the lid: front ledge one caliper below the lid (the
      front wall is T lower than the rear), the end ledges one more below
      it (so the front ledge lies on them where they cross at the front
      corners). The end piece is H + T - 2.5T tall up to its ledge crease.
    * The flaps start T from each corner crease (so a flap clears the next
      wall and the next flap by T along the mitre) and stop T short of the
      wall tops (clear of the lid and the front ledge); the front ledge
      stops T short of each end (clear of the flaps). Deviation from the
      drawing: there the front strip runs the full length.

Unconfirmed defaults: flap depth and ledge depths min(0.15 x (H + T),
30 mm), read as a proportion off the drawing; no public source gives
them.
"""

from __future__ import annotations

from ..messages import out_of_range

from .. import grain as _grain
from ..params import Dimension, Param, StyleSchema
from ..pattern import (Edge, EdgeRole, FlatPattern, Fold, LineType, Panel, PanelKind,
                       polygon_area, rect, ring_edges)
from . import _slotted

STYLE = "FEFCO 0601"
NAME = "Rigid box, body with lid and two end pieces"
STAGES = ["body", "ends", "assemble", "end_flaps", "ledge", "lid"]


def _ccw(poly):
    return poly if polygon_area(poly) > 0 else list(reversed(poly))


def generate(length, width, height, board_thickness, *, length_allowance=None,
             width_allowance=None, height_allowance=None, flap_depth=None,
             front_ledge_depth=None, end_ledge_depth=None, piece_gap=20.0):
    """Flat blanks (body and two end pieces) of a FEFCO 0601 from inside
    L x W x H.

    length_allowance, width_allowance, height_allowance
        Added to L, W, H for the body's crease-to-crease length, base width
        and rear wall height (defaults 3T, T, T).
    flap_depth
        Depth of the body's end flaps.
    front_ledge_depth, end_ledge_depth
        Depth of the front wall's strip and of the end pieces' strips,
        which fold in under the lid.
    piece_gap
        Space between the blanks on the drawing.
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)

    def pick(v, default):
        return default if v is None else float(v)

    aL, aW, aH = pick(length_allowance, 3 * T), pick(width_allowance, T), \
        pick(height_allowance, T)
    Lb, Wb, Hb = L + aL, W + aW, H + aH
    f = pick(flap_depth, min(0.15 * Hb, 30.0))
    s = pick(front_ledge_depth, f)
    s2 = pick(end_ledge_depth, f)
    gap = float(piece_gap)
    Hf = Hb - T  # front wall: its ledge lies under the lid
    We = Wb - T  # end piece between the walls' faces
    He = Hb - 2.5 * T  # end piece, base face to its ledge crease
    c = T  # flap relief at the corner creases and wall tops
    checks = (
        ("allowances", min(Lb, Wb, Hb) > 0 and Hb > 4 * T and Lb > 4 * T),
        ("flap_depth", 0 < f and 2 * (f + c) < Wb and f + 2 * c < Hf),
        ("front_ledge_depth", 0 < s < Wb / 2),
        # the end ledges start T in from each end and must not meet
        ("end_ledge_depth", 0 < s2 and 2 * s2 < We and s2 + T < Lb / 2),
        ("piece_gap", gap >= 0),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)

    x0, xL = 0.0, s
    xF = xL + Hf
    xB = xF + Wb
    xR = xB + Hb
    xE = xR + Wb  # lid W+ deep
    panels: list[Panel] = []
    edges: list[Edge] = []

    def crease(p, q, role, a, b):
        edges.append(Edge(p, q, LineType.CREASE, Fold.VALLEY, 90.0, role, (a, b)))

    body = {"piece": "body"}
    panels.append(Panel("base", PanelKind.PANEL, rect(xF, 0.0, xB, Lb), {**body, "side": "base"}))
    panels.append(Panel("front", PanelKind.PANEL, rect(xL, 0.0, xF, Lb), {**body, "side": "front"}))
    panels.append(Panel("rear", PanelKind.PANEL, rect(xB, 0.0, xR, Lb), {**body, "side": "rear"}))
    panels.append(Panel("front_ledge", PanelKind.FLAP, rect(x0, c, xL, Lb - c),
                        {**body, "role": "ledge", "closure": "front", "parent": "front",
                         "fold_stage": "ledge", "inside_measure": False}))
    panels.append(Panel("lid", PanelKind.FLAP, rect(xR, 0.0, xE, Lb),
                        {**body, "role": "lid", "parent": "rear", "fold_stage": "lid"}))
    crease((xF, 0.0), (xF, Lb), EdgeRole.PANEL_CREASE, "front", "base")
    crease((xB, 0.0), (xB, Lb), EdgeRole.PANEL_CREASE, "base", "rear")
    crease((xL, c), (xL, Lb - c), EdgeRole.FLAP_CREASE, "front", "front_ledge")
    crease((xR, 0.0), (xR, Lb), EdgeRole.FLAP_CREASE, "rear", "lid")

    # end flaps: (wall, hinge start, hinge end, mitre at start, mitre at end)
    flaps = (("front", xL + c, xF - c, False, True), ("base", xF + c, xB - c, True, True),
             ("rear", xB + c, xR - c, True, False))
    for end, y0, sg in (("end_1", 0.0, -1.0), ("end_2", Lb, 1.0)):
        for wall, a, b, ma, mb in flaps:
            y1 = y0 + sg * f
            poly = [(a, y0), (b, y0), (b - (f if mb else 0.0), y1), (a + (f if ma else 0.0), y1)]
            nm = f"{wall}_flap_{end}"
            panels.append(Panel(nm, PanelKind.FLAP, _ccw(poly),
                                {**body, "role": "end_flap", "closure": end, "parent": wall,
                                 "fold_stage": "end_flaps"}))
            crease((a, y0), (b, y0), EdgeRole.FLAP_CREASE, wall, nm)

    def end_run(y0, sg):
        y1 = y0 + sg * f
        pts = []
        for wall, a, b, ma, mb in flaps:
            pts += [(a, y0), (a + (f if ma else 0.0), y1), (b - (f if mb else 0.0), y1), (b, y0)]
        return pts

    ring = [(xL, c), (xL, 0.0)] + end_run(0.0, -1.0) + [(xE, 0.0), (xE, Lb)]
    ring += list(reversed(end_run(Lb, 1.0))) + [(xL, Lb), (xL, Lb - c), (x0, Lb - c), (x0, c)]
    edges.extend(ring_edges([(p, None) for p in ring]))

    # end pieces, drawn right of the body, one above the other
    ex0 = xE + gap
    meta_place = {}
    xc = (xF + xB) / 2
    for k, end in enumerate(("end_1", "end_2")):
        ey0 = k * (He + s2 + gap)
        ey1 = ey0 + He
        ucen = ex0 + We / 2
        pc = {"piece": end}
        panels.append(Panel(end, PanelKind.PANEL, rect(ex0, ey0, ex0 + We, ey1),
                            {**pc, "side": end}))
        lg = f"{end}_ledge"
        panels.append(Panel(lg, PanelKind.FLAP,
                            _ccw([(ex0, ey1), (ex0 + We, ey1), (ex0 + We - s2, ey1 + s2),
                                  (ex0 + s2, ey1 + s2)]),
                            {**pc, "role": "ledge", "closure": end, "parent": end,
                             "fold_stage": "ends", "inside_measure": False}))
        crease((ex0, ey1), (ex0 + We, ey1), EdgeRole.FLAP_CREASE, end, lg)
        edges.extend(ring_edges([((ex0, ey0), None), ((ex0 + We, ey0), None),
                                 ((ex0 + We, ey1), None), ((ex0 + We - s2, ey1 + s2), None),
                                 ((ex0 + s2, ey1 + s2), None), ((ex0, ey1), None)]))
        zb = T / 2 - ey0  # the end piece stands on the base's face
        if end == "end_1":
            # local x -> -x, local y -> up (z), local z (the ledge side) -> +y
            place = [-1.0, 0.0, 0.0, ucen + xc, 0.0, 0.0, 1.0, T, 0.0, 1.0, 0.0, zb,
                     0.0, 0.0, 0.0, 1.0]
        else:
            place = [1.0, 0.0, 0.0, xc - ucen, 0.0, 0.0, -1.0, Lb - T, 0.0, 1.0, 0.0, zb,
                     0.0, 0.0, 0.0, 1.0]
        meta_place[end] = {"base": end, "place": place}

    meta = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "inside",
        "erection": "A",
        "inside": {"length": L, "width": W, "height": H},
        "board_thickness": T,
        "allowances": {"length": aL, "width": aW, "height": aH},
        "crease_to_crease": {"length": Lb, "width": Wb, "height": Hb},
        "stages": STAGES,
        "pieces": {"body": {"base": "base"}, **meta_place},
        "end_piece": {"width": We, "height": He, "ledge_depth": s2},
        "unconfirmed": ["flap_depth", "front_ledge_depth", "end_ledge_depth"],
        "params": {"length_allowance": aL, "width_allowance": aW, "height_allowance": aH,
                   "flap_depth": f, "front_ledge_depth": s, "end_ledge_depth": s2,
                   "piece_gap": gap},
    }
    return FlatPattern(STYLE, panels, edges, meta)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="FEFCO",
    length=Dimension("Length L (inside)", "Inside length, between the end pieces"),
    width=Dimension("Width W (inside)", "Inside width, front wall to rear wall"),
    height=Dimension("Height H (inside)", "Inside height, base to lid"),
    params=(
        Param("length_allowance", "Length allowance",
              tooltip="Added to L for the body's length between the end creases",
              auto="3T (end piece inside the flaps)"),
        Param("width_allowance", "Width allowance",
              tooltip="Added to W for the base width between the wall creases",
              auto="T (one board caliper)"),
        Param("height_allowance", "Height allowance",
              tooltip="Added to H for the rear wall height", auto="T (one board caliper)"),
        Param("flap_depth", "End flap depth",
              tooltip="Depth of the body's end flaps, which lie outside the end pieces",
              auto="min(0.15 x wall height, 30)", unconfirmed=True),
        Param("front_ledge_depth", "Front ledge depth",
              tooltip="Depth of the front wall's strip that folds in under the lid",
              auto="end flap depth", unconfirmed=True),
        Param("end_ledge_depth", "End ledge depth",
              tooltip="Depth of the end pieces' strips that fold in under the lid",
              auto="end flap depth", unconfirmed=True),
        Param("piece_gap", "Gap between blanks", default=20.0,
              tooltip="Space between the body and the end pieces on the drawing"),
    ),
)

generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
