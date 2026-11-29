"""FEFCO 0215 and 0216 snap-lock bottoms (FEFCO Code 12th edition,
pp. 22 to 23) and their fold check."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, get_style
from freecad.paperfold.core.fold import check, split_interferences
from freecad.paperfold.core.styles import _snaplock

L, W, H, T = 300.0, 225.0, 150.0, 4.0
DIMS = [(300, 225, 150, 4), (400, 250, 100, 3), (250, 240, 120, 5), (200, 120, 200, 3)]
# W <= L: with W > L the 0201 top flaps (1/2 W) of 0216 would overlap, as in 0201


def bad_pairs(p):
    bad, _ = split_interferences(check(p))
    return {frozenset(r[:2]) for r in bad}


@pytest.mark.parametrize("code", ["0215", "0216"])
def test_bottom_as_drawn(code):
    p = get_style(code)(L, W, H, T)
    Wp, Lp = W + T, L + T
    s = p.metadata["slot_width"]
    sl = p.metadata["snap_lock"]
    t, tw, g, DL = (sl[k] for k in ("snap_tongue_length", "snap_tongue_width",
                                    "snap_notch_clearance", "snap_l_depth"))
    assert DL == approx(Wp / 2 + t) and t == approx(0.125 * Wp)
    assert DL / Wp == approx(0.63, abs=0.01)  # 142 of 225 on the drawing
    l1, l2 = p.panel("length_1_bottom"), p.panel("length_2_bottom")
    # L1: full depth, notch t deep and tw + 2g wide in the middle
    assert l1.bbox[1] == approx(-DL) and len(l1.polygon) == 8
    xs = sorted({round(x, 6) for x, y in l1.polygon if y > -DL + 1e-9 and y < 0})
    x0, x1 = p.panel("length_1").bbox[0], p.panel("length_1").bbox[2]
    notch = [x for x, y in l1.polygon if abs(y + DL - t) < 1e-9]
    assert max(notch) - min(notch) == approx(tw + 2 * g)
    assert (max(notch) + min(notch)) / 2 == approx((x0 + x1) / 2)
    assert xs  # the notch sides
    # L2: tapering from the full width at the crease to a tongue tw wide
    tip = [x for x, y in l2.polygon if abs(y + DL) < 1e-9]
    assert max(tip) - min(tip) == approx(tw)
    assert l2.width == approx(p.panel("length_2").width - s)
    # W flaps: full depth on the half towards L2
    w1, w2 = p.panel("width_1_bottom"), p.panel("width_2_bottom")
    deep1 = [x for x, y in w1.polygon if abs(y - w1.bbox[1]) < 1e-9]
    deep2 = [x for x, y in w2.polygon if abs(y - w2.bbox[1]) < 1e-9]
    assert max(deep1) == approx(w1.bbox[2])  # W1: right side, next to L2
    assert min(deep2) == approx(w2.bbox[0])  # W2: left side, next to L2
    assert all(e.fold.value == "valley" for e in p.edges_of(LineType.CREASE))
    assert len(p.cut_loops()) == 1
    # panel polygons sample the tuck's corner arcs (0215), the blank is exact
    assert sum(q.area for q in p.panels) == approx(p.blank_area(), abs=2.0)
    assert p.metadata["erection"] == "M"


@pytest.mark.parametrize("code", ["0215", "0216"])
def test_lock_engages(code):
    p = get_style(code)(L, W, H, T)
    rep = _snaplock.lock_report(p)
    sl = p.metadata["snap_lock"]
    assert rep["shoulder_to_notch"] == approx(0.0)  # shoulders on the notch bottom
    assert rep["engaged_depth"] == approx(sl["snap_tongue_length"])
    assert rep["engaged_area"] == approx(sl["snap_tongue_length"] * sl["snap_tongue_width"])
    assert rep["neck_clearance"] == approx(T)


@pytest.mark.parametrize("code", ["0215", "0216"])
@pytest.mark.parametrize("dims", DIMS)
def test_closes_to_inside_dimensions(code, dims):
    rep = check(get_style(code)(*dims))
    assert rep["ok"], rep
    l, w, h, t = dims
    assert sorted(rep["inside"].values()) == approx(sorted((l, w, h)))


def test_0215_tuck_lands_against_the_wall():
    rep = check(get_style("0215")(L, W, H, T))
    (tk,) = rep["tucks"]
    assert tk["wall"] == "length_2" and tk["side"] == "inside"
    assert tk["wall_clearance"] == approx(0.0, abs=1e-6)
    assert all(v == approx(T / 2) for v in tk["dust"].values())


def test_negative_controls():
    # the second L flap on the first's layer runs into it at the lock
    p = get_style("0216")(L, W, H, T)
    p.panel("length_2_bottom").metadata["fold_layer"] = 0.0
    assert frozenset(("length_1_bottom", "length_2_bottom")) in bad_pairs(p)
    # W flaps not under the L flaps
    p = get_style("0216")(L, W, H, T)
    p.panel("width_1_bottom").metadata["fold_layer"] = 0.0
    assert frozenset(("length_1_bottom", "width_1_bottom")) in bad_pairs(p)
    # a lid one caliper deeper pushes the tuck into the wall
    p = get_style("0215")(L, W, H, T, lid_depth=W + T)
    assert frozenset(("length_2", "length_1_top_tuck")) in bad_pairs(p)


def test_rejects_bad_input():
    g = get_style("0216")
    with pytest.raises(ValueError):  # no overlap: the tongue cannot reach under L1
        g(L, W, H, T, snap_l_depth=W / 2)
    with pytest.raises(ValueError):
        g(L, W, H, T, snap_l_depth=W)
    with pytest.raises(ValueError):
        g(L, W, H, T, snap_tongue_width=L)
    with pytest.raises(ValueError):  # the W flaps would meet
        g(L, W, H, T, snap_w_depth=L / 2)
    with pytest.raises(ValueError):
        get_style("0215")(L, W, H, T, dust_flap_length=L / 2)


def test_0215_tuck_corners_round_as_drawn():
    import math
    rnd = get_style("0215")(L, W, H, T)
    cut = get_style("0215")(L, W, H, T, tuck_corners="cut")
    tl = rnd.metadata["lid"]["tuck_length"]
    k = rnd.metadata["lid"]["tuck_corner"]
    assert k == approx(0.25 * tl) and cut.metadata["lid"]["tuck_corner"] == approx(0.3 * tl)
    arcs = [e for e in rnd.edges if e.is_arc]
    assert len(arcs) == 2 and not any(e.is_arc for e in cut.edges)
    for e in arcs:
        assert e.radius == approx(k)
        assert abs(math.degrees(e.sweep)) == approx(90.0)
    assert len(rnd.cut_loops()) == 1
    # same corner size: a quarter circle removes (1 - pi/4) k^2 per corner,
    # a 45 degree cut k^2 / 2
    same = get_style("0215")(L, W, H, T, tuck_corners="cut", tuck_corner=k)
    assert rnd.blank_area() - same.blank_area() == approx(2 * (0.5 - (1 - math.pi / 4)) * k * k)
    assert check(rnd)["ok"]
    with pytest.raises(ValueError):
        get_style("0215")(L, W, H, T, tuck_corners="square")
