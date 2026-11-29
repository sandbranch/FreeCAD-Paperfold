"""0427 / 0427.1 lid side flaps as the 12th edition draws them (p. 53,
measured on the page's vector paths): about H deep, sides slanting in
0.18 of the depth, free corners rounded 0.15 of the depth. The 11th
edition's half-height tapered flaps stay available ("tapered", edition
2007, and old documents through core.legacy format 3)."""

import math

import pytest
from pytest import approx

from freecad.paperfold.core import fold, get_style
from freecad.paperfold.core.legacy import legacy_updates
from freecad.paperfold.core.pattern import loop_area

SIZES = [(300, 200, 100, 3), (200, 150, 60, 3), (400, 300, 120, 4), (120, 90, 40, 1.5)]


def _flap_arcs(p, name):
    """Cut arcs whose both ends lie on the flap's polygon."""
    poly = p.panel(name).polygon

    def on(pt):
        return any(abs(pt[0] - x) < 1e-6 and abs(pt[1] - y) < 1e-6 for x, y in poly)
    return [e for e in p.edges if e.is_arc and on(e.start) and on(e.end)]


@pytest.mark.parametrize("style", ["0427", "0427.1"])
@pytest.mark.parametrize("L,B,H,T", SIZES)
def test_rounded_flaps_as_drawn(style, L, B, H, T):
    p = get_style(style)(L, B, H, T)
    prm, lid = p.metadata["params"], p.metadata["lid"]
    Hp = H + T
    Fl = Hp - T
    assert lid["flap_shape"] == "rounded" and prm["lid_flap_shape"] == "auto"
    assert prm["lid_flap_length"] == approx(Fl)
    assert prm["lid_flap_taper"] == approx(0.18 * Fl)
    assert prm["lid_flap_corner_radius"] == approx(0.15 * Fl)
    d, r = 0.18 * Fl, 0.15 * Fl
    for end in ("end_1", "end_2"):
        name = f"lid_flap_{end}"
        flap = p.panel(name)
        assert flap.height == approx(Fl)
        arcs = _flap_arcs(p, name)
        assert len(arcs) == 2
        hinge = flap.bbox[2] - flap.bbox[0]
        for a in arcs:
            assert a.radius == approx(r)
            # tangent to the free edge: the centre is r in from it
            yfree = flap.bbox[1] if end == "end_1" else flap.bbox[3]
            assert abs(a.center[1] - yfree) == approx(r)
            # tangent to the slant: centre r from the slant line
            xa = flap.bbox[0] if a.center[0] < (flap.bbox[0] + flap.bbox[2]) / 2 else flap.bbox[2]
            y0 = flap.bbox[3] if end == "end_1" else flap.bbox[1]
            sgn = 1 if xa == flap.bbox[0] else -1
            yt = yfree
            p0, p1 = (xa, y0), (xa + sgn * d, yt)
            nx, ny = p1[1] - p0[1], -(p1[0] - p0[0])
            dist = abs((a.center[0] - p0[0]) * nx + (a.center[1] - p0[1]) * ny) / math.hypot(nx, ny)
            assert dist == approx(r)
        # area: trapezoid less the two fillets r^2 (tan(t/2) - t/2), t the turn
        turn = math.atan2(Fl, d)
        exact = (hinge + hinge - 2 * d) / 2 * Fl - 2 * r * r * (math.tan(turn / 2) - turn / 2)
        assert flap.area == approx(exact, rel=2e-3)  # arcs sampled in the polygon
    # the exact outline (true arcs) agrees with the sum of the panels
    assert p.blank_area() == approx(sum(q.area for q in p.panels), rel=1e-3)
    rep = fold.check(p)
    assert fold.is_ok(rep), fold.format_report(rep)


@pytest.mark.parametrize("L,B,H,T", SIZES)
def test_flap_tip_clears_the_base(L, B, H, T):
    """Folded, the flap's tip stops T/2 above the base's inside face."""
    p = get_style("0427")(L, B, H, T)
    rep = fold.check(p)
    assert not [i for i in rep["interferences"] if "lid_flap" in str(i)]
    # negative controls: on the inner panel's layer it hits it
    bad = get_style("0427")(L, B, H, T)
    bad.panel("lid_flap_end_1").metadata["fold_layer"] = -2.0
    assert not fold.is_ok(fold.check(bad))
    with pytest.raises(ValueError):
        get_style("0427")(L, B, H, T, lid_flap_length=H + 0.5 * T)  # into the base


def test_tapered_and_editions():
    g = get_style("0427")
    old = g(300, 200, 100, 3, edition="2007")
    assert old.metadata["lid"]["flap_shape"] == "tapered"
    assert old.metadata["params"]["lid_flap_length"] == approx(0.5 * 103)
    assert old.metadata["params"]["lid_flap_corner_radius"] == 0
    assert len(old.panel("lid_flap_end_1").polygon) == 4
    tap = g(300, 200, 100, 3, edition="2007", lid_flap_shape="tapered")
    assert tap.to_dict()["edges"] == old.to_dict()["edges"]
    # the shape overrides the edition both ways
    new = g(300, 200, 100, 3, edition="2007", lid_flap_shape="rounded")
    assert new.metadata["params"]["lid_flap_length"] == approx(100)
    # 0427.1 has no edition: auto is rounded
    assert get_style("0427.1")(300, 200, 100, 3).metadata["lid"]["flap_shape"] == "rounded"
    # a corner radius on a tapered flap, and none on a rounded one
    r = g(300, 200, 100, 3, lid_flap_shape="tapered", lid_flap_corner_radius=5)
    assert len(_flap_arcs(r, "lid_flap_end_2")) == 2 and fold.is_ok(fold.check(r))
    sq = g(300, 200, 100, 3, lid_flap_corner_radius=0)
    assert len(sq.panel("lid_flap_end_1").polygon) == 4
    with pytest.raises(ValueError):
        g(300, 200, 100, 3, lid_flap_shape="round")
    with pytest.raises(ValueError):
        g(300, 200, 100, 3, lid_flap_corner_radius=150)  # fillets overlap
    # 0421 has no lid side flaps and no such options
    assert "lid_flap_shape" not in get_style("0421")(300, 200, 100, 3).metadata["params"]


def test_outline_arcs_turn_with_the_ring():
    """Every arc of the outline runs counter-clockwise with the ring (the
    exact loop area equals the polygon area)."""
    p = get_style("0427")(300, 200, 100, 3)
    loops = p.cut_loop_edges()
    outer = max(loops, key=lambda lp: abs(loop_area(lp)))
    assert loop_area(outer) == approx(p.blank_area() + sum(
        abs(loop_area(lp)) for lp in loops if lp is not outer), rel=1e-9)


def test_legacy_format_3():
    for st in ("FEFCO 0427", "FEFCO 0427.1"):
        assert legacy_updates(st, {"PaperFoldFormat": 2, "BoardThickness": 3.0,
                                   "Edition": "2022", "TuckEars": "yes", "TuckCorners": "round",
                                   "LidFlapShape": "auto"})["LidFlapShape"] == "tapered"
        assert "LidFlapShape" not in legacy_updates(
            st, {"PaperFoldFormat": 3, "BoardThickness": 3.0, "Edition": "2022",
                 "TuckEars": "yes", "TuckCorners": "round"})
