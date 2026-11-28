"""ECMA B40.20.00.00 glued four-corner tray: layout per ECMA p. 41 and the
fold check closing it."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, PanelKind, get_style
from freecad.paperfold.core.fold import build_tree, check, split_interferences

A, B, H, T = 200.0, 150.0, 50.0, 0.5


@pytest.fixture
def tray():
    return get_style("B40.20.00.00")(A, B, H, T)


def test_layout_follows_ecma(tray):
    base = tray.panel("base")
    assert (base.width, base.height) == approx((B, A))  # crease to crease
    for s in ("side_1", "side_2"):
        assert (tray.panel(s).width, tray.panel(s).height) == approx((H, A))
    for e in ("end_1", "end_2"):
        assert (tray.panel(e).width, tray.panel(e).height) == approx((B - 2 * T, H))
    flaps = tray.panels_of(PanelKind.GLUE_TAB)
    assert len(flaps) == 4
    for f in flaps:  # on the side walls, the width of the wall less the clearance
        assert f.width == approx(H - T)
        assert f.height == approx(min(0.75 * H, B / 2 - T))
        assert f.metadata["attached_to"].startswith("side_")
    assert tray.metadata["viewed_from"] == "outside"
    assert tray.metadata["erection"] == "A"


def test_creases_inward_from_the_printed_side(tray):
    creases = tray.edges_of(LineType.CREASE)
    assert all(e.fold.value == "mountain" and e.angle == 90 for e in creases)
    assert tray.counts() == {"cut": 20, "crease": 8, "perforation": 0}
    assert len(tray.cut_loops()) == 1
    assert sum(p.area for p in tray.panels) == approx(tray.blank_area())


def test_stages(tray):
    assert build_tree(tray).stages == ["body", "joint", "ends"]


@pytest.mark.parametrize("dims", [(200, 150, 50, 0.5), (60, 30, 120, 0.5),
                                  (300, 200, 80, 1.0), (100, 100, 30, 0.4)])
def test_closes_and_glues(dims):
    a, b, h, t = dims
    rep = check(get_style("B40.20.00.00")(*dims))
    assert rep["ok"] and rep["interferences"] == []
    # base: x across B, y along A; crease dims, so inside is one caliper less
    assert rep["inside"] == approx({"x": b - t, "y": a - t, "z": h - t / 2})
    # the corner flaps lie one caliper inside each end wall
    assert rep["clear"]["y"] == approx(a - 3 * t)
    assert len(rep["joints"]) == 4
    for j in rep["joints"]:
        assert j["side"] == "inside" and j["target"].startswith("end_")
        assert j["gap"] == approx(t) and j["mid_separation"] == approx(t)


def test_inside_dimensions_mode():
    rep = check(get_style("B40.20.00.00")(A, B, H, T, dimensions="inside"))
    assert rep["inside"] == approx({"x": B, "y": A, "z": H})


def test_negative_controls():
    p = get_style("B40.20.00.00")(A, B, H, T)
    p.panel("glue_flap_side_1_end_2").metadata["fold_layer"] = 0.0  # into the end wall
    bad, _ = split_interferences(check(p))
    assert frozenset(("glue_flap_side_1_end_2", "end_2")) in {frozenset(r[:2]) for r in bad}
    p = get_style("B40.20.00.00")(A, B, H, T, glue_flap_clearance=0.0)
    bad, _ = split_interferences(check(p))
    assert {frozenset(r[:2]) for r in bad} >= {
        frozenset(("glue_flap_side_1_end_1", "base"))}
    p = get_style("B40.20.00.00")(A, B, H, T, end_wall_clearance=0.0)
    bad, _ = split_interferences(check(p))
    assert frozenset(("end_1", "side_1")) in {frozenset(r[:2]) for r in bad}


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        get_style("B40.20.00.00")(A, B, H, T, glue_flap_length=B)
    with pytest.raises(ValueError):
        get_style("B40.20.00.00")(A, B, H, T, dimensions="outside")
    with pytest.raises(ValueError):
        get_style("B40.20.00.00")(A, B, H, T, grain="diagonal")
