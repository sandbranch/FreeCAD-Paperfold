"""ECMA A20.20.01.01: straight tuck end folding carton (former code A2320).

Confirmed in the ECMA Code of Folding Carton Design Styles (rev. Sept 2009,
"ECMA Codes EN 2022"): group A, tuck in flap closures (20) at both ends,
and the 3rd and 4th digit pairs 01 and 01, so the bottom and the top tuck
flaps are both on panel 1, the panel next to the glue seam (coding p. 17,
layout p. 24; former code A2320 in the conversion table). Both lids then
close the same way and both tucks slide down panel 3, which is what makes
it a straight tuck. The p. 24 drawing shows the dust flaps' slanted edges
facing panel 3 at both ends; that is followed here. Everything else (A x B
x H crease centre to crease centre, drawn printed side up) is as for the
reverse tuck end.

The geometry is the reverse tuck end's generator with the bottom closure
moved to panel 1 (``ecma_a20_20_03_01._build(straight=True)``): the same
first-principles clearances (dust flap relief T and 2T on the tuck side,
tuck seam side 2T) and the same unconfirmed parameters (tuck length and
corner radius, dust flap length and taper, glue flap width and taper,
joint gap); see that module and the README.
"""

from __future__ import annotations

from dataclasses import replace

from . import ecma_a20_20_03_01 as _rte

STYLE = _rte.STRAIGHT_STYLE
NAME = _rte.STRAIGHT_NAME
FORMER_CODE = _rte.STRAIGHT_FORMER_CODE

generate = _rte.generate_straight

SCHEMA = replace(_rte.SCHEMA, code=STYLE, name=NAME)
