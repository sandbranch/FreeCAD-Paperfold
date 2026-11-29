"""12th edition details: ear lead-ins on 0421 / 0427 / 0427.1 (p. 51 and
p. 53) and rounded B flap corners on 0711 (p. 92), read from the pages'
vector paths."""

import math

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, fold, get_style
from freecad.paperfold.core.pattern import loop_area, polygon_area


def _ear_area(El, T, Hw, wl, ld, s1, lead):
    # ear from T (base side) to Hw - 2T (top side), El long; minus the lead-in
    full = El * (Hw - 3 * T)
    if not lead:
        return full
    # step from T to s1 over the last ld, then a slant from s1 to wl
    return full - ld * (s1 - T) - ld * (wl - s1) / 2


@pytest.mark.parametrize("style,wf,df", [("0427", 0.2, 0.25), ("0421", 0.15, 0.33),
                                         ("0427.1", 0.2, 0.25)])
@pytest.mark.parametrize("L,B,H,T", [(300, 200, 100, 3), (200, 150, 60, 3), (400, 300, 120, 4)])
def test_ear_lead_in_as_drawn(style, wf, df, L, B, H, T):
    p = get_style(style)(L, B, H, T)
    prm = p.metadata["params"]
    Hp = H + T
    El = prm["ear_length"]
    assert prm["ear_lead_in_width"] == approx(wf * Hp)
    assert prm["ear_lead_in_depth"] == approx(df * El)
    wl, ld = wf * Hp, df * El
    s1 = max(T, min(0.1 * Hp, wl))
    for wall, Hw in (("front", Hp), ("rear", Hp - T if style == "0427.1" else Hp)):
        ear = p.panel(f"ear_{wall}_end_1")
        assert polygon_area(ear.polygon) == approx(_ear_area(El, T, Hw, wl, ld, s1, True))
        # the tip edge ends wl from the base crease
        xb = p.panel("base").bbox[0 if wall == "front" else 2]
        tip_y = min(y for _, y in ear.polygon)
        tip = [x for x, y in ear.polygon if abs(y - tip_y) < 1e-9]
        near = min(tip, key=lambda x: abs(x - xb))
        assert abs(near - xb) == approx(wl)
    if style == "0427.1":  # the lid piece's ears stay plain, as drawn
        assert len(p.panel("ear_lid_wall_end_1").polygon) == 4
    rep = fold.check(p)
    assert fold.is_ok(rep), fold.format_report(rep)


def test_ear_lead_in_off():
    g = get_style("0427")
    old = g(300, 200, 100, 3, edition="2007")
    assert old.metadata["params"]["ear_lead_in_width"] == 0
    assert len(old.panel("ear_front_end_1").polygon) == 4
    plain = g(300, 200, 100, 3, ear_lead_in_width=3)  # T or less: no lead-in
    assert len(plain.panel("ear_front_end_1").polygon) == 4
    with pytest.raises(ValueError):
        g(300, 200, 100, 3, ear_lead_in_width=99)  # past the ear's top side
    with pytest.raises(ValueError):
        g(300, 200, 100, 3, ear_lead_in_depth=200)


def _arcs(p):
    """Cut arcs of the bottom closure (below the bottom crease, y < 0)."""
    return [e for e in p.edges_of(LineType.CUT) if e.center is not None and e.center[1] < 0]


@pytest.mark.parametrize("dims", [(300, 200, 150, 4), (400, 300, 250, 5), (250, 240, 100, 4)])
def test_0711_b_flap_corners_rounded(dims):
    p = get_style("0711")(*dims)
    cl = p.metadata["crash_lock"]
    DB, e, c = cl["crash_b_depth"], cl["crash_b_flap_taper"], cl["crash_corner_clearance"]
    r = cl["crash_b_corner_radius"]
    assert r == approx(0.066 * DB)
    arcs = _arcs(p)
    assert len(arcs) == 4 and all(a.radius == approx(r) for a in arcs)
    # each arc is tangent to the free edge: its centre is r above the edge
    y_free = -DB
    for a in arcs:
        assert a.center[1] - y_free == approx(r)
    # the outline loses exactly the fillet areas r^2 (tan(t/2) - t/2) per corner
    sharp = get_style("0711")(*dims, crash_b_corner_radius=0)
    t_slant = math.radians(45)
    t_taper = math.pi / 2 - math.atan2(e, DB)
    lost = 2 * r * r * sum(math.tan(t / 2) - t / 2 for t in (t_slant, t_taper))
    (out,) = [lp for lp in p.cut_loop_edges() if len(lp) > 8]
    (out0,) = [lp for lp in sharp.cut_loop_edges() if len(lp) > 8]
    assert abs(loop_area(out0)) - abs(loop_area(out)) == approx(lost)
    assert fold.is_ok(fold.check(p))
    assert sum(q.area for q in p.panels) == approx(p.blank_area(), rel=1e-6)


def test_0711_b_corners_2007_and_ecma():
    assert not _arcs(get_style("0711")(300, 200, 150, 4, edition="2007"))
    a60 = get_style("A60.20.00.03")
    assert not _arcs(a60(60, 30, 120, 0.5))
    # ECMA's flaps are mirrored (corner on the right): arcs still bulge the
    # right way, so the outline area drops by the fillet areas
    p = a60(60, 30, 120, 0.5, crash_b_corner_radius=1.0)
    q = a60(60, 30, 120, 0.5)
    assert len(_arcs(p)) == 4
    assert p.blank_area() < q.blank_area()
    assert q.blank_area() - p.blank_area() < 4 * 1.0 ** 2
    assert fold.is_ok(fold.check(p))
    with pytest.raises(ValueError):
        get_style("0711")(300, 200, 150, 4, crash_b_corner_radius=200)
