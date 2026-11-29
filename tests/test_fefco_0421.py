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
    assert g(200, 150, 60, 3, lock_tab_count=1).to_dict()["edges"] == one.to_dict()["edges"]
    two = g(200, 150, 60, 3)  # the 12th edition (default): two per end
    assert len(two.cut_loop_edges()) == 5 and fold.is_ok(fold.check(two))
    other = g(200, 150, 60, 3, edition="2007", lock_tab_count=2)
    assert two.to_dict()["edges"] == other.to_dict()["edges"]
    with pytest.raises(ValueError):
        g(200, 150, 60, 3, edition="2016")
    with pytest.raises(ValueError):
        g(200, 150, 60, 3, lock_tab_count=3)
    with pytest.raises(ValueError):
        g(200, 150, 60, 3, lock_tab_count=2, lock_tab_width=72)  # past the walls
