"""FEFCO 0216: slotted case with 0201 top flaps and a snap-lock bottom.

Source: FEFCO Code 12th edition (2022), p. 23 (erection M), vector drawing
read at 330 dpi: panels L, W, L, W with the joint tab at the left of the
first L panel, top flaps 1/2 W as 0201, the "1-2-3" snap-lock bottom of
``_snaplock`` (notched flap on the first L panel, tongued flap on the
second, W flaps full depth on the half towards the second L panel).
Dimensions inside L x W x H, drawn from the inside, every bend a valley.

Allowances T, T and 2.5T: the top closes as 0201 (inner flaps T/2 in),
the bottom has three layers (W flaps, first L flap, second L flap
innermost), so its inner face is 1.5T above the crease line. Unconfirmed:
the 0201 parameters (slot width, glue flap width and taper) and the snap
lock's (see ``_snaplock``).
"""

from __future__ import annotations

from ..messages import error

from dataclasses import replace

from .. import grain as _grain
from ..pattern import Fold, LineType, PanelKind, path_edges
from . import _slotted, _snaplock, fefco_0201

STYLE = "FEFCO 0216"
NAME = "Slotted case with a snap-lock bottom"


def build(style, name, length, width, height, board_thickness, *, top, aH_default,
          length_allowance=None, width_allowance=None, height_allowance=None,
          slot_width=None, flap_gap=0.0, joint_gap=None,
          glue_flap_width=fefco_0201.DEFAULT_GLUE_FLAP_WIDTH,
          glue_tab_taper=fefco_0201.DEFAULT_GLUE_TAB_TAPER, joint_side="inside",
          snap_kwargs=None):
    """Body (0201 builder, length panel first, open bottom) plus the snap
    lock; ``top`` is a ``_slotted.Closure`` or None (0215 adds its own)."""
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    joint_gap = _slotted.joint_gap_default(joint_gap, T)
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    aL = T if length_allowance is None else float(length_allowance)
    aW = T if width_allowance is None else float(width_allowance)
    aH = aH_default * T if height_allowance is None else float(height_allowance)
    s = T if slot_width is None else float(slot_width)
    if flap_gap < 0:
        raise error("flap_gap must not be negative")
    pat = _slotted.build(
        style, name, L, W, H, T, aL=aL, aW=aW, aH=aH, slot_width=s,
        joint_gap=joint_gap, glue_flap_width=glue_flap_width,
        glue_tab_taper=glue_tab_taper, joint_panel="length",
        joint_side=joint_side, bottom=None, top=top(L + aL, W + aW) if top else None)
    walls = [p for p in pat.panels if p.kind is PanelKind.PANEL]
    spans = []
    n_l = 0
    for p in walls:
        x0, _, x1, _ = p.bbox
        if p.metadata["side"] == "length":
            n_l += 1
            spans.append(_snaplock.Span(p.name, "L1" if n_l == 1 else "L2", x0, x1))
        else:  # the W flap's tongue faces the second L panel
            spans.append(_snaplock.Span(p.name, "W", x0, x1,
                                        "right" if n_l == 1 else "left"))
    Lw = spans[0].x1 - spans[0].x0
    Ww = min(sp.x1 - sp.x0 for sp in spans if sp.role == "W")
    r = _snaplock.resolve(Lw - s, Ww - s, W + aW, T, s / 2, **(snap_kwargs or {}))
    panels, creases, path = _snaplock.bottom(spans, 0.0, r, s / 2, Fold.VALLEY)
    cuts = [e for e in pat.edges if e.line_type is LineType.CUT
            and abs(e.start[1]) < 1e-9 and abs(e.end[1]) < 1e-9]
    assert len(cuts) == 1, cuts
    pat.edges.remove(cuts[0])
    pat.panels.extend(panels)
    pat.edges.extend(creases)
    pat.edges.extend(path_edges(path))
    m = pat.metadata
    m["erection"] = "M"
    m["edition"] = "2022"
    m["flap_gap"] = float(flap_gap)
    m["snap_lock"] = r.as_params()
    m["unconfirmed"] = ["slot_width", "glue_flap_width", "glue_tab_taper",
                        *(p.name for p in _snaplock.PARAMS)]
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


def snap_kwargs(kw: dict) -> dict:
    names = {p.name: p.name[len("snap_"):] for p in _snaplock.PARAMS}
    return {names[k]: v for k, v in kw.items() if k in names}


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
    snap_l_depth: float | None = None,
    snap_tongue_length: float | None = None,
    snap_tongue_width: float | None = None,
    snap_notch_clearance: float | None = None,
    snap_w_depth: float | None = None,
    snap_w_tongue_width: float | None = None,
    snap_w_shoulder: float | None = None,
) -> "FlatPattern":  # noqa: F821
    """Flat blank of a FEFCO 0216 from inside L x W x H: the 0201
    parameters (``joint_panel`` fixed to ``"length"``, as drawn) plus the
    snap lock's (see ``_snaplock``)."""
    kw = dict(snap_l_depth=snap_l_depth, snap_tongue_length=snap_tongue_length,
              snap_tongue_width=snap_tongue_width,
              snap_notch_clearance=snap_notch_clearance, snap_w_depth=snap_w_depth,
              snap_w_tongue_width=snap_w_tongue_width, snap_w_shoulder=snap_w_shoulder)

    def top(Lp, Wp):
        F = (Wp - flap_gap) / 2.0
        if not F > 0:
            raise error("flap_gap leaves no flap")
        return _slotted.Closure(F, F)

    pat = build(STYLE, NAME, length, width, height, board_thickness, top=top,
                aH_default=2.5, length_allowance=length_allowance,
                width_allowance=width_allowance, height_allowance=height_allowance,
                slot_width=slot_width, flap_gap=flap_gap, joint_gap=joint_gap,
                glue_flap_width=glue_flap_width, glue_tab_taper=glue_tab_taper,
                joint_side=joint_side, snap_kwargs=snap_kwargs(kw))
    m = pat.metadata
    m["flap_length"] = (m["score_to_score"]["width"] - flap_gap) / 2.0
    m["stages"] = ["body", "joint", *_snaplock.STAGES, "minor", "major"]
    return pat


def _params():
    out = [p for p in fefco_0201.SCHEMA.params if p.name != "joint_panel"]
    out = [replace(p, auto="2.5T (three layers in the bottom, two at the top)")
           if p.name == "height_allowance" else p for p in out]
    return tuple(out) + _snaplock.PARAMS


SCHEMA = replace(fefco_0201.SCHEMA, code=STYLE, name=NAME, params=_params())

generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
