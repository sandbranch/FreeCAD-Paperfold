"""FEFCO 0427.1 (12th edition, p. 53): two-piece mailer, the body of 0427
without the lid, and a lid piece whose rear wall stands outside the
body's rear wall with its ears in the end walls."""

import pytest
from pytest import approx

from freecad.paperfold.core import fold, get_style

SIZES = [(300, 200, 100, 3), (200, 150, 60, 3), (400, 300, 120, 4), (250, 120, 80, 1.5)]
X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


@pytest.mark.parametrize("L,B,H,T", SIZES)
def test_folds_clean_to_the_inside_size(L, B, H, T):
    p = get_style("0427.1")(L, B, H, T)
    assert p.style == "FEFCO 0427.1"
    rep = fold.check(p)
    assert fold.is_ok(rep), fold.format_report(rep)
    assert not rep["expected_pairs"]
    assert rep["inside"]["x"] == approx(B) and rep["inside"]["y"] == approx(L)
    assert rep["inside"]["z"] == approx(H)
    (tuck,) = rep["tucks"]
    assert tuck["wall"] == "front" and tuck["side"] == "inside"


def test_two_pieces_as_drawn():
    L, B, H, T = 300.0, 200.0, 100.0, 3.0
    p = get_style("0427.1")(L, B, H, T)
    Lp, Bp, Hp = L + 7 * T, B + T, H + T
    pieces = p.metadata["pieces"]
    assert pieces["body"]["base"] == "base" and pieces["lid"]["base"] == "lid_wall"
    lid_names = {q.name for q in p.panels if q.metadata["piece"] == "lid"}
    assert lid_names == {"lid_wall", "ear_lid_wall_end_1", "ear_lid_wall_end_2", "lid",
                         "lid_flap_end_1", "lid_flap_end_2", "tuck", "tuck_ear_end_1",
                         "tuck_ear_end_2"}
    base, front, rear = (p.panel(n) for n in ("base", "front", "rear"))
    assert base.height == approx(Lp)  # L+: 3.5T per end
    assert front.width == approx(Hp) and rear.width == approx(Hp - T)
    assert front.height == approx(Lp - 4 * T) and rear.height == approx(Lp - 4 * T)
    wall, lid = p.panel("lid_wall"), p.panel("lid")
    assert wall.width == approx(Hp) and wall.height == approx(Lp - 2 * T)
    assert lid.width == approx(Bp)  # W+: the lid hinges one caliper further out
    assert wall.bbox[0] > rear.bbox[2]  # drawn to the right of the body
    assert p.panel("end_rim_end_1").height == approx(3 * T)
    assert len(p.cut_loops()) == 6  # two outlines and four slots
    assert p.metadata["params"]["lock_tab_count"] == 2
    assert "edition" not in p.metadata["params"]


def test_layers_in_the_end_wall():
    """From the outside in: outer panel, lid piece ear, body ear, inner
    panel, lid side flap, tuck ear; the lid piece's wall outside the body's
    rear wall, the lid on the rims."""
    L, B, H, T = 300.0, 200.0, 100.0, 3.0
    f = fold.fold(get_style("0427.1")(L, B, H, T), 1.0)
    P = f.panels
    y = {n: P[n].interval(Y) for n in ("end_outer_end_1", "ear_lid_wall_end_1",
                                        "ear_rear_end_1", "end_inner_end_1",
                                        "lid_flap_end_1", "tuck_ear_end_1")}
    order = list(y.values())
    for a, b in zip(order, order[1:]):
        assert a[1] == approx(b[0], abs=1e-6)  # stacked, touching
    assert y["end_outer_end_1"][0] == approx(-T / 2)
    rx, wx = P["rear"].interval(X), P["lid_wall"].interval(X)
    assert wx[0] == approx(rx[1])  # lid piece wall right outside the rear wall
    assert P["lid"].interval(Z)[0] == approx(P["end_rim_end_1"].interval(Z)[1])
    assert P["rear"].interval(Z)[1] == approx(P["lid"].interval(Z)[0] - T / 2)


@pytest.mark.parametrize("panel,layer", [
    ("ear_lid_wall_end_1", -1.0),  # onto the body's ear
    ("ear_rear_end_1", -1.0),  # onto the inner end panel
    ("lid_flap_end_2", -2.0),  # onto the inner end panel
])
def test_negative_controls(panel, layer):
    p = get_style("0427.1")(300, 200, 100, 3)
    p.panel(panel).metadata["fold_layer"] = layer
    assert not fold.is_ok(fold.check(p))


def test_negative_control_full_height_rear_wall():
    """The body's rear wall is T short so the lid clears it."""
    from dataclasses import replace

    p = get_style("0427.1")(300, 200, 100, 3)
    rear = p.panel("rear")
    x0, y0, x1, y1 = rear.bbox
    idx = p.panels.index(rear)
    p.panels[idx] = replace(rear, polygon=[(x0, y0), (x1 + 3, y0), (x1 + 3, y1), (x0, y1)])
    assert not fold.is_ok(fold.check(p))


def test_options_and_errors():
    g = get_style("0427.1")
    p = g(300, 200, 100, 3, tuck_ears="no", lock_tabs="no", lid_wall_ear_length=40)
    assert fold.is_ok(fold.check(p))
    assert p.panel("ear_lid_wall_end_1").height == approx(40)
    assert len(p.cut_loops()) == 2
    with pytest.raises(ValueError):
        g(300, 200, 100, 3, lid_wall_ear_length=250)
