"""ECMA A55.20.01.03 (ECMA code p. 27): snap lock ("1-2-3") bottom, tuck
top on panel 3; the bottom is FEFCO 0215 / 0216's ``_snaplock`` with
panel 3 notched and panel 1's tongue closing last."""

import pytest
from pytest import approx

from freecad.paperfold.core import fold, get_style

SIZES = [(60, 30, 120, 0.5), (80, 40, 150, 0.6), (100, 30, 200, 0.5), (50, 45, 80, 0.4)]


@pytest.mark.parametrize("A,B,H,T", SIZES)
def test_closes(A, B, H, T):
    p = get_style("A55.20.01.03")(A, B, H, T)
    rep = fold.check(p)
    assert fold.is_ok(rep), fold.format_report(rep)
    assert rep["inside"]["x"] == approx(A - T) and rep["inside"]["z"] == approx(B - T)
    (tuck,) = rep["tucks"]
    assert tuck["side"] == "inside"


def test_bottom_as_drawn():
    A, B, H, T = 60.0, 30.0, 120.0, 0.5
    p = get_style("A55.20.01.03")(A, B, H, T)
    sl = p.metadata["snap_lock"]
    t, DL = sl["snap_tongue_length"], sl["snap_l_depth"]
    assert t == approx(0.3 * B) and DL == approx(B / 2 + t)
    assert sl["snap_tongue_width"] == approx(0.5 * (A - 2 * T))
    roles = {q.name: q.metadata.get("role") for q in p.panels if q.name.endswith("_bottom")}
    assert roles == {"panel_1_bottom": "snap_l2", "panel_2_bottom": "snap_w",
                     "panel_3_bottom": "snap_l1", "panel_4_bottom": "snap_w"}
    assert p.metadata["viewed_from"] == "outside"
    assert p.panel("lid_top").metadata["parent"] == "panel_3"
    f = fold.fold(p, 1.0)
    # the tongue (panel 1, inner layer) lies inside panel 3's flap, the B
    # flaps outside both; in plan its shoulders sit on the notch bottom
    y = {n: f.panels[n].interval((0.0, 1.0, 0.0)) for n in roles}
    # (the carton's inside is towards +y from the bottom)
    assert y["panel_1_bottom"][0] == approx(y["panel_3_bottom"][1])
    assert y["panel_3_bottom"][0] == approx(y["panel_2_bottom"][1])
    tip = B - DL  # panel 1's free edge, measured from panel 3's wall
    assert DL - t - tip == approx(t)  # tongue reaches one tongue length under panel 3


@pytest.mark.parametrize("panel,layer", [("panel_1_bottom", 0.0), ("panel_2_bottom", 0.0),
                                         ("panel_3_bottom", 1.0)])
def test_negative_controls(panel, layer):
    p = get_style("A55.20.01.03")(60, 30, 120, 0.5)
    p.panel(panel).metadata["fold_layer"] = layer
    assert not fold.is_ok(fold.check(p))
