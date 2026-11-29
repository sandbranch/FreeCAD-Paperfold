"""FEFCO 0409: wrap-around blank with front panel end flaps.

FEFCO Code 12th edition (2022), p. 47 (the default): as below, erection
M/A, lid and front flap end creases 2T outside the base's (see ``_wrap``).

Confirmed in the FEFCO code (11th ed., 2007, p. 41, layout 0409,
erection M): one piece, drawn from the inside; across the blank a front
panel, base B, rear wall H, lid B and the lid's front flap, each with
end flaps H wide along L. 0409 also carries end flaps on the front
panel, which fold inside the end walls like the rear wall's; the two
share the end, so their default reach is capped at (B - 2T)/2 each.
Dimensions inside L x B x H (p. 5).

The geometry, layer stack and defaults are in ``_wrap`` (first
principles: inner end flaps one caliper inside the end walls, front flap
glued outside the front panel; unconfirmed: the flap reaches and the
front flap length).
"""

from __future__ import annotations

from .. import grain as _grain

from ..params import Dimension, StyleSchema
from ..pattern import FlatPattern
from . import _wrap

STYLE = "FEFCO 0409"
NAME = "Wrap-around blank with front panel end flaps"


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    front_height: float | None = None,
    front_flap_length: float | None = None,
    inner_flap_length: float | None = None,
    lid_flap_length: float | None = None,
    front_end_flap_length: float | None = None,
    flap_clearance: float | None = None,
    lid_end_offset: float | None = None,
    edition: str = "2022",
) -> FlatPattern:
    """Flat blank of a FEFCO 0409 from inside L x B x H (see ``_wrap``)."""
    return _wrap.build(
        STYLE, NAME, "0409", float(length), float(width), float(height),
        float(board_thickness), length_allowance=length_allowance,
        width_allowance=width_allowance, height_allowance=height_allowance,
        front_height=front_height, front_flap_length=front_flap_length,
        inner_flap_length=inner_flap_length, lid_flap_length=lid_flap_length,
        front_end_flap_length=front_end_flap_length, flap_clearance=flap_clearance,
        lid_end_offset=lid_end_offset, edition=edition)


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="FEFCO",
    length=Dimension("Length L (inside)", "Inside length, along the creases"),
    width=Dimension("Width W (inside)", "Inside depth, front to rear"),
    height=Dimension("Height H (inside)", "Inside height, base to lid"),
    params=_wrap.PARAMS,
)


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
