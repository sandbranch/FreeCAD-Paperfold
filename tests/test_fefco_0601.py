"""FEFCO 0601 rigid box (12th edition drawing): body flaps outside the end
pieces, ledges folded in under the lid."""

import pytest
from pytest import approx

from freecad.paperfold.core import fold, get_style

SIZES = [(300, 200, 150, 3), (400, 250, 120, 4), (200, 200, 200, 2), (150, 100, 60, 1.5)]


@pytest.mark.parametrize("L,W,H,T", SIZES)
def test_0601_folds_clean(L, W, H, T):
    p = get_style("0601")(L, W, H, T)
    assert set(p.metadata["pieces"]) == {"body", "end_1", "end_2"}
    assert len([lp for lp in p.cut_loops() if lp[0] == lp[-1]]) == 3  # three blanks
    rep = fold.check(p)
    assert fold.is_ok(rep), fold.format_report(rep)
    ins = rep["inside"]
    assert (ins["x"], ins["y"], ins["z"]) == approx((W, L, H))


def test_flaps_outside_end_pieces_and_ledges_under_lid():
    T = 3.0
    f = fold.fold(get_style("0601")(300, 200, 150, T), 1.0)
    end, flap = f["end_1"], f["base_flap_end_1"]
    n = end.normal
    c = fold._dot(fold.box_centre(f), n)
    # the end piece is nearer the box centre than the flaps over it, by T
    me, mf = sum(end.interval(n)) / 2, sum(flap.interval(n)) / 2
    assert abs(me - c) < abs(mf - c) and abs(me - mf) == approx(T)
    up = f["lid"].normal
    lid, front, ledge = (sum(f[k].interval(up)) / 2 for k in ("lid", "front_ledge", "end_1_ledge"))
    # front ledge one caliper under the lid, end ledges one more
    assert abs(lid - front) == approx(T) and abs(front - ledge) == approx(T)


def test_0601_negative_controls():
    g = get_style("0601")
    p = g(300, 200, 150, 3)
    place = p.metadata["pieces"]["end_1"]["place"]
    place[7] = 0.0  # end piece in the flaps' plane instead of inside them
    assert not fold.is_ok(fold.check(p))
    q = g(300, 200, 150, 3)
    q.panel("front_ledge").metadata["fold_layer"] = 1.0  # up into the lid
    assert not fold.is_ok(fold.check(q))
    with pytest.raises(ValueError):
        g(300, 200, 150, 3, flap_depth=120)
