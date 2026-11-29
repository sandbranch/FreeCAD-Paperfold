"""FEFCO 0409 and 0410 wrap-around blanks (12th edition pp. 47 to 48, 11th
edition p. 41) and their fold check."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, PanelKind, get_style
from freecad.paperfold.core.fold import build_tree, check, split_interferences

L, B, H, T = 300.0, 200.0, 150.0, 4.0


@pytest.mark.parametrize("edition", ["2022", "2007"])
@pytest.mark.parametrize("code", ["0409", "0410"])
def test_layout_follows_fefco(code, edition):
    p = get_style(code)(L, B, H, T, edition=edition)
    new = edition == "2022"
    Lp, Bp, Hp = L + 3 * T, B + T, H + T
    d = 2 * T if new else 0.0  # the 12th edition's longer lid
    rows = [p.panel(n) for n in ("front", "base", "rear", "lid", "front_flap")]
    assert [r.height for r in rows] == approx([Hp - T, Bp, Hp, Bp, Hp - 2 * T])
    assert [r.width for r in rows] == approx([Lp, Lp, Lp, Lp + 2 * d, Lp + 2 * d])
    assert p.panel("lid_end_1").bbox[2] == approx(-d)
    for a, b in zip(rows, rows[1:]):  # stacked bottom to top as drawn
        assert a.bbox[3] == approx(b.bbox[1])
    assert p.panel("front_flap").kind is PanelKind.GLUE_TAB
    assert p.panel("end_wall_1").kind is PanelKind.PANEL
    assert p.panel("end_wall_1").width == approx(Hp - T)  # under the lid
    names = {n.name for n in p.panels}
    # 0409 always has both; 0410 front panel flaps in the 12th edition,
    # front flap end flaps in the 11th
    assert ("front_end_1" in names) == (code == "0409" or new)
    assert ("front_flap_end_1" in names) == (code == "0409" or not new)
    assert all(e.fold.value == "valley" for e in p.edges_of(LineType.CREASE))
    assert len(p.cut_loops()) == 1
    assert sum(q.area for q in p.panels) == approx(p.blank_area())
    assert p.metadata["erection"] == ("M" if code == "0409" and not new else "M/A")


@pytest.mark.parametrize("edition", ["2022", "2007"])
@pytest.mark.parametrize("code", ["0409", "0410"])
@pytest.mark.parametrize("dims", [(300, 200, 150, 4), (400, 250, 100, 3),
                                  (200, 300, 120, 5), (250, 120, 200, 3)])
def test_closes_to_inside_dimensions(code, dims, edition):
    rep = check(get_style(code)(*dims, edition=edition))
    assert rep["ok"] and rep["interferences"] == []
    l, b, h, t = dims
    assert rep["inside"] == approx({"x": l, "y": b, "z": h})
    (j,) = rep["joints"]
    assert j["tab"] == "front_flap" and j["target"] == "front"
    assert j["side"] == "outside" and j["gap"] == approx(t)


def test_stages_follow_the_sketch():
    tree = build_tree(get_style("0409")(L, B, H, T))
    assert tree.stages == ["body", "inner_flaps", "ends", "lid", "front_flap",
                           "front_ends", "lid_ends"]


def test_negative_controls():
    p = get_style("0410")(L, B, H, T)
    p.panel("rear_end_2").metadata["fold_layer"] = 0.0  # into the end wall
    bad, _ = split_interferences(check(p))
    assert frozenset(("rear_end_2", "end_wall_2")) in {frozenset(r[:2]) for r in bad}
    p = get_style("0410")(L, B, H, T, flap_clearance=0.0)
    bad, _ = split_interferences(check(p))
    assert bad  # rear flaps into the base and the lid
    with pytest.raises(ValueError):  # 0409: 2H > B, front and rear flaps would meet
        get_style("0409")(L, B, H, T, inner_flap_length=H)
    # the 12th edition's lid end flaps hinge 2T out, so layer 0 is right
    # there; pushed back two layers they run into the end wall
    p = get_style("0409")(L, B, H, T)
    assert p.panel("lid_end_1").metadata["fold_layer"] == 0.0
    p.panel("lid_end_1").metadata["fold_layer"] = -2.0
    bad, _ = split_interferences(check(p))
    assert frozenset(("lid_end_1", "end_wall_1")) in {frozenset(r[:2]) for r in bad}


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        get_style("0410")(L, B, H, T, front_height=H + T)
    with pytest.raises(ValueError):
        get_style("0410")(L, B, H, T, front_end_flap_length=B, edition="2007")
    with pytest.raises(ValueError):
        get_style("0410")(L, B, H, T, lid_end_offset=4 * T)
    with pytest.raises(ValueError):
        get_style("0409")(L, B, H, T, edition="12th")
