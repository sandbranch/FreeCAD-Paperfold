"""FEFCO 0200: half slotted container (HSC), an RSC without top flaps.

Confirmed in the FEFCO code (International Fibreboard Case Code, 11th ed.,
2007, p. 26, layout 0200): one piece with a manufacturer's joint, four
panels L, B, L, B of height H and flaps on one end only, each flap
labelled 1/2 B, so the outer flaps meet in the middle as in 0201. The
other end is an open, plain cut edge. Dimensions are inside L x B x H
(p. 5; H "from the top of the opening to the base").

First-principles defaults
    * ``height_allowance`` = T. In 0201 the two caliper depth allowance
      puts each flap crease at the interface of the inner and outer flaps
      (one caliper per closure). Here only the bottom closure stacks, and
      the open end is a plain board edge, so one caliper: inside height =
      score-to-score height - T, measured from the inner flaps' upper face
      to the top edge. Length and width allowances T as in 0201.
    * Flap length (B + width allowance - flap gap) / 2, the 0201 rule.

Unconfirmed defaults: slot width, glue flap width, glue tab taper, the same
parameters and values as FEFCO 0201 (see that module).
"""

from __future__ import annotations

from ..messages import error

from .. import grain as _grain

from dataclasses import replace

from ..params import StyleSchema
from ..pattern import FlatPattern
from . import _slotted, fefco_0201

STYLE = "FEFCO 0200"
NAME = "Half slotted container (HSC)"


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
    joint_panel: str = "length",
    joint_side: str = "inside",
    open_end: str = "top",
) -> FlatPattern:
    """Flat blank of a half slotted container from inside L x B x H.

    Parameters are those of FEFCO 0201 (see :func:`fefco_0201.generate`),
    except that ``height_allowance`` defaults to T, plus ``open_end``:
    ``"top"`` (flaps at the bottom of the drawing, as FEFCO draws it) or
    ``"bottom"``.
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    joint_gap = _slotted.joint_gap_default(joint_gap, T)
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    if open_end not in ("top", "bottom"):
        raise error("open_end must be 'top' or 'bottom'")
    aL = T if length_allowance is None else float(length_allowance)
    aW = T if width_allowance is None else float(width_allowance)
    aH = T if height_allowance is None else float(height_allowance)
    s = T if slot_width is None else float(slot_width)
    if flap_gap < 0:
        raise error("flap_gap must not be negative")
    F = (W + aW - flap_gap) / 2.0
    if not F > 0:
        raise error("flap_gap leaves no flap")
    flaps = _slotted.Closure(F, F)
    pat = _slotted.build(
        STYLE, NAME, L, W, H, T, aL=aL, aW=aW, aH=aH, slot_width=s,
        joint_gap=joint_gap, glue_flap_width=glue_flap_width,
        glue_tab_taper=glue_tab_taper, joint_panel=joint_panel,
        joint_side=joint_side,
        bottom=flaps if open_end == "top" else None,
        top=flaps if open_end == "bottom" else None)
    m = pat.metadata
    m["flap_length"] = F
    m["flap_gap"] = float(flap_gap)
    m["open_end"] = open_end
    m["unconfirmed"] = ["slot_width", "glue_flap_width", "glue_tab_taper"]
    m["params"] = {
        "length_allowance": aL,
        "width_allowance": aW,
        "height_allowance": aH,
        "slot_width": s,
        "flap_gap": float(flap_gap),
        "joint_gap": float(joint_gap),
        "glue_flap_width": m["joint"]["glue_flap_width"],
        "glue_tab_taper": m["joint"]["glue_tab_taper"],
        "joint_panel": joint_panel,
        "joint_side": joint_side,
        "open_end": open_end,
    }
    return pat


def _params():
    from ..params import Param

    out = []
    for p in fefco_0201.SCHEMA.params:
        if p.name == "height_allowance":
            p = replace(p, tooltip="Added to H to get the score-to-score height "
                                   "(flap crease to open edge)",
                        auto="T (one board caliper: one closure)")
        out.append(p)
    out.append(Param("open_end", "Open end", kind="choice", default="top",
                     choices=("top", "bottom"),
                     tooltip="Which end of the case has no flaps"))
    return tuple(out)


SCHEMA = replace(fefco_0201.SCHEMA, code=STYLE, name=NAME, params=_params())


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
