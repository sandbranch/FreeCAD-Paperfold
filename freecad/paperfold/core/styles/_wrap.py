"""Shared builder for the FEFCO wrap-around blanks 0409 and 0410.

FEFCO code, 11th ed. (2007), p. 41, both drawn from the inside: one
piece, across the blank (bottom to top on the drawing) a front panel,
the base B, the rear wall H, the lid B and the lid's front flap; along L
the panels' end flaps, each labelled H wide. The base's end flaps are the
end walls, the rear wall's and the lid's flaps fold onto them, and the
front flap's flaps too. 0409 (erection M) also has end flaps on the front
panel, 0410 (M/A) has none. The 3D sketches show the rear wall's end flap
folded in before the base's end flap is raised, and the lid's end flaps
hanging outside.

Layers at each end, inside to outside (first principles, mid-plane
hinges): rear wall flaps (and 0409's front wall flaps) one caliper inside
the end wall, the end wall, the front flap's end flaps one out, the lid's
end flaps two out (``fold_layer`` -1, 0, +1, +2). The front flap is
glued outside the front panel (one caliper out). Hence
``length_allowance`` 3T (the inside length is measured between the inner
flaps), ``width_allowance`` T, ``height_allowance`` T.

Further first-principles values: end walls and the front panel are H - T
high (they stay under the lid, T/2 would touch); every end flap stops
``flap_clearance`` (T) short of a crease it would otherwise run into (the
base, the lid, the neighbouring wall).

Unconfirmed defaults (no public source was found): the inner end flaps'
reach along B (H as drawn, capped so they do not run into the opposite
wall, or for 0409 into each other), the front flap length (H - 2T), the
lid's and front flap's end flaps (H as drawn, capped likewise).
"""

from __future__ import annotations

from ..params import Param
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
from . import _slotted

FOLD_ANGLE = 90.0
STAGES = ["body", "inner_flaps", "ends", "lid", "front_flap", "front_ends", "lid_ends"]


def build(style: str, name: str, erection: str, front_flaps: bool, L: float, W: float,
          H: float, T: float, *, length_allowance=None, width_allowance=None,
          height_allowance=None, front_height=None, front_flap_length=None,
          inner_flap_length=None, lid_flap_length=None, front_end_flap_length=None,
          flap_clearance=None) -> FlatPattern:
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)

    def pick(v, d):
        return d if v is None else float(v)

    aL = pick(length_allowance, 3 * T)
    aB = pick(width_allowance, T)
    aH = pick(height_allowance, T)
    Lp, Bp, Hp = L + aL, W + aB, H + aH
    c = pick(flap_clearance, T)
    Hf = pick(front_height, Hp - T)
    Hl = pick(front_flap_length, Hp - 2 * T)
    reach = (Bp - 2 * T) / 2 if front_flaps else Bp - 2 * T
    Ei = pick(inner_flap_length, min(Hp, reach))
    El = pick(lid_flap_length, min(Hp, Bp - 2 * T))
    Ef = pick(front_end_flap_length, min(Hp, Bp - 2 * T))
    Ee = Hp - T  # end wall height

    checks = (
        ("allowances", min(Lp, Bp, Hp) > 0 and Hp > 3 * T),
        ("flap_clearance", 0 <= c < min(Hf, Hl, Bp) / 3),
        ("front_height", 0 < Hf <= Hp - T / 2 + 1e-9),
        ("front_flap_length", 2 * c < Hl <= Hp + T / 2),
        ("inner_flap_length", 0 < Ei <= reach + T / 2 + 1e-9),
        ("lid_flap_length", 0 < El <= Hp + T / 2),
        ("front_end_flap_length", 0 < Ef < Bp - T),
    )
    for nm, ok in checks:
        if not ok:
            raise ValueError(f"{nm} out of range")

    y0, y1 = 0.0, Hf
    y2 = y1 + Bp
    y3 = y2 + Hp
    y4 = y3 + Bp
    y5 = y4 + Hl

    panels: list[Panel] = []
    edges: list[Edge] = []

    def crease(p, q, role, a, b):
        edges.append(Edge(p, q, LineType.CREASE, Fold.VALLEY, FOLD_ANGLE, role, (a, b)))

    panels.append(Panel("base", PanelKind.PANEL, rect(0.0, y1, Lp, y2), {"side": "base"}))
    panels.append(Panel("front", PanelKind.PANEL, rect(0.0, y0, Lp, y1), {"side": "front"}))
    panels.append(Panel("rear", PanelKind.PANEL, rect(0.0, y2, Lp, y3), {"side": "rear"}))
    panels.append(Panel("lid", PanelKind.PANEL, rect(0.0, y3, Lp, y4),
                        {"side": "lid", "fold_stage": "lid"}))
    panels.append(Panel("front_flap", PanelKind.GLUE_TAB, rect(0.0, y4, Lp, y5),
                        {"joint": "glued", "side": "outside", "attached_to": "lid",
                         "fold_stage": "front_flap"}))
    crease((0.0, y1), (Lp, y1), EdgeRole.PANEL_CREASE, "front", "base")
    crease((0.0, y2), (Lp, y2), EdgeRole.PANEL_CREASE, "base", "rear")
    crease((0.0, y3), (Lp, y3), EdgeRole.PANEL_CREASE, "rear", "lid")
    crease((0.0, y4), (Lp, y4), EdgeRole.JOINT_CREASE, "lid", "front_flap")

    # end flaps: (parent, y range on the blank, reach, kind, metadata)
    flaps = []
    if front_flaps:
        flaps.append(("front", y0, y1 - c, Ei, PanelKind.FLAP,
                      {"role": "inner_end", "fold_layer": -1.0, "fold_stage": "inner_flaps"}))
    flaps += [
        ("base", y1 + c, y2 - c, Ee, PanelKind.PANEL,
         {"fold_stage": "ends", "inside_measure": False}),
        ("rear", y2 + c, y3 - c, Ei, PanelKind.FLAP,
         {"role": "inner_end", "fold_layer": -1.0, "fold_stage": "inner_flaps"}),
        ("lid", y3 + c, y4 - c, El, PanelKind.FLAP,
         {"role": "lid_end", "fold_layer": 2.0, "fold_stage": "lid_ends"}),
        ("front_flap", y4 + c, y5, Ef, PanelKind.FLAP,
         {"role": "front_end", "fold_layer": 1.0, "fold_stage": "front_ends"}),
    ]
    for end, x, s in (("end_1", 0.0, -1.0), ("end_2", Lp, 1.0)):
        for parent, ya, yb, E, kind, md in flaps:
            nm = f"{parent}_{end}" if parent != "base" else f"end_wall_{end[-1]}"
            meta = dict(md, closure=end, parent=parent)
            if kind is PanelKind.PANEL:
                meta = {"side": end, "fold_stage": "ends", "inside_measure": False}
            panels.append(Panel(nm, kind, rect(min(x, x + s * E), ya, max(x, x + s * E), yb),
                                meta))
            crease((x, ya), (x, yb), EdgeRole.FLAP_CREASE, parent, nm)

    # outline, counter-clockwise from the lower left
    def side(x, s):
        """points up one side (s = +1 right) as (x, y) pairs, bottom to top"""
        pts = []
        for parent, ya, yb, E, kind, md in flaps:
            pts += [(x, ya), (x + s * E, ya), (x + s * E, yb), (x, yb)]
        return pts

    right = side(Lp, 1.0)
    left = list(reversed(side(0.0, -1.0)))
    ring = [((0.0, y0), None), ((Lp, y0), None)]
    ring += [(p, None) for p in right]
    ring += [((Lp, y5), None), ((0.0, y5), None)]
    ring += [(p, None) for p in left]
    edges.extend(ring_edges(ring))

    metadata = {
        "style": style,
        "name": name,
        "units": "mm",
        "viewed_from": "inside",
        "erection": erection,
        "inside": {"length": L, "width": W, "height": H},
        "board_thickness": T,
        "allowances": {"length": aL, "width": aB, "height": aH},
        "crease_to_crease": {"length": Lp, "width": Bp, "height": Hp},
        "stages": list(STAGES),
        "joint": {"type": "glued", "panel": "lid", "side": "outside",
                  "front_flap_length": Hl},
        "unconfirmed": ["inner_flap_length", "front_flap_length", "lid_flap_length",
                        "front_end_flap_length"],
        "params": {
            "length_allowance": aL,
            "width_allowance": aB,
            "height_allowance": aH,
            "front_height": Hf,
            "front_flap_length": Hl,
            "inner_flap_length": Ei,
            "lid_flap_length": El,
            "front_end_flap_length": Ef,
            "flap_clearance": c,
        },
    }
    return FlatPattern(style, panels, edges, metadata)


PARAMS = (
    Param("length_allowance", "Length allowance",
          tooltip="Added to L for the panel length between the end creases",
          auto="3T (end wall plus the inner end flaps)"),
    Param("width_allowance", "Width allowance",
          tooltip="Added to B for the base and lid depth", auto="T"),
    Param("height_allowance", "Height allowance",
          tooltip="Added to H for the rear wall height", auto="T"),
    Param("front_height", "Front panel height",
          tooltip="Height of the front panel, which stays under the lid",
          auto="H + allowance - T"),
    Param("front_flap_length", "Front flap length",
          tooltip="Depth of the lid's front flap, glued outside the front panel",
          auto="H + allowance - 2T", unconfirmed=True),
    Param("inner_flap_length", "Inner end flap reach",
          tooltip="How far the end flaps that fold inside the end walls reach "
                  "along B", auto="H, capped by B", unconfirmed=True),
    Param("lid_flap_length", "Lid end flap length",
          tooltip="How far the lid's end flaps hang down outside the end walls",
          auto="H, capped by B", unconfirmed=True),
    Param("front_end_flap_length", "Front flap end flap reach",
          tooltip="How far the front flap's end flaps reach along B",
          auto="H, capped by B", unconfirmed=True),
    Param("flap_clearance", "End flap clearance",
          tooltip="End flaps stop this far short of the creases they would "
                  "otherwise run into", auto="T"),
)
