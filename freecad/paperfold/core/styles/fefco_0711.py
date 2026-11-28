"""FEFCO 0711: ready-glued case with a crash-lock (automatic) bottom and
0201 top flaps.

Confirmed in the FEFCO code (International Fibreboard Case Code, 11th ed.,
2007, p. 61, layout 0711, erection M): panels B, L, B, L of height H
with a glued joint, top flaps as 0201 (slotted), and a crash-lock bottom:
each L panel's flap has a 45 degree line from its corner with the
preceding B panel and a notch near the middle; each B panel's flap has a
45 degree edge at its corner with the preceding L panel (the joint corner
for the first one) and a slanted edge at the other. Dimensions inside
L x B x H (p. 5), drawn from the inside, so all bends are inward
(valleys), except the diagonal, see below.

Choices made here (see ``_crashlock`` for the bottom geometry)
    * Body and top flaps from the 0201 builder with ``joint_panel="width"``
      (panel order B, L, B, L as drawn); the glue tab sits on the first B
      panel at the left, as the other slotted styles here put it, where
      FEFCO draws it on the last L panel at the right. Same seam corner,
      so the bottom works the same.
    * FEFCO draws the diagonal with a short-dash line that matches none of
      the p. 5 symbols exactly (closest: PL, perforation). It is a crease
      here (the fold needs a hinge there); flat when erected, so its fold
      angle is 0, and outward (CO) in the knocked-down tube.
    * Allowances T / T / 2T as for 0201: the bottom has two layers (L flaps
      outer, B flaps inner), like a 0201 closure.

Unconfirmed: the 0201 parameters (slot width, glue flap width and taper)
and the crash-lock ones listed in ``_crashlock``.
"""

from __future__ import annotations

from .. import grain as _grain

from dataclasses import replace

from ..params import Param
from ..pattern import Fold, LineType, PanelKind, path_edges
from . import _crashlock, _slotted, fefco_0201

STYLE = "FEFCO 0711"
NAME = "Crash-lock bottom case"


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
    flap_gap: float = 0.0,
    joint_gap: float = fefco_0201.DEFAULT_JOINT_GAP,
    glue_flap_width: float = fefco_0201.DEFAULT_GLUE_FLAP_WIDTH,
    glue_tab_taper: float = fefco_0201.DEFAULT_GLUE_TAB_TAPER,
    joint_side: str = "inside",
    crash_l_depth: float | None = None,
    crash_b_depth: float | None = None,
    crash_lock_width: float | None = None,
    crash_lock_offset: float | None = None,
    crash_corner_clearance: float | None = None,
    crash_b_flap_taper: float | None = None,
) -> "FlatPattern":  # noqa: F821
    """Flat blank of a FEFCO 0711 from inside L x B x H.

    The 0201 parameters as in :func:`fefco_0201.generate` (``joint_panel``
    is fixed to ``"width"``), plus the crash-lock bottom: L flap depth,
    B flap depth, lock notch width and offset from the diagonal's corner,
    corner clearance, and the B flap's taper (see ``_crashlock``).
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    aL = T if length_allowance is None else float(length_allowance)
    aW = T if width_allowance is None else float(width_allowance)
    aH = 2 * T if height_allowance is None else float(height_allowance)
    s = T if slot_width is None else float(slot_width)
    if flap_gap < 0:
        raise ValueError("flap_gap must not be negative")
    F = (W + aW - flap_gap) / 2.0
    if not F > 0:
        raise ValueError("flap_gap leaves no flap")
    pat = _slotted.build(
        STYLE, NAME, L, W, H, T, aL=aL, aW=aW, aH=aH, slot_width=s,
        joint_gap=joint_gap, glue_flap_width=glue_flap_width,
        glue_tab_taper=glue_tab_taper, joint_panel="width",
        joint_side=joint_side, bottom=None, top=_slotted.Closure(F, F))
    Lp, Wp = L + aL, W + aW
    r = _crashlock.resolve(
        Lp - joint_gap, Wp, T, l_depth=crash_l_depth, b_depth=crash_b_depth,
        lock_width=crash_lock_width, lock_offset=crash_lock_offset,
        corner_clearance=crash_corner_clearance, b_flap_taper=crash_b_flap_taper)

    walls = [p for p in pat.panels if p.kind is PanelKind.PANEL]
    spans = []
    for p in walls:
        x0, _, x1, _ = p.bbox
        role = "L" if p.metadata["side"] == "length" else "B"
        spans.append(_crashlock.Span(p.name, role, x0, x1, "left"))
    x_end = spans[-1].x1
    panels, creases, path, expected = _crashlock.bottom(spans, 0.0, r, Fold.VALLEY)

    # swap the open bottom edge for the crash-lock outline
    cuts = [e for e in pat.edges if e.line_type is LineType.CUT
            and abs(e.start[1]) < 1e-9 and abs(e.end[1]) < 1e-9]
    assert len(cuts) == 1, cuts
    pat.edges.remove(cuts[0])
    pat.panels.extend(panels)
    pat.edges.extend(creases)
    pat.edges.extend(path_edges(path))
    assert abs(path[-1][0] - x_end) < 1e-9

    m = pat.metadata
    m["erection"] = "M"
    m["flap_length"] = F
    m["flap_gap"] = float(flap_gap)
    m["stages"] = ["body", "joint", *_crashlock.STAGES, "minor", "major"]
    m["expected_overlaps"] = expected
    m["crash_lock"] = r.as_params()
    m["unconfirmed"] = ["slot_width", "glue_flap_width", "glue_tab_taper",
                        "crash_l_depth", "crash_lock_width", "crash_b_flap_taper"]
    m["params"] = {
        "length_allowance": aL,
        "width_allowance": aW,
        "height_allowance": aH,
        "slot_width": s,
        "flap_gap": float(flap_gap),
        "joint_gap": float(joint_gap),
        "glue_flap_width": m["joint"]["glue_flap_width"],
        "glue_tab_taper": m["joint"]["glue_tab_taper"],
        "joint_side": joint_side,
        **r.as_params(),
    }
    return pat


CRASH_PARAMS = (
    Param("crash_l_depth", "Crash L flap depth",
          tooltip="Depth of the long-side bottom flaps (they overlap at the middle)",
          auto="0.75 x B panel", unconfirmed=True),
    Param("crash_b_depth", "Crash B flap depth",
          tooltip="Depth of the short-side bottom flaps, which the glue areas "
                  "are glued to", auto="lock offset"),
    Param("crash_lock_width", "Lock notch width",
          tooltip="Width of the notch in each long-side flap",
          auto="min(0.15 x L panel, 0.25 x L flap depth)", unconfirmed=True),
    Param("crash_lock_offset", "Lock notch offset",
          tooltip="Distance from the diagonal's corner to the notch, where the "
                  "45 degree crease ends",
          auto="min(L panel / 2 - notch width, 0.75 x L flap depth)"),
    Param("crash_corner_clearance", "Crash corner clearance",
          tooltip="Flaps stop this far short of the corners; the diagonal "
                  "starts on the 45 degree line through the corner",
          auto="T"),
    Param("crash_b_flap_taper", "Crash B flap taper",
          tooltip="How far the short-side flap's slanted edge is set back at "
                  "its tip", auto="0.25 x B flap depth", unconfirmed=True),
)


def _params():
    out = [p for p in fefco_0201.SCHEMA.params if p.name != "joint_panel"]
    out = [replace(p, auto="2T (two layers per closure, as 0201)")
           if p.name == "height_allowance" else p for p in out]
    return tuple(out) + CRASH_PARAMS


SCHEMA = replace(fefco_0201.SCHEMA, code=STYLE, name=NAME, params=_params())


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
