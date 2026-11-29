"""FEFCO 0421 (12th edition drawing): 0427 without lid side flaps and tuck
ears, two locking tabs per end."""

import pytest
from pytest import approx

from freecad.paperfold.core import fold, get_style

SIZES = [(300, 200, 100, 3), (200, 150, 60, 3), (400, 300, 120, 4), (250, 120, 80, 1.5)]


@pytest.mark.parametrize("L,B,H,T", SIZES)
def test_0421_folds_clean(L, B, H, T):
    p = get_style("0421")(L, B, H, T)
    assert p.style == "FEFCO 0421"
    names = {q.name for q in p.panels}
    assert not any(n.startswith(("lid_flap", "tuck_ear")) for n in names)
    assert {"lid", "tuck", "ear_front_end_1", "end_inner_end_2"} <= names
    rep = fold.check(p)
    assert fold.is_ok(rep), fold.format_report(rep)
    assert rep["inside"]["x"] == approx(B) and rep["inside"]["y"] == approx(L)
    assert rep["inside"]["z"] == approx(H)


@pytest.mark.parametrize("L,B,H,T", SIZES)
def test_two_tabs_through_two_slots(L, B, H, T):
    p = get_style("0421")(L, B, H, T)
    loops = p.cut_loop_edges()
    assert len(loops) == 5  # outline + two slots at each end
    from freecad.paperfold.core.pattern import loop_area

    loops = sorted(loops, key=lambda lp: abs(loop_area(lp)))[:4]
    slots = sorted((min(e.start[0] for e in lp), max(e.start[0] for e in lp))
                   for lp in loops)
    wt = min(0.2 * (B + T), 30.0)
    Bp, Hp = B + T, H + T
    centres = [Hp + Bp / 4, Hp + 3 * Bp / 4]
    for (a, b), c in zip(slots[0::2], centres):
        assert (a + b) / 2 == approx(c) and b - a == approx(wt + T)
    # each tab on the inner end panel sits in a slot with T/2 either side
    inner = p.panel("end_inner_end_1").polygon
    tab_x = sorted({round(x, 6) for x, y in inner} - {round(min(x for x, _ in inner), 6),
                                                     round(max(x for x, _ in inner), 6)})
    assert len(tab_x) == 4
    for k, c in enumerate(centres):
        assert tab_x[2 * k] == approx(c - wt / 2) and tab_x[2 * k + 1] == approx(c + wt / 2)


def test_0421_negative_control_ear_layer():
    p = get_style("0421")(300, 200, 100, 3)
    p.panel("ear_front_end_1").metadata["fold_layer"] = 0.0
    assert not fold.is_ok(fold.check(p))


def test_0427_editions_and_tab_count():
    g = get_style("0427")
    one = g(200, 150, 60, 3, edition="2007")  # the 11th edition: one tab per end
    assert len(one.cut_loop_edges()) == 3 and one.metadata["params"]["lock_tab_count"] == 1
    assert g(200, 150, 60, 3, lock_tab_count=1, ear_lead_in_width=0,
             lid_flap_shape="tapered").to_dict()["edges"] == one.to_dict()["edges"]
    two = g(200, 150, 60, 3)  # the 12th edition (default): two per end
    assert len(two.cut_loop_edges()) == 5 and fold.is_ok(fold.check(two))
    other = g(200, 150, 60, 3, edition="2007", lock_tab_count=2, ear_lead_in_width=0.2 * 63,
              lid_flap_shape="rounded")
    assert two.to_dict()["edges"] == other.to_dict()["edges"]
    with pytest.raises(ValueError):
        g(200, 150, 60, 3, edition="2016")
    with pytest.raises(ValueError):
        g(200, 150, 60, 3, lock_tab_count=3)
    with pytest.raises(ValueError):
        g(200, 150, 60, 3, lock_tab_count=2, lock_tab_width=72)  # past the walls


def test_tuck_cut_corners_as_drawn():
    """12th edition p. 51 at 660 dpi: the tuck is about half the wall deep,
    its sides slant in from the hinge ends (about 16 degrees) and round
    into the free edge, which starts about half the tuck depth in."""
    import math

    L, B, H, T = 300.0, 200.0, 100.0, 3.0
    p = get_style("0421")(L, B, H, T)
    prm = p.metadata["params"]
    Tl, r, inset = prm["tuck_length"], prm["tuck_corner_radius"], prm["tuck_corner_inset"]
    assert prm["tuck_corners"] == "cut"
    assert Tl == pytest.approx(0.5 * (H + T)) and inset == pytest.approx(0.5 * Tl)
    assert r == pytest.approx(0.27 * Tl)
    tuck = p.panel("tuck")
    x0 = tuck.bbox[0]
    y0, y1 = tuck.bbox[1], tuck.bbox[3]
    arcs = [e for e in p.edges if e.is_arc and e.start[0] > x0 - 1e-9]
    assert len(arcs) == 2 and all(abs(math.dist(e.start, e.center) - r) < 1e-9 for e in arcs)
    # the free edge starts `inset` in from each end of the hinge
    free = [e for e in p.edges if not e.is_arc and abs(e.start[0] - (x0 + Tl)) < 1e-9
            and abs(e.end[0] - (x0 + Tl)) < 1e-9]
    (fe,) = free
    assert sorted((fe.start[1], fe.end[1])) == pytest.approx([y0 + inset, y1 - inset])
    # the slant leaves the hinge end at about 16 degrees and meets the arc
    # tangentially (it is perpendicular to the arc's radius there)
    (sl,) = [e for e in p.edges if e.line_type.value == "cut" and not e.is_arc
             and (x0, y0) in (e.start, e.end) and max(e.start[0], e.end[0]) > x0 + 1e-9]
    a, b = (sl.start, sl.end) if sl.start == (x0, y0) else (sl.end, sl.start)
    ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    assert 12 < ang < 20, ang
    (arc0,) = [e for e in arcs if min(e.start[1], e.end[1]) < (y0 + y1) / 2]
    rad = (b[0] - arc0.center[0], b[1] - arc0.center[1])
    assert abs(rad[0] * (b[0] - a[0]) + rad[1] * (b[1] - a[1])) < 1e-6
    assert sum(q.area for q in p.panels) == pytest.approx(p.blank_area(), rel=1e-4)
    rep = fold.check(p)
    assert fold.is_ok(rep)
    # the earlier rounded tuck stays available
    old = get_style("0421")(L, B, H, T, tuck_corners="round")
    assert old.metadata["params"]["tuck_length"] == pytest.approx(H + T - 2 * T)
    assert fold.is_ok(fold.check(old))
    with pytest.raises(ValueError):
        get_style("0421")(L, B, H, T, tuck_corner_inset=0.1)


@pytest.mark.parametrize("dims", [(300, 200, 100, 3), (400, 250, 60, 4), (200, 150, 150, 2)])
def test_cut_tuck_closes(dims):
    assert fold.is_ok(fold.check(get_style("0421")(*dims)))
