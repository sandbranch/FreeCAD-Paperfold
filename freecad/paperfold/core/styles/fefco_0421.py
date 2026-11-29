"""FEFCO 0421: one-piece folder with double end walls, eared front and
rear walls and a plain tuck-in lid.

Source: FEFCO Code, 12th edition (2022), p. 51, layout 0421 (M/A),
read at 900 dpi. The 11th edition's drawing (2007, p. 43) left the end
walls unclear (what looked like lugs on the outer end panel); the 12th
edition's vector drawing settles it:

    * Across the blank: front wall H, base W, rear wall H, lid W, tuck;
      L runs the other way (the lid spans the full base length).
    * At both L ends of the base a double end wall: outer panel H, two
      creases close together (the rim), inner panel ending in two locking
      tabs that go into two slots at the base crease. The inner panel is a
      little narrower than the outer one, whose edges run on the base's
      wall creases.
    * The front and rear walls carry an ear at each end, hinged on the end
      crease line, which folds in between the outer and inner end panels.
    * The lid has no side flaps (unlike 0427 on p. 53 of the same edition,
      which is otherwise the same layout) and a tuck with cut corners.

So this is the 0427 builder (:mod:`fefco_0427`, every first-principles
rule there applies: layers outer / ear / inner, 2T rim, allowances 5T, T,
T, lid depth B - T, tuck 3T short of each end) without the lid side flaps
and the tuck ears, with two locking tabs per end centred a quarter of B
from each wall (read off the drawing, 0.25 and 0.75 of the base).
The tuck's cut corners as drawn (``tuck_corners="cut"``, the default
since the edition audit; "round" gives the earlier rounded rectangle):
measured at 660 dpi, the tuck is about half the wall height deep
(``tuck_length`` default 0.5 x H + allowance with cut corners), the sides slant in from the hinge ends at about 16
degrees and are rounded into the free edge, which starts about half the
tuck depth in from each end (``tuck_corner_inset``), fillet radius about
a quarter of the depth. Deviation kept: the hinge starts 3T in from each
lid end (FEFCO draws the tuck the full lid length at the hinge; there it
would run into the inner end panels). Unconfirmed defaults: ear length, tuck length
and corner radius (as 0427), locking tab width min(0.2 B, 30 mm).
"""

from __future__ import annotations

from .. import grain as _grain
from ..params import StyleSchema
from ..pattern import FlatPattern
from . import fefco_0427 as _m

STYLE = _m.STYLE_0421
NAME = _m.NAME_0421

_DROP = ("lid_flap_length", "lid_flap_taper", "lid_flap_shape", "lid_flap_corner_radius",
         "tuck_ears", "tuck_ear_length",
         "tuck_ear_radius", "edition")


def generate(length, width, height, board_thickness, *, length_allowance=None,
             width_allowance=None, height_allowance=None, ear_length=None, ear_lead_in_width=None,
             ear_lead_in_depth=None,
             tuck_length=None, tuck_corner_radius=None, tuck_corners="cut",
             tuck_corner_inset=None, lock_tabs="yes",
             lock_tab_width=None, lock_tab_count=2, arc_segments=16) -> FlatPattern:
    """Flat blank of a FEFCO 0421 folder from inside L x B x H (see the
    module docstring and :func:`fefco_0427.generate` for the parameters)."""
    if tuck_length is None and tuck_corners == "cut":
        # drawn about half the wall height (p. 51), with the cut corners
        aH = float(board_thickness) if height_allowance is None else float(height_allowance)
        tuck_length = 0.5 * (float(height) + aH)
    return _m._build(length, width, height, board_thickness,
                     length_allowance=length_allowance, width_allowance=width_allowance,
                     height_allowance=height_allowance, ear_length=ear_length,
                     ear_lead_in_width=ear_lead_in_width,
                     ear_lead_in_depth=ear_lead_in_depth,
                     tuck_length=tuck_length, tuck_corner_radius=tuck_corner_radius,
                     tuck_ears="no", tuck_corners=tuck_corners,
                     tuck_corner_inset=tuck_corner_inset, lock_tabs=lock_tabs, lock_tab_width=lock_tab_width,
                     lock_tab_count=lock_tab_count, arc_segments=arc_segments,
                     _variant="0421")


def _params():
    out = []
    for p in _m.SCHEMA.params:
        if p.name in _DROP or p.name == "flute_direction":
            continue
        if p.name == "lock_tab_width":
            p = type(p)(**{**p.__dict__, "auto": "min(0.2 B, 30) for two tabs"})
        if p.name == "tuck_corners":
            p = type(p)(**{**p.__dict__, "default": "cut",
                           "tooltip": "Cut corners as the 12th edition draws them (sides "
                                      "slanting in from the hinge ends, rounded into the "
                                      "free edge), or round corners"})
        if p.name == "tuck_length":
            p = type(p)(**{**p.__dict__, "auto": "0.5 x height (cut corners, as drawn), "
                                                 "height - 2T (round)"})
        if p.name == "tuck_corner_radius":
            p = type(p)(**{**p.__dict__, "auto": "0.27 x tuck length (cut corners), "
                                                 "0.6 x (round)"})
        if p.name == "ear_lead_in_width":
            p = type(p)(**{**p.__dict__, "auto": "0.15 x height (as drawn, p. 51)"})
        if p.name == "ear_lead_in_depth":
            p = type(p)(**{**p.__dict__, "auto": "0.33 x ear length"})
        if p.name == "lock_tab_count":
            p = type(p)(**{**p.__dict__, "default": 2, "auto": ""})
        out.append(p)
    return tuple(out)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="FEFCO",
    length=_m.SCHEMA.length,
    width=_m.SCHEMA.width,
    height=_m.SCHEMA.height,
    params=_params(),
)

generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
