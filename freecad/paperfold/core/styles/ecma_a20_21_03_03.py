"""ECMA A20.21.03.03: tuck end carton with an extended back panel (a
hanging tab with a euro slot).

Written from the ECMA code's published conventions and first-principles
geometry, not from any pattern book.

Confirmed in the ECMA Code (rev. Sept 2009, "ECMA Codes EN 2022")
    * The code: group A, bottom closure 20 ("tuck in flap closure
      system"), top closure 21 ("tuck in flap closure system with extended
      back panel", p. 18); the bottom tuck on panel 03 and the top closure's
      "extended back panel" on panel 03 (p. 17: the 3rd and 4th digit
      pairs name the panel the extended back panel, tuck in flap or last
      closing flap is connected to). Drawing and 3D sketch on p. 25,
      listed M (manual erection).
    * The drawing (read at 600 dpi): the body, the bottom closure and the
      top lid with its tuck are those of A20.20.03.01 (top lid and tuck on
      panel 1, bottom tuck on panel 3, dust flaps slanted towards the panel
      the tuck slides down). Panel 3 runs on above the top crease as a
      header; a crease crosses the header at the height of the lid's tuck
      crease, and the header has one euro slot below and one above that
      crease, mirror images about it. So the header is double walled: its
      upper half folds down behind the lower half and the slots coincide
      (the 3D sketch shows one slot through the standing header). Option
      group X lists 61 "extended panel single walled with euroslot
      opening" and 62 "extended panel double walled with euroslot opening"
      (p. 88); ``header_walls`` chooses between them, double as drawn.
    * The top crease line runs on across the header's root in the drawing;
      it is kept as a crease that stays flat (0 degrees) when the carton is
      erected (the header stands as a continuation of panel 3).

First-principles defaults
    * The header's upper half folds towards the inside (a mountain fold,
      viewed from the printed side), so both faces of the hanging tab show
      the printed side. It lies one caliper behind the lower half
      (``fold_layer``), and it is ``header_fold_clearance`` (T) shorter so
      that its edge stays clear of the closed lid, which sits on the top
      crease.
    * The slot in the folded half is the lower slot mirrored about the
      fold crease, so the two coincide when folded.

Unconfirmed defaults (no published source found): ``header_height`` 35
mm, the euro slot's length 30 mm, width 7 mm and centre hole 12 mm, its
centre 0.4 x header height below the header's top crease (or top edge).
A web search (2026-11-29) found the euro slot described as standardised
by tab and hook vendors but no dimensioned standard. All tuck carton
parameters are those of A20.20.03.01.
"""

from __future__ import annotations

from ..messages import out_of_range

import inspect
import math

from ..params import Param, StyleSchema
from ..pattern import Edge, EdgeRole, FlatPattern, Fold, LineType, Panel, PanelKind, rect, ring_edges
from . import ecma_a20_20_03_01 as _rte

STYLE = "ECMA A20.21.03.03"
NAME = "Tuck end carton with hanging tab (euro slot)"


def euro_slot_ring(xc: float, yc: float, length: float, width: float, hole: float):
    """Closed cut ring (``(point, tag)`` as for :func:`pattern.ring_edges`)
    of a euro slot centred at (xc, yc): a slot ``length`` long and
    ``width`` wide with round ends, and a round centre hole ``hole`` across.
    Runs counter-clockwise."""
    w2, R = width / 2, hole / 2
    a = math.sqrt(R * R - w2 * w2)
    xr, xl = xc + length / 2 - w2, xc - length / 2 + w2
    return [
        ((xr, yc - w2), ((xr, yc), False)),
        ((xr, yc + w2), None),
        ((xc + a, yc + w2), ((xc, yc), False)),
        ((xc - a, yc + w2), None),
        ((xl, yc + w2), ((xl, yc), False)),
        ((xl, yc - w2), None),
        ((xc - a, yc - w2), ((xc, yc), False)),
        ((xc + a, yc - w2), None),
    ]


def generate(length, width, height, board_thickness, *, header_height=None,
             header_walls="double", header_fold_clearance=None, euro_slot="yes",
             euro_slot_length=None, euro_slot_width=None, euro_slot_hole=None,
             euro_slot_offset=None, **kwargs) -> FlatPattern:
    """Flat blank of an ECMA A20.21.03.03 carton: the reverse tuck end
    carton of :mod:`ecma_a20_20_03_01` (every keyword of it applies) with
    panel 3 extended above the top crease into a hanging tab.

    header_height
        Height of the hanging tab above the top crease (default 35 mm).
    header_walls
        ``"double"`` (as drawn: the upper half, ``header_height`` minus
        ``header_fold_clearance`` tall, folds down behind) or ``"single"``.
    euro_slot, euro_slot_length, euro_slot_width, euro_slot_hole, euro_slot_offset
        ``"yes"``/``"no"``; the slot's overall length, its width, the centre
        hole's diameter and the distance from the header's fold crease
        (double) or top edge (single) down to the slot's centre.
    """
    pat = _rte.generate(length, width, height, board_thickness, **kwargs)
    m = pat.metadata
    T = float(board_thickness)
    Ap = m["crease_to_crease"]["A"]
    Bp = m["crease_to_crease"]["B"]
    Hp = m["crease_to_crease"]["H"]
    yt = Hp + m["lid"]["crease_offset"]
    x2, x3 = Ap + Bp, 2 * Ap + Bp

    def pick(v, default):
        return default if v is None else float(v)

    h = pick(header_height, 35.0)
    clr = pick(header_fold_clearance, T)
    sl = pick(euro_slot_length, 30.0)
    sw = pick(euro_slot_width, 7.0)
    sh = pick(euro_slot_hole, 12.0)
    so = pick(euro_slot_offset, 0.4 * h)
    double = header_walls == "double"
    slot = euro_slot == "yes"
    h2 = h - clr if double else 0.0
    reach = h2 if double else h  # room for the slot below its reference line
    checks = (
        ("header_walls", header_walls in ("double", "single")),
        ("euro_slot", euro_slot in ("yes", "no")),
        ("header_height", h > 0),
        ("header_fold_clearance", not double or 0 <= clr < h),
        ("euro_slot_width", not slot or 0 < sw),
        ("euro_slot_hole", not slot or sw < sh < sl),
        ("euro_slot_length", not slot or sl < Ap - 2 * T),
        ("euro_slot_offset", not slot or (sh / 2 + T <= so <= reach - sh / 2 - T)),
    )
    for name, ok in checks:
        if not ok:
            raise out_of_range(name)

    edges = [e for e in pat.edges]
    panels = list(pat.panels)
    # the outline's top edge of panel 3 (possibly part of a longer cut when
    # the lid crease offset is 0) becomes the header's root crease
    new_edges = []
    for e in edges:
        if (e.line_type is LineType.CUT and not e.is_arc
                and abs(e.start[1] - yt) < 1e-9 and abs(e.end[1] - yt) < 1e-9):
            a, b = sorted((e.start[0], e.end[0]))
            if a <= x2 + 1e-9 and b >= x3 - 1e-9:
                for lo, hi in ((a, x2), (x3, b)):
                    if hi - lo > 1e-9:
                        new_edges.append(Edge((lo, yt), (hi, yt), LineType.CUT,
                                              role=EdgeRole.OUTLINE))
                continue
        new_edges.append(e)
    edges = new_edges
    edges.append(Edge((x2, yt), (x3, yt), LineType.CREASE, Fold.MOUNTAIN, 0.0,
                      EdgeRole.FLAP_CREASE, ("panel_3", "header")))
    top = yt + h + h2
    for p, q in (((x3, yt), (x3, top)), ((x3, top), (x2, top)), ((x2, top), (x2, yt))):
        edges.append(Edge(p, q, LineType.CUT, role=EdgeRole.OUTLINE))
    panels.append(Panel("header", PanelKind.PANEL, rect(x2, yt, x3, yt + h),
                        {"role": "header", "parent": "panel_3", "inside_measure": False}))
    if double:
        yf = yt + h
        edges.append(Edge((x3, yf), (x2, yf), LineType.CREASE, Fold.MOUNTAIN, 180.0,
                          EdgeRole.FLAP_CREASE, ("header", "header_back")))
        panels.append(Panel("header_back", PanelKind.FLAP, rect(x2, yf, x3, top),
                            {"role": "header_back", "parent": "header",
                             # +1 towards this flap's own outside, which after
                             # the half turn is the carton's inside: the folded
                             # half lies one caliper behind the lower half
                             "fold_layer": 1.0, "fold_stage": "joint"}))
    if slot:
        xc = (x2 + x3) / 2
        ref = yt + h  # fold crease, or the top edge of a single header
        edges.extend(ring_edges(euro_slot_ring(xc, ref - so, sl, sw, sh), EdgeRole.SLOT))
        if double:
            edges.extend(ring_edges(euro_slot_ring(xc, ref + so, sl, sw, sh), EdgeRole.SLOT))

    meta = dict(m)
    meta.update(style=STYLE, name=NAME, erection="M")
    meta.pop("former_code", None)
    meta["header"] = {"height": h, "walls": header_walls, "fold_clearance": clr,
                      "back_height": h2, "euro_slot": slot, "slot_length": sl,
                      "slot_width": sw, "slot_hole": sh, "slot_offset": so}
    meta["unconfirmed"] = list(m["unconfirmed"]) + [
        "header_height", "euro_slot_length", "euro_slot_width", "euro_slot_hole",
        "euro_slot_offset"]
    meta["params"] = dict(m["params"], header_height=h, header_walls=header_walls,
                          header_fold_clearance=clr, euro_slot=euro_slot,
                          euro_slot_length=sl, euro_slot_width=sw, euro_slot_hole=sh,
                          euro_slot_offset=so)
    return FlatPattern(STYLE, panels, edges, meta)


def _signature():
    own = [p for p in inspect.signature(generate).parameters.values()
           if p.kind is not inspect.Parameter.VAR_KEYWORD]
    rte = [p for p in inspect.signature(_rte.generate).parameters.values()
           if p.kind is inspect.Parameter.KEYWORD_ONLY]
    return inspect.signature(generate).replace(parameters=own + rte)


generate.__signature__ = _signature()

_HEADER_PARAMS = (
    Param("header_height", "Hanging tab height",
          tooltip="Height of the hanging tab (extended back panel) above the top crease",
          auto="35", unconfirmed=True),
    Param("header_walls", "Hanging tab walls", kind="choice", default="double",
          choices=("double", "single"),
          tooltip="double (as ECMA draws it): the upper half folds down behind the "
                  "lower half; single: one layer"),
    Param("header_fold_clearance", "Tab fold-back clearance",
          tooltip="How much shorter the folded-back half is, so its edge clears "
                  "the closed lid", auto="T"),
    Param("euro_slot", "Euro slot", kind="choice", default="yes", choices=("yes", "no"),
          tooltip="Cut a euro slot (hang hole) in the tab"),
    Param("euro_slot_length", "Euro slot length",
          tooltip="Overall length of the euro slot", auto="30", unconfirmed=True),
    Param("euro_slot_width", "Euro slot width",
          tooltip="Width of the slot's arms", auto="7", unconfirmed=True),
    Param("euro_slot_hole", "Euro slot centre hole",
          tooltip="Diameter of the round centre hole", auto="12", unconfirmed=True),
    Param("euro_slot_offset", "Euro slot position",
          tooltip="Distance from the tab's fold crease (double) or top edge (single) "
                  "down to the slot centre", auto="0.4 x tab height", unconfirmed=True),
)

SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="ECMA",
    length=_rte.SCHEMA.length,
    width=_rte.SCHEMA.width,
    height=_rte.SCHEMA.height,
    params=_HEADER_PARAMS + _rte.SCHEMA.params,
)
