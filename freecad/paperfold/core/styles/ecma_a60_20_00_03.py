"""ECMA A60.20.00.03: automatic (crash-lock) bottom carton with a tuck top.

Confirmed in the ECMA Code of Folding Carton Design Styles (rev. Sept 2009,
"ECMA Codes EN 2022")
    * Group A; bottom closure 60 "automatic (2P glued) closure", top
      closure 20 "tuck in flap closure system", 3rd pair 00 (no tuck at the
      bottom), 4th pair 03: the top tuck flap on panel 3 (coding, p. 17).
      Erection M/A, layout on p. 29.
    * The p. 29 layout: glue flap on panel 1, panels A, B, A, B; at the
      bottom, each A panel's flap has a 45 degree crease from its corner
      with the following B panel and a notch near the middle, each B
      panel's flap a 45 degree edge at its corner with the following A
      panel (the drawing's right) and a slanted edge at the other; at the
      top, a lid with a tuck on panel 3 and dust flaps on panels 2 and 4.
    * A x B x H crease centre to crease centre (p. 6), drawn printed side
      up (p. 8): inward folds are MOUNTAIN folds.

How it is built
    * The top closure is the reverse tuck end's bottom closure (tuck on
      panel 3, dust flaps slanting towards panel 1, the panel the tuck
      slides down) reflected to the top, so every first-principles
      clearance of ``ecma_a20_20_03_01`` carries over unchanged.
    * The bottom is the shared crash-lock closure (``_crashlock``), its
      diagonals at the A panels' right-hand corners as drawn: the mirror
      image of FEFCO 0711's, because ECMA draws the outside and FEFCO the
      inside. The A panels end at the bottom crease line (no lid crease
      offset there).

Unconfirmed: the tuck end parameters as in ``ecma_a20_20_03_01`` and the
crash-lock parameters as in ``_crashlock``.
"""

from __future__ import annotations

from ..messages import out_of_range

import inspect
from dataclasses import replace

from ..params import Dimension
from ..pattern import Edge, FlatPattern, Fold, LineType, Panel, path_edges, rect
from . import _crashlock, ecma_a20_20_03_01 as _rte
from .fefco_0711 import crash_params

CRASH_PARAMS = crash_params("ecma")

STYLE = "ECMA A60.20.00.03"
NAME = "Crash-lock bottom carton, tuck top"

_CRASH = [p.name for p in CRASH_PARAMS]
_TOP_CLOSURE = {"lid_bottom", "tuck_bottom", "panel_2_dust_bottom", "panel_4_dust_bottom"}


def tuck_top_body(length, width, height, board_thickness, **kwargs):
    """The reverse tuck end with its bottom closure reflected to the top
    (tuck on panel 3) and an open bottom edge: ``(rte, panels, edges, xs)``
    with ``xs`` the panel creases along the bottom (panel k from xs[k - 1]
    to xs[k]). Shared with ECMA A55.20.01.03."""
    rte = _rte.generate(length, width, height, board_thickness, **kwargs)
    m = rte.metadata
    T = float(board_thickness)
    Ap, Bp, Hp = (m["crease_to_crease"][k] for k in "ABH")
    jg = m["joint"]["gap"]
    xs = [0.0, Ap, Ap + Bp, 2 * Ap + Bp, 2 * Ap + 2 * Bp - jg]

    def flip(p):
        return (p[0], Hp - p[1])

    panels: list[Panel] = []
    edges: list[Edge] = []
    # body: the A panels keep the lid crease offset at the top only
    yt = Hp + m["lid"]["crease_offset"]
    for p in rte.panels:
        if p.name == "glue_flap":
            panels.append(p)
        elif p.name.startswith("panel_") and "_dust_" not in p.name:
            k = int(p.name[-1])
            x0, x1 = xs[k - 1], xs[k]
            panels.append(Panel(p.name, p.kind, rect(x0, 0.0, x1, yt if k in (1, 3) else Hp),
                                dict(p.metadata)))
        elif p.name in _TOP_CLOSURE:
            md = dict(p.metadata, closure="top")
            if md.get("parent") == "lid_bottom":
                md["parent"] = "lid_top"
            panels.append(Panel(p.name.replace("_bottom", "_top"), p.kind,
                                [flip(q) for q in reversed(p.polygon)], md))

    def rename(n):
        return n.replace("_bottom", "_top") if n in _TOP_CLOSURE else n

    for e in rte.edges:
        if e.line_type is LineType.CREASE:
            if e.role.value in ("joint_crease", "panel_crease"):
                edges.append(e)
            elif set(e.panels) & _TOP_CLOSURE:
                edges.append(replace(e, start=flip(e.end), end=flip(e.start),
                                     panels=tuple(rename(n) for n in e.panels)))
        elif max(e.start[1], e.end[1]) <= 1e-9:
            # the reverse tuck's bottom outline, reflected to the top
            edges.append(replace(e, start=flip(e.start), end=flip(e.end),
                                 center=flip(e.center) if e.center else None,
                                 clockwise=not e.clockwise if e.center else False))
        elif (min(e.start[1], e.end[1]) >= -1e-9 and max(e.start[1], e.end[1]) <= Hp + 1e-9
              and max(e.start[0], e.end[0]) <= 1e-9):
            edges.append(e)  # glue flap
    x4 = xs[4]
    edges.append(Edge((x4, 0.0), (x4, Hp), LineType.CUT, role=edges[-1].role))
    return rte, panels, edges, xs


def generate(length, width, height, board_thickness, **kwargs) -> FlatPattern:
    crash = {k: kwargs.pop(k) for k in list(kwargs) if k in _CRASH}
    rte, panels, edges, xs = tuck_top_body(length, width, height, board_thickness, **kwargs)
    m = rte.metadata
    T = float(board_thickness)
    Ap, Bp = m["crease_to_crease"]["A"], m["crease_to_crease"]["B"]
    r = _crashlock.resolve(Ap, Bp, T, profile="ecma",
                           **{k[len("crash_"):]: v for k, v in crash.items()})
    spans = [_crashlock.Span(f"panel_{k}", "L" if k in (1, 3) else "B",
                             xs[k - 1], xs[k], "right") for k in (1, 2, 3, 4)]
    # panel 4 is a joint gap narrower than B: its B flap must still have a
    # free edge (resolve checks the full B)
    if not 2 * r.corner_clearance + r.b_depth + r.b_flap_taper < xs[4] - xs[3]:
        raise out_of_range("crash_b_depth")
    cpanels, creases, path, expected = _crashlock.bottom(spans, 0.0, r, Fold.MOUNTAIN)
    panels.extend(cpanels)
    edges.extend(creases)
    edges.extend(path_edges(path))

    meta = dict(m)
    meta.update({
        "style": STYLE,
        "name": NAME,
        "former_code": None,
        "erection": "M/A",
        "stages": ["body", "joint", *_crashlock.STAGES, "minor", "tuck", "major"],
        "expected_overlaps": expected,
        "crash_lock": r.as_params(),
        "unconfirmed": m["unconfirmed"] + ["crash_l_depth", "crash_lock_width",
                                           "crash_b_flap_taper", *_crashlock.DETAILS],
        "params": {**m["params"], **r.as_params()},
    })
    return FlatPattern(STYLE, panels, edges, meta)


def _signature():
    sig = inspect.signature(_rte.generate)
    extra = [inspect.Parameter(p.name, inspect.Parameter.KEYWORD_ONLY, default=None)
             for p in CRASH_PARAMS]
    params = list(sig.parameters.values())
    return sig.replace(parameters=params + extra)


generate.__signature__ = _signature()
generate.__doc__ = """Flat blank of an ECMA A60.20.00.03 from A x B x H.

The reverse tuck end's parameters (``ecma_a20_20_03_01``; they shape the
top closure, here on panel 3) plus the crash-lock bottom's (``_crashlock``,
named ``crash_*`` as in FEFCO 0711)."""


SCHEMA = replace(
    _rte.SCHEMA, code=STYLE, name=NAME,
    height=Dimension("H (between the end creases)",
                     "ECMA H: height between the bottom and top creases"),
    params=_rte.SCHEMA.params + CRASH_PARAMS)
