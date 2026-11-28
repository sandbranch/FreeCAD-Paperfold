"""Crash-lock bottoms: FEFCO 0711 (p. 61) and ECMA A60.20.00.03 (p. 29)."""

import math

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, get_style
from freecad.paperfold.core.fold import check, fold, split_interferences

L, B, H, T = 300.0, 200.0, 150.0, 4.0


@pytest.fixture
def case():
    return get_style("0711")(L, B, H, T)


def diagonals(p):
    return [e for e in p.edges_of(LineType.CREASE) if e.angle == 0.0]


def test_0711_layout(case):
    names = [p.name for p in case.panels]
    walls = [p.name for p in case.panels if p.kind.value == "panel"]
    assert walls == ["width_1", "length_1", "width_2", "length_2"]  # B, L, B, L
    assert case.metadata["viewed_from"] == "inside"
    # top flaps as 0201, bottom: glue areas on the L flaps only
    assert {"width_1_top", "length_1_top", "length_1_bottom_glue",
            "length_2_bottom_glue"} <= set(names)
    assert "width_1_bottom_glue" not in names
    assert len(case.cut_loops()) == 1
    assert sum(p.area for p in case.panels) == approx(case.blank_area())


def test_0711_diagonals_run_through_the_wall_corner(case):
    ds = diagonals(case)
    assert len(ds) == 2
    for e, panel in zip(ds, ("length_1", "length_2")):
        x0, y0, _, _ = case.panel(panel).bbox  # left corner of the L panel
        (ax, ay), (bx, by) = e.start, e.end
        assert abs(bx - ax) == approx(abs(by - ay))  # 45 degrees
        # on the line through the corner (x0, y0), below the crease
        assert (ax - x0) == approx(y0 - ay) and (bx - x0) == approx(y0 - by)
        # flat when erected, outward (CO) in the knocked-down tube
        assert e.fold.value == "mountain" and e.fefco_code() == "CO"
    others = [e for e in case.edges_of(LineType.CREASE) if e.angle != 0.0]
    assert all(e.fold.value == "valley" for e in others)


@pytest.mark.parametrize("dims", [(300, 200, 150, 4), (400, 300, 250, 5),
                                  (600, 200, 200, 3), (250, 240, 100, 4)])
def test_0711_closes(dims):
    rep = check(get_style("0711")(*dims))
    assert rep["ok"], rep
    l, b, h, t = dims
    # base panel width_1 lies flat: x across B, y up the height, z along L
    assert rep["inside"] == approx({"x": b, "y": h, "z": l})
    bad, ok = split_interferences(rep)
    assert bad == []
    assert any("crash lock" in why for *_, why in ok)


def test_0711_layers(case):
    f = fold(case, 1.0)
    # the base panel is width_1; the bottom is the plane normal to y at 0
    n = (0.0, 1.0, 0.0)
    lo_b, hi_b = f["width_1_bottom"].interval(n)
    lo_l, hi_l = f["length_1_bottom"].interval(n)
    assert hi_l == approx(lo_b)  # L flap right under the B flap
    assert f["length_1_bottom_glue"].interval(n) == approx((lo_l, hi_l))  # flat
    assert hi_b == approx(T) and lo_l == approx(-T)  # two layers, 2T


def test_0711_negative_control():
    """B flaps on the L flaps' layer run into the glue areas."""
    p = get_style("0711")(L, B, H, T)
    p.panel("width_1_bottom").metadata["fold_layer"] = 0.5
    bad, _ = split_interferences(check(p))
    assert frozenset(("width_1_bottom", "length_1_bottom_glue")) in {
        frozenset(r[:2]) for r in bad}


def test_0711_rejects_bad_input():
    with pytest.raises(ValueError):
        get_style("0711")(L, B, H, T, crash_l_depth=B / 3)  # cannot meet
    with pytest.raises(ValueError):
        get_style("0711")(L, B, H, T, crash_lock_offset=L)


@pytest.fixture
def carton():
    return get_style("A60.20.00.03")(60, 30, 120, 0.5)


def test_a60_layout(carton):
    names = {p.name for p in carton.panels}
    assert {"lid_top", "tuck_top", "panel_2_dust_top", "panel_4_dust_top",
            "panel_1_bottom", "panel_1_bottom_glue", "panel_3_bottom_glue",
            "panel_2_bottom", "panel_4_bottom", "glue_flap"} <= names
    assert carton.panel("lid_top").metadata["parent"] == "panel_3"
    assert carton.panel("tuck_top").metadata["parent"] == "lid_top"
    assert carton.metadata["viewed_from"] == "outside"
    assert len(carton.cut_loops()) == 1
    # diagonals at the A panels' right-hand corners (outside view)
    for e, panel in zip(diagonals(carton), ("panel_1", "panel_3")):
        _, _, x1, _ = carton.panel(panel).bbox
        assert max(e.start[0], e.end[0]) < x1
        (ax, ay), (bx, by) = e.start, e.end
        assert (x1 - ax) == approx(-ay) and (x1 - bx) == approx(-by)
        assert e.fold.value == "valley"  # outward, seen from the outside
    arcs = [e for e in carton.edges if e.is_arc]
    assert len(arcs) == 2 and all(e.center[1] > 120 for e in arcs)


@pytest.mark.parametrize("dims", [(60, 30, 120, 0.5), (80, 50, 150, 0.6),
                                  (100, 40, 60, 0.4)])
def test_a60_closes(dims):
    rep = check(get_style("A60.20.00.03")(*dims))
    assert rep["ok"], rep
    (tk,) = rep["tucks"]
    assert tk["tuck"] == "tuck_top" and tk["wall"] == "panel_1" and tk["side"] == "inside"
    a, b, h, t = dims
    assert rep["inside"]["x"] == approx(a - t) and rep["inside"]["z"] == approx(b - t)
    assert not math.isnan(rep["inside"]["y"])
