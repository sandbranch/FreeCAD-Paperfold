"""FEFCO 0203: full overlap slotted container (FOL).

Confirmed in the FEFCO code (International Fibreboard Case Code, 11th ed.,
2007, p. 27, layout 0203): one piece with a manufacturer's joint, panels
L, B, L, B of height H, and every flap at both ends labelled B, so each
outer flap reaches right across the opening and the two outer flaps lie
fully on top of each other. Dimensions inside L x B x H (p. 5).

First-principles defaults
    * Flap length = B + width allowance (the score-to-score width): an
      outer flap hinged on one length wall's mid-plane reaches the other's.
      ``flap_length`` overrides it (for example to leave a small gap).
    * The two outer flaps cannot share a plane, so the second one (on
      ``length_2``) is folded last and lies one caliper further out
      (fold layer +1.5 T). The board takes that extra caliper at its
      crease; the score itself is not moved.
    * Inner flaps follow the drawing (also B long). When the inside length
      is too short for both (2 x flap length > L + length allowance - T),
      they overlap too, so the second one (on ``width_2``) folds first and
      lies one caliper further in; the fold check then shows the inside
      height reduced by T at that end. ``inner_flap_length`` overrides.
    * Allowances T, T, 2T as in 0201: the depth allowance still sets the
      flap crease at the inner / outer flap interface; the extra outer
      layer stacks outside it.

Unconfirmed defaults: slot width, glue flap width, glue tab taper as in
FEFCO 0201.
"""

from __future__ import annotations

from ..messages import error

from .. import grain as _grain

from dataclasses import replace

from ..params import Param
from ..pattern import FlatPattern
from . import _slotted, fefco_0201

STYLE = "FEFCO 0203"
NAME = "Full overlap slotted container (FOL)"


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
    flap_length: float | None = None,
    inner_flap_length: float | None = None,
    joint_gap: float | None = None,
    glue_flap_width: float = fefco_0201.DEFAULT_GLUE_FLAP_WIDTH,
    glue_tab_taper: float = fefco_0201.DEFAULT_GLUE_TAB_TAPER,
    joint_panel: str = "length",
    joint_side: str = "inside",
) -> FlatPattern:
    """Flat blank of a full overlap container from inside L x B x H.

    ``flap_length`` (outer flaps) defaults to B + width allowance,
    ``inner_flap_length`` to the same, at most L + length allowance - 2T
    (clear of the opposite wall and an inside glue tab on it). Other parameters as FEFCO 0201.
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    joint_gap = _slotted.joint_gap_default(joint_gap, T)
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    aL = T if length_allowance is None else float(length_allowance)
    aW = T if width_allowance is None else float(width_allowance)
    aH = 2 * T if height_allowance is None else float(height_allowance)
    s = T if slot_width is None else float(slot_width)
    if W + aW > L + aL + 1e-9:
        raise error("the inner flaps would reach past the opposite wall: the width "
                    "must not exceed the length (FEFCO: L is the longer side at the "
                    "opening)")
    Fo = W + aW if flap_length is None else float(flap_length)
    # inner flaps as long as the outer ones, but stopping 2T short of the
    # opposite wall's mid-plane (a near-square opening; clears the inside
    # glue tab on the joint wall)
    Fi = min(Fo, L + aL - 2 * T) if inner_flap_length is None else float(inner_flap_length)
    if not (Fo > 0 and Fi > 0):
        raise error("flap lengths must be positive")
    inner_overlap = 2 * Fi > L + aL - T + 1e-9
    flaps = _slotted.Closure(Fo, Fi, outer_overlap=True, inner_overlap=inner_overlap)
    pat = _slotted.build(
        STYLE, NAME, L, W, H, T, aL=aL, aW=aW, aH=aH, slot_width=s,
        joint_gap=joint_gap, glue_flap_width=glue_flap_width,
        glue_tab_taper=glue_tab_taper, joint_panel=joint_panel,
        joint_side=joint_side, bottom=flaps, top=flaps)
    m = pat.metadata
    m["flap_length"] = Fo
    m["inner_flap_length"] = Fi
    m["inner_flaps_overlap"] = inner_overlap
    m["unconfirmed"] = ["slot_width", "glue_flap_width", "glue_tab_taper"]
    m["params"] = {
        "length_allowance": aL,
        "width_allowance": aW,
        "height_allowance": aH,
        "slot_width": s,
        "flap_length": Fo,
        "inner_flap_length": Fi,
        "joint_gap": float(joint_gap),
        "glue_flap_width": m["joint"]["glue_flap_width"],
        "glue_tab_taper": m["joint"]["glue_tab_taper"],
        "joint_panel": joint_panel,
        "joint_side": joint_side,
    }
    return pat


def _params():
    out = []
    for p in fefco_0201.SCHEMA.params:
        if p.name == "flap_gap":
            out.append(Param("flap_length", "Outer flap length",
                             tooltip="Length of the outer flaps; full overlap means "
                                     "each reaches the opposite wall",
                             auto="B + width allowance"))
            out.append(Param("inner_flap_length", "Inner flap length",
                             tooltip="Length of the inner flaps (FEFCO draws them "
                                     "as long as the outer ones)",
                             auto="outer flap length, at most L + allowance - 2T"))
            continue
        out.append(p)
    return tuple(out)


SCHEMA = replace(fefco_0201.SCHEMA, code=STYLE, name=NAME, params=_params())


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
