"""ECMA A10.10.03.03 (ECMA code p. 20): seal end carton, full overlapping
flaps glued at both ends, last closing flap on panel 3."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, fold, get_style

SIZES = [(60, 30, 120, 0.5), (80, 40, 150, 0.6), (100, 30, 200, 0.5), (50, 45, 80, 0.4)]


@pytest.mark.parametrize("A,B,H,T", SIZES)
def test_closes_with_three_layers(A, B, H, T):
    g = get_style("A10.10.03.03")
    rep = fold.check(g(A, B, H, T, dimensions="inside"))
    assert fold.is_ok(rep), fold.format_report(rep)
    assert rep["inside"] == approx({"x": A, "y": H, "z": B})
    # crease mode: one caliper less across, three less in height
    rep = fold.check(g(A, B, H, T))
    assert fold.is_ok(rep)
    assert rep["inside"] == approx({"x": A - T, "y": H - 3 * T, "z": B - T})
    bad = [i for i in rep["interferences"] if "glue_flap" not in i[:2]]
    assert not bad  # only the glue flap ends under panel 4's dust flaps


def test_layout_and_layers():
    A, B, H, T = 60.0, 30.0, 120.0, 0.5
    p = get_style("A10.10.03.03")(A, B, H, T)
    assert p.metadata["viewed_from"] == "outside" and p.metadata["erection"] == "A"
    for end in ("top", "bottom"):
        o, i = p.panel(f"panel_3_{end}"), p.panel(f"panel_1_{end}")
        d2, d4 = p.panel(f"panel_2_{end}"), p.panel(f"panel_4_{end}")
        assert (o.width, o.height) == approx((A, B))
        assert (i.width, i.height) == approx((A - 3 * T, B - T))
        assert d2.height == approx(min(B, (A - T) / 2)) and d2.width == approx(B - 2 * T)
        assert [q.metadata["fold_layer"] for q in (d2, d4, i, o)] == [-1, -1, 0, 1]
    creases = p.edges_of(LineType.CREASE)
    assert all(e.fold.value == "mountain" for e in creases)
    assert len(p.cut_loops()) == 1
    f = fold.fold(p, 1.0)
    # the last closing flap lies outside panel 1's flap, which lies outside the dust flaps
    z = {n: f.panels[n].interval((0.0, 1.0, 0.0)) for n in
         ("panel_2_top", "panel_1_top", "panel_3_top")}
    assert z["panel_2_top"][1] == approx(z["panel_1_top"][0])
    assert z["panel_1_top"][1] == approx(z["panel_3_top"][0])


@pytest.mark.parametrize("panel,layer", [("panel_3_top", 0.0), ("panel_2_bottom", 0.0),
                                         ("panel_1_top", -1.0)])
def test_negative_controls(panel, layer):
    p = get_style("A10.10.03.03")(60, 30, 120, 0.5)
    p.panel(panel).metadata["fold_layer"] = layer
    assert not fold.is_ok(fold.check(p))


def test_errors():
    g = get_style("A10.10.03.03")
    with pytest.raises(ValueError):
        g(60, 30, 120, 0.5, inner_flap_depth=30)  # would hit panel 3
    with pytest.raises(ValueError):
        g(60, 30, 120, 0.5, dust_flap_depth=30)  # dust flaps would meet
