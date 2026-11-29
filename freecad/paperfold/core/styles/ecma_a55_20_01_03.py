"""ECMA A55.20.01.03: lock bottom ("1-2-3" snap lock) carton with a tuck
top.

Confirmed in the ECMA Code of Folding Carton Design Styles (rev. Sept 2009,
"ECMA Codes EN 2022")
    * Group A; bottom closure 55 "self locking enveloppe closure system",
      top closure 20 "tuck in flap closure system" (closure systems of
      group A, p. 18); 3rd pair 01: the bottom's last closing flap on
      panel 1, 4th pair 03: the top tuck on panel 3 (coding, p. 17).
      Erection M, layout on p. 27 (read at 400 dpi, crop
      ``.refs/ecma/z_a5520.png``).
    * The p. 27 layout: glue flap on the left, panels A, B, A, B. At the
      top a lid on panel 3 with a tuck, tapered dust flaps on panels 2 and
      4. At the bottom: panel 1's flap tapers from the corners to a tongue
      in the middle; panel 3's is a full rectangle with a notch in the
      middle of its free edge, as deep as the tongue is long; each B
      panel's flap is full depth on the half next to panel 1 and slants
      back towards panel 3, with a round hook at the shoulder. That is the
      snap lock of FEFCO 0215 / 0216 (``_snaplock``, 12th edition) with
      panel 3 as the notched flap and panel 1, the last closing flap, as
      the tongue flap.
    * A x B x H crease centre to crease centre (p. 6), drawn printed side
      up (p. 8): inward folds are MOUNTAIN folds.

How it is built
    * The body and the top closure are those of ECMA A60.20.00.03 (the
      reverse tuck end's bottom closure reflected to the top, tuck on
      panel 3), so the tuck end's clearances carry over.
    * The bottom is ``_snaplock``'s, its layers as there: B flaps outside
      (+1), panel 3 at the crease (0), panel 1 inside (-1), the tongue
      pushed under panel 3's flap; flaps T in from each corner (panel 3's
      and panel 1's flaps lie between the B walls' ends).
    * Proportions read off p. 27 (B = 147 units, A = 197): tongue and notch
      about 0.3 B long (45), tongue about half A wide (97), panel 1 and 3
      flaps 0.82 B deep (120, which is B/2 + tongue: the shoulders land on
      the notch bottom, as on FEFCO's drawing), B flaps about 0.67 B (98).

Deviations from the drawing: the B flaps' round hook is a straight
shoulder and the tongue's corners are square (as ``_snaplock`` draws
FEFCO's); neither changes the fold. Unconfirmed: the tuck end parameters
as in ``ecma_a20_20_03_01`` and the snap lock proportions above.
"""

from __future__ import annotations

import inspect
from dataclasses import replace

from ..messages import out_of_range
from ..params import Dimension
from ..pattern import FlatPattern, Fold, path_edges
from . import _snaplock, ecma_a20_20_03_01 as _rte
from .ecma_a60_20_00_03 import tuck_top_body

STYLE = "ECMA A55.20.01.03"
NAME = "Lock bottom (snap lock) carton, tuck top"

_AUTO = {
    "snap_l_depth": ("Depth of the bottom flaps on the A panels (across B)",
                     "B/2 + tongue length (the tongue's shoulders on the notch bottom)"),
    "snap_tongue_length": ("Length of panel 1's tongue, which goes under panel 3's "
                           "flap; also the depth of panel 3's notch", "0.3 x B"),
    "snap_tongue_width": ("Width of panel 1's tongue (the notch is wider by twice the "
                          "notch clearance)", "0.5 x A flap width"),
    "snap_w_depth": ("Depth of the bottom flaps on the B panels (along A)",
                     "0.67 x B, at most A/2 - T"),
    "snap_w_tongue_width": ("Width of the full-depth part of each B panel's flap, on "
                            "the side towards panel 1", "B/2"),
}
PARAMS = tuple(replace(p, tooltip=_AUTO[p.name][0], auto=_AUTO[p.name][1])
               if p.name in _AUTO else p for p in _snaplock.PARAMS)
_SNAP = [p.name for p in PARAMS]


def generate(length, width, height, board_thickness, **kwargs) -> FlatPattern:
    snap = {k[len("snap_"):]: kwargs.pop(k) for k in list(kwargs) if k in _SNAP}
    rte, panels, edges, xs = tuck_top_body(length, width, height, board_thickness, **kwargs)
    m = rte.metadata
    T = float(board_thickness)
    Ap, Bp = m["crease_to_crease"]["A"], m["crease_to_crease"]["B"]
    # thick board on a narrow carton: the glue flap (1.5T in at the seam)
    # runs into panel 3's lock flap below about B = 8T (robustness sweep)
    if not Bp > 9 * T:
        raise out_of_range("width")
    c = T  # flaps T in from each corner
    Lw = Ap - 2 * c
    Ww = min(Bp, xs[4] - xs[3]) - 2 * c
    t = snap.get("tongue_length")
    t = 0.3 * Bp if t is None else float(t)
    defaults = {"tongue_length": t,
                "tongue_width": 0.5 * Lw,
                "w_depth": min(0.67 * Bp, Lw / 2 - T)}
    for k, v in defaults.items():
        if snap.get(k) is None:
            snap[k] = v
    r = _snaplock.resolve(Lw, Ww, Bp, T, c, **snap)
    spans = [_snaplock.Span("panel_1", "L2", xs[0], xs[1]),
             _snaplock.Span("panel_2", "W", xs[1], xs[2], "left"),
             _snaplock.Span("panel_3", "L1", xs[2], xs[3]),
             _snaplock.Span("panel_4", "W", xs[3], xs[4], "right")]
    spanels, creases, path = _snaplock.bottom(spans, 0.0, r, c, Fold.MOUNTAIN)
    panels.extend(spanels)
    edges.extend(creases)
    edges.extend(path_edges(path))

    meta = dict(m)
    meta.update({
        "style": STYLE,
        "name": NAME,
        "former_code": None,
        "erection": "M",
        "stages": ["body", "joint", *_snaplock.STAGES, "minor", "tuck", "major"],
        "snap_lock": r.as_params(),
        "unconfirmed": m["unconfirmed"] + _SNAP,
        "params": {**m["params"], **r.as_params()},
    })
    return FlatPattern(STYLE, panels, edges, meta)


def _signature():
    sig = inspect.signature(_rte.generate)
    extra = [inspect.Parameter(p.name, inspect.Parameter.KEYWORD_ONLY, default=None)
             for p in PARAMS]
    return sig.replace(parameters=list(sig.parameters.values()) + extra)


generate.__signature__ = _signature()
generate.__doc__ = """Flat blank of an ECMA A55.20.01.03 from A x B x H.

The reverse tuck end's parameters (``ecma_a20_20_03_01``; they shape the
top closure, here on panel 3) plus the snap lock bottom's (``_snaplock``,
named ``snap_*`` as on FEFCO 0215 / 0216)."""


SCHEMA = replace(
    _rte.SCHEMA, code=STYLE, name=NAME,
    height=Dimension("H (between the end creases)",
                     "ECMA H: height between the bottom and top creases"),
    params=_rte.SCHEMA.params + PARAMS)
