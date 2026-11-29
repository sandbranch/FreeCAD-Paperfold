"""FEFCO 0711: ready-glued case with a crash-lock (automatic) bottom and
0201 top flaps.

FEFCO Code 12th edition (2022), p. 92, read at 330 dpi: the same
construction drawn mirrored (panels L, W, L, W with the joint tab on the
first L panel at the left), which describes the same box mirrored, so the
blank keeps the 11th edition's order (changing it would change every
existing blank). The cut details differ and follow the 12th edition by
default (``edition``, profile "fefco2022" in ``_crashlock``): the notch
chamfer runs the full notch depth, the lead-in slant is shallower, and the
L flap's outer side tapers (about 0.09 x flap depth).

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

from ..messages import error

from .. import grain as _grain

from dataclasses import replace

from ..params import FEFCO_EDITIONS, Param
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
    joint_gap: float | None = None,
    glue_flap_width: float = fefco_0201.DEFAULT_GLUE_FLAP_WIDTH,
    glue_tab_taper: float = fefco_0201.DEFAULT_GLUE_TAB_TAPER,
    joint_side: str = "inside",
    crash_l_depth: float | None = None,
    crash_b_depth: float | None = None,
    crash_lock_width: float | None = None,
    crash_lock_offset: float | None = None,
    crash_corner_clearance: float | None = None,
    crash_b_flap_taper: float | None = None,
    crash_corner_nick: float | None = None,
    crash_notch_chamfer: float | None = None,
    crash_lead_in_width: float | None = None,
    crash_lead_in_depth: float | None = None,
    crash_l_flap_taper: float | None = None,
    crash_b_corner_radius: float | None = None,
    edition: str = "2022",
) -> "FlatPattern":  # noqa: F821
    """Flat blank of a FEFCO 0711 from inside L x B x H.

    The 0201 parameters as in :func:`fefco_0201.generate` (``joint_panel``
    is fixed to ``"width"``), plus the crash-lock bottom: L flap depth,
    B flap depth, lock notch width and offset from the diagonal's corner,
    corner clearance, the B flap's taper, and the cut details as drawn on
    p. 61 (corner nick, notch chamfer, lead-in slant, L flap taper) and
    p. 92 (rounded B flap corners; see ``_crashlock``). ``edition`` picks the cut details' defaults: the
    12th edition's drawing (``"2022"``, p. 92) or the 11th's (``"2007"``,
    p. 61).
    """
    if edition not in FEFCO_EDITIONS:
        raise error("edition must be '2022' or '2007'")
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    joint_gap = _slotted.joint_gap_default(joint_gap, T)
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    aL = T if length_allowance is None else float(length_allowance)
    aW = T if width_allowance is None else float(width_allowance)
    aH = 2 * T if height_allowance is None else float(height_allowance)
    s = T if slot_width is None else float(slot_width)
    if flap_gap < 0:
        raise error("flap_gap must not be negative")
    F = (W + aW - flap_gap) / 2.0
    if not F > 0:
        raise error("flap_gap leaves no flap")
    pat = _slotted.build(
        STYLE, NAME, L, W, H, T, aL=aL, aW=aW, aH=aH, slot_width=s,
        joint_gap=joint_gap, glue_flap_width=glue_flap_width,
        glue_tab_taper=glue_tab_taper, joint_panel="width",
        joint_side=joint_side, bottom=None, top=_slotted.Closure(F, F))
    Lp, Wp = L + aL, W + aW
    r = _crashlock.resolve(
        Lp - joint_gap, Wp, T, l_depth=crash_l_depth, b_depth=crash_b_depth,
        lock_width=crash_lock_width, lock_offset=crash_lock_offset,
        corner_clearance=crash_corner_clearance, b_flap_taper=crash_b_flap_taper,
        corner_nick=crash_corner_nick, notch_chamfer=crash_notch_chamfer,
        lead_in_width=crash_lead_in_width, lead_in_depth=crash_lead_in_depth,
        l_flap_taper=crash_l_flap_taper, b_corner_radius=crash_b_corner_radius,
        profile="fefco2022" if edition == "2022" else "fefco")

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
    assert abs(path[-1][0][0] - x_end) < 1e-9

    m = pat.metadata
    m["erection"] = "M"
    m["flap_length"] = F
    m["flap_gap"] = float(flap_gap)
    m["stages"] = ["body", "joint", *_crashlock.STAGES, "minor", "major"]
    m["expected_overlaps"] = expected
    m["crash_lock"] = r.as_params()
    m["unconfirmed"] = ["slot_width", "glue_flap_width", "glue_tab_taper",
                        "crash_l_depth", "crash_lock_width", "crash_b_flap_taper",
                        *_crashlock.DETAILS]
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
        "edition": edition,
    }
    m["edition"] = edition
    return pat


def crash_params(profile: str) -> tuple:
    """The crash-lock parameters, with the detail defaults of ``profile``
    ("fefco": both FEFCO editions, "ecma")."""
    fefco = profile == "fefco"
    return CRASH_PARAMS + (
        Param("crash_corner_nick", "Crash corner nick",
              tooltip="The diagonal starts as a cut from the corner and becomes a "
                      "crease this far along; the glue area's corner is cut off "
                      "square to the diagonal (= corner clearance: plain corner)",
              auto="0.13 x L flap depth" if fefco else "0.16 x L flap depth",
              unconfirmed=True),
        Param("crash_notch_chamfer", "Notch chamfer",
              tooltip="45 degree chamfer on the glue side of the lock notch, at "
                      "the free edge", auto="notch depth (12th edition), 0.45 x notch width (11th)" if fefco
              else "notch depth (continues the diagonal)", unconfirmed=True),
        Param("crash_lead_in_width", "Notch lead-in width",
              tooltip="How far along the free edge the notch's other side slants "
                      "out (guides the other flap in)",
              auto="notch width (12th edition), 1.05 x notch width (11th)" if fefco
              else "notch width",
              unconfirmed=True),
        Param("crash_lead_in_depth", "Notch lead-in depth",
              tooltip="How deep the lead-in slant reaches into the notch",
              auto="0.57 x notch width (12th edition), 0.45 x (11th)" if fefco
              else "notch width", unconfirmed=True),
        Param("crash_l_flap_taper", "Crash L flap taper",
              tooltip="How far the long-side flap's outer side is set back at its "
                      "free edge",
              auto="0.09 x L flap depth (12th edition), 0 (11th)" if fefco
              else "0.1 x L flap depth",
              unconfirmed=True),
        Param("crash_b_corner_radius", "Crash B flap corner radius",
              tooltip="Radius of the short-side flap's two free-edge corners",
              auto="0.066 x B flap depth (12th edition), 0 (11th)" if fefco
              else "0 (square corners)",
              unconfirmed=True),
    )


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
    return tuple(out) + crash_params("fefco") + (
        Param("edition", "FEFCO Code edition", kind="choice", default="2022",
              choices=FEFCO_EDITIONS,
              tooltip="Which edition's drawing sets the defaults that differ: "
                      "2022 (12th) or 2007 (11th)"),)


SCHEMA = replace(fefco_0201.SCHEMA, code=STYLE, name=NAME, params=_params())


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
