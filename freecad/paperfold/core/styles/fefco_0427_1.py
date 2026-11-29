"""FEFCO 0427.1: two-piece folder with double end walls and a tuck-in lid
(new in the 12th edition).

Source: FEFCO Code, 12th edition (2022), p. 53, layout 0427.1 (M), read
from the page's vector paths (``pdftocairo -svg``) and a 330 dpi render
of the 3D sketch. Two blanks:

    * Body: base W x L+ with a wall H on each long side (no lid), each wall
      with an ear at both ends, and at both L ends the double end wall of
      0427 (outer panel, rim, inner panel with two locking tabs into two
      slots at the base crease).
    * Lid piece: a rear wall H with an ear at both ends, the lid W+ with
      rounded side flaps about H deep at both ends, and the tuck with an ear at each end
      (as 0427's tuck).

The drawing puts the lid piece's ear creases between the base's end
creases and the body walls' ear creases (inset about 0.8 and 1.6 pt on
a base of 84 pt), the lid's side flap creases further in, and draws the
lid W+ against the body's W and the base L+ against the lid's L. Read
together with the 3D sketch (the lid hinges on a wall standing at the
rear): the lid piece's rear wall stands outside the body's rear wall and
its ears go into the end walls outside the body's ears, so nothing is
glued; the end walls hold the lid on.

First-principles geometry (see :mod:`fefco_0427` for the shared rules)
    * Layers in each end wall, from the outside in: outer panel, lid
      piece ear (one caliper in), body ear (two), inner panel (three), lid
      side flap (four). So the rim is 3T, the slots 4T deep and
      ``length_allowance`` 7T (3.5T per end; the base's L+).
    * The lid piece's rear wall and lid are T in from each end crease, so
      its ears, hinged on the wall's ends, lie one caliper in; the body's
      walls end 2T in from the end creases (their ears lie two calipers
      in, and the wall ends clear the lid piece's ears).
    * The lid piece's rear wall is H + T (``height_allowance``) high from
      the base's mid-plane and stands one caliper outside the body's rear
      wall, so the lid hinges where 0427's does and its depth is B + T
      (the drawing's W+), the tuck lying one caliper inside the front wall.
    * Lid side flaps from 2T past the lid crease (clear of the body's rear
      wall), the tuck 4T short of each end.

Unconfirmed defaults: as 0427, plus ``lid_wall_ear_length`` = min(0.35 x
(B + T), ear length) (drawn about 0.35 W).
"""

from __future__ import annotations

from .. import grain as _grain
from ..params import Param, StyleSchema
from ..pattern import FlatPattern
from . import fefco_0427 as _m

STYLE = _m.STYLE_04271
NAME = _m.NAME_04271

_DROP = ("edition", "flute_direction")


def generate(length, width, height, board_thickness, *, length_allowance=None,
             width_allowance=None, height_allowance=None, ear_length=None, ear_lead_in_width=None,
             ear_lead_in_depth=None,
             lid_wall_ear_length=None, lid_flap_length=None, lid_flap_taper=None,
             lid_flap_shape="auto", lid_flap_corner_radius=None,
             tuck_length=None, tuck_corner_radius=None, tuck_ears="yes",
             tuck_corners="round", tuck_corner_inset=None, tuck_ear_length=None,
             tuck_ear_radius=None, lock_tabs="yes", lock_tab_width=None,
             lock_tab_count=2, arc_segments=16) -> FlatPattern:
    """Body and lid blanks of a FEFCO 0427.1 from inside L x W x H (see the
    module docstring and :func:`fefco_0427.generate` for the parameters)."""
    return _m._build(length, width, height, board_thickness,
                     length_allowance=length_allowance, width_allowance=width_allowance,
                     height_allowance=height_allowance, ear_length=ear_length,
                     ear_lead_in_width=ear_lead_in_width,
                     ear_lead_in_depth=ear_lead_in_depth,
                     lid_flap_length=lid_flap_length, lid_flap_taper=lid_flap_taper,
                     lid_flap_shape=lid_flap_shape,
                     lid_flap_corner_radius=lid_flap_corner_radius,
                     tuck_length=tuck_length, tuck_corner_radius=tuck_corner_radius,
                     tuck_ears=tuck_ears, tuck_corners=tuck_corners,
                     tuck_corner_inset=tuck_corner_inset, tuck_ear_length=tuck_ear_length,
                     tuck_ear_radius=tuck_ear_radius, lock_tabs=lock_tabs,
                     lock_tab_width=lock_tab_width, lock_tab_count=lock_tab_count,
                     lid_wall_ear_length=lid_wall_ear_length,
                     arc_segments=arc_segments, _variant="0427.1")


def _params():
    out = []
    for p in _m.SCHEMA.params:
        if p.name in _DROP:
            continue
        if p.name == "length_allowance":
            p = type(p)(**{**p.__dict__, "auto": "7T (double end walls with two ear "
                                                 "layers, 3.5T per end)"})
        if p.name == "ear_lead_in_width":
            p = type(p)(**{**p.__dict__, "auto": "0.2 x height"})
        if p.name == "ear_lead_in_depth":
            p = type(p)(**{**p.__dict__, "auto": "0.25 x ear length"})
        if p.name == "lid_flap_shape":
            p = type(p)(**{**p.__dict__,
                           "tooltip": "rounded: about H deep with rounded corners, as "
                                      "drawn; tapered: half the height deep, as 0427's "
                                      "11th edition drawing; auto: rounded"})
        if p.name == "lock_tab_count":
            p = type(p)(**{**p.__dict__, "default": 2, "auto": ""})
        out.append(p)
        if p.name == "ear_length":
            out.append(Param("lid_wall_ear_length", "Lid piece ear length",
                             tooltip="How far the ears of the lid piece's rear wall "
                                     "reach into the end walls",
                             auto="min(0.35 x (B + T), ear length)", unconfirmed=True))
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
