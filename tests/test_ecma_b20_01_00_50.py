"""ECMA B20.01.00.50 (ECMA code p. 39): tray with nib-locked fold-over
ends and a tuck-in lid hinged on the rear wall."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, fold, get_style
from freecad.paperfold.core.pattern import loop_area, rect

SIZES = [(200, 150, 50, 0.5), (120, 80, 40, 0.5), (300, 200, 60, 1.0), (100, 100, 30, 0.4),
         (250, 60, 80, 0.6)]


def gen(*a, **k):
    return get_style("B20.01.00.50")(*a, **k)


@pytest.mark.parametrize("A,B,H,T", SIZES)
def test_closes(A, B, H, T):
    rep = fold.check(gen(A, B, H, T, dimensions="inside"))
    assert fold.is_ok(rep), fold.format_report(rep)
    assert rep["inside"] == approx({"x": A, "y": B, "z": H})
    assert rep["interferences"] == []
    p = gen(A, B, H, T)
    rep = fold.check(p)
    assert fold.is_ok(rep) and rep["interferences"] == []
    # crease mode: the fold-overs take 2.5T at each end, base and lid T/2 each
    assert rep["inside"] == approx({"x": A - 5 * T, "y": B - T, "z": H - T})
    (tuck,) = rep["tucks"]
    assert tuck["wall"] == "front" and tuck["side"] == "inside"
    assert tuck["wall_clearance"] == approx(0.0, abs=1e-9)


def test_layout_as_drawn():
    A, B, H, T = 200.0, 100.0, 50.0, 1.0
    p = gen(A, B, H, T)
    assert p.metadata["viewed_from"] == "outside" and p.metadata["erection"] == "M/A"
    assert all(e.fold.value == "mountain" for e in p.edges_of(LineType.CREASE))
    # one outline and four slots
    assert len(p.cut_loops()) == 5
    for end in ("end_1", "end_2"):
        w = p.panel(f"end_wall_{end}")
        assert (w.width, w.height) == approx((H - T, B - 2 * T))
        o = p.panel(f"fold_over_{end}")
        assert o.width == approx(H - 2 * T + 1.5 * T)  # with the nibs
        assert o.metadata["fold_layer"] == 2.0
        rim = [e for e in p.edges_of(LineType.CREASE) if e.panels == (f"end_wall_{end}",
                                                                      f"fold_over_{end}")]
        assert len(rim) == 1 and rim[0].angle == 180.0
        # the base crease is split by the two slots
        assert len([e for e in p.edges_of(LineType.CREASE)
                    if e.panels == ("base", f"end_wall_{end}")]) == 3
    for wall in ("front", "rear"):
        f = p.panel(f"corner_flap_{wall}_end_1")
        assert f.width == approx(min(H, B / 2 - T)) and f.metadata["fold_layer"] == -1.0
    lid, tuck = p.panel("lid"), p.panel("tuck")
    assert lid.height == approx(B - T) and lid.width == approx(A)
    assert tuck.height == approx(0.25 * H) and tuck.width == approx(A - 6 * T)
    arcs = [e for e in p.edges if e.is_arc]
    assert len(arcs) == 2 and all(e.radius == approx(0.25 * H) for e in arcs)
    # quarter circle corners: exact outline area = sum of the panels (arcs
    # sampled) within the sampling error, slots off
    loops = p.cut_loop_edges()
    outer = max(loops, key=lambda lp: abs(loop_area(lp)))
    slots = sum(abs(loop_area(lp)) for lp in loops if lp is not outer)
    assert slots == approx(4 * 3 * T * (B / 5 + T))
    assert p.blank_area() == approx(sum(q.area for q in p.panels), rel=1e-3)


def test_layers_touch_in_order():
    """End wall, corner flap, fold-over from the outside in, each touching
    the next; the nibs reach the base's outer face."""
    T = 0.5
    p = gen(200, 150, 50, T)
    f = fold.fold(p, 1.0)
    x = {n: f.panels[n].interval((1.0, 0.0, 0.0)) for n in
         ("end_wall_end_1", "corner_flap_front_end_1", "corner_flap_rear_end_1",
          "fold_over_end_1")}
    assert x["end_wall_end_1"][1] == approx(x["corner_flap_front_end_1"][0])
    assert x["corner_flap_rear_end_1"][1] == approx(x["fold_over_end_1"][0])
    base_z = f.panels["base"].interval((0.0, 0.0, 1.0))
    nib_z = max(pt[2] for pt in f.panels["fold_over_end_1"].mid_points())
    assert nib_z == approx(base_z[1])
    # the lid clears the end walls and corner flaps by T/2
    lid_z = f.panels["lid"].interval((0.0, 0.0, 1.0))
    wall_z = min(pt[2] for pt in f.panels["end_wall_end_1"].mid_points())
    assert wall_z - lid_z[1] == approx(T / 2)


@pytest.mark.parametrize("panel,layer", [("fold_over_end_1", 1.0), ("fold_over_end_2", 1.5),
                                         ("corner_flap_rear_end_2", 0.0),
                                         ("corner_flap_front_end_1", -2.0)])
def test_negative_controls_layers(panel, layer):
    p = gen(200, 150, 50, 0.5)
    p.panel(panel).metadata["fold_layer"] = layer
    assert not fold.is_ok(fold.check(p))


def test_negative_control_no_slots():
    """Without the slots the nibs run into the base."""
    p = gen(200, 150, 50, 0.5)
    base = p.panel("base")
    p.panels[p.panels.index(base)] = type(base)(base.name, base.kind, rect(0, 0, 200, 150),
                                                base.metadata)
    rep = fold.check(p)
    assert not fold.is_ok(rep)
    assert {frozenset(i[:2]) for i in rep["interferences"]} == {
        frozenset(("base", "fold_over_end_1")), frozenset(("base", "fold_over_end_2"))}


def test_errors_and_options():
    with pytest.raises(ValueError):
        gen(200, 150, 50, 0.5, corner_flap_length=80)  # past the middle
    with pytest.raises(ValueError):
        gen(200, 150, 50, 0.5, nib_width=70)  # nibs overlap
    with pytest.raises(ValueError):
        gen(200, 150, 50, 0.5, tuck_length=50)
    with pytest.raises(ValueError):
        gen(200, 150, 50, 0.5, dimensions="outside")
    with pytest.raises(ValueError):
        gen(200, 150, 1.5, 0.5)  # no room for the fold-over
    sq = gen(200, 150, 50, 0.5, tuck_corner_radius=0)
    assert not [e for e in sq.edges if e.is_arc] and fold.is_ok(fold.check(sq))
    gr = gen(200, 150, 50, 0.5, grain="vertical")
    assert gr.metadata["grain"]["axis"] == "y"
