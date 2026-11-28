"""FEFCO 0200 (half slotted) and 0203 (full overlap), built on the shared
slotted-case builder, plus the fold check closing them."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, PanelKind, get_style
from freecad.paperfold.core.fold import build_tree, check, fold, split_interferences

L, W, H, T = 300.0, 200.0, 150.0, 4.0


def one_closed_loop(pat):
    loops = pat.cut_loops()
    assert len(loops) == 1
    assert loops[0][0] == approx(loops[0][-1])


def tiles(pat):
    area = sum(p.area for p in pat.panels)
    assert area == approx(pat.outline_area(), rel=1e-12)


# 0200 -------------------------------------------------------------------------


@pytest.mark.parametrize("open_end", ["top", "bottom"])
def test_0200_has_flaps_on_one_end_only(open_end):
    p = get_style("0200")(L, W, H, T, open_end=open_end)
    flaps = p.panels_of(PanelKind.FLAP)
    assert len(flaps) == 4
    shut = "bottom" if open_end == "top" else "top"
    assert {f.metadata["closure"] for f in flaps} == {shut}
    for f in flaps:
        assert f.height == approx((W + T) / 2)  # 1/2 B, FEFCO p. 26
    # panels L, B, L, B; height allowance one caliper
    assert [x.width for x in p.panels_of(PanelKind.PANEL)] == approx(
        [L + T, W + T, L + T, W + T - 3.0])
    assert p.panel("length_1").height == approx(H + T)
    one_closed_loop(p)
    tiles(p)
    assert p.counts() == {"cut": 20, "crease": 8, "perforation": 0}


def test_0200_closes_with_open_top():
    rep = check(get_style("0200")(L, W, H, T))
    assert rep["ok"] and rep["issues"] == []
    # inside L x H x B, H to the open edge
    assert rep["inside"] == approx({"x": L, "y": H, "z": W})
    outer = [g for g in rep["flap_gaps"] if g["role"] == "outer"]
    assert len(outer) == 1 and outer[0]["gap"] == approx(0.0, abs=1e-9)
    bad, ok = split_interferences(rep)
    assert bad == [] and len(ok) == 1  # inside tab under width_2's flap


def test_0200_same_body_as_0201_bottom_half():
    a = get_style("0200")(L, W, H, T, height_allowance=2 * T)
    b = get_style("0201")(L, W, H, T)
    for name in ("length_1_bottom", "width_2_bottom", "glue_tab"):
        assert [c for q in a.panel(name).polygon for c in q] == approx(
            [c for q in b.panel(name).polygon for c in q])


# 0203 -------------------------------------------------------------------------


def test_0203_flaps_are_all_b_long():
    p = get_style("0203")(400, 150, 150, T)
    flaps = p.panels_of(PanelKind.FLAP)
    assert len(flaps) == 8
    for f in flaps:
        assert f.height == approx(150 + T)
    assert p.blank_size[1] == approx((150 + 2 * T) + 2 * (150 + T))
    one_closed_loop(p)
    tiles(p)


def test_0203_second_outer_flap_rides_over_the_first():
    p = get_style("0203")(400, 150, 150, T)
    assert p.panel("length_2_top").metadata["fold_layer"] == 1.5
    assert p.panel("length_2_top").metadata["fold_stage"] == "major_over"
    assert "fold_layer" not in p.panel("length_1_top").metadata
    assert not p.metadata["inner_flaps_overlap"]
    tree = build_tree(p)
    assert tree.stages == ["body", "joint", "minor", "major", "major_over"]
    rep = check(p)
    assert rep["ok"]
    assert rep["inside"] == approx({"x": 400, "y": 150, "z": 150})
    # the two outer flaps each span the full width, stacked
    f = fold(p, 1.0)
    a, b = f["length_1_top"], f["length_2_top"]
    n = a.normal
    ia, ib = a.interval(n), b.interval(n)
    assert abs((ia[0] + ia[1]) / 2 - (ib[0] + ib[1]) / 2) == approx(T)


def test_0203_short_case_stacks_the_inner_flaps_too():
    p = get_style("0203")(L, W, H, T)  # 2 x 204 > 300
    assert p.metadata["inner_flaps_overlap"]
    assert p.panel("width_2_top").metadata["fold_layer"] == -1.5
    rep = check(p)
    assert rep["ok"]
    # each end loses one caliper of inside height to the extra inner layer
    assert rep["inside"]["y"] == approx(H - 2 * T)


def test_0203_flap_length_override():
    p = get_style("0203")(400, 150, 150, T, flap_length=140)
    assert p.panel("length_1_top").height == approx(140)
    assert p.panel("width_1_top").height == approx(140)
    assert p.metadata["params"]["inner_flap_length"] == 140


@pytest.mark.parametrize("code", ["0200", "0203"])
def test_line_types_and_folds(code):
    p = get_style(code)(L, W, H, T)
    for e in p.edges_of(LineType.CREASE):
        assert e.angle == 90 and e.fold.value == "valley"
    assert p.metadata["viewed_from"] == "inside"


@pytest.mark.parametrize("code", ["0200", "0203"])
def test_rejects_bad_input(code):
    with pytest.raises(ValueError):
        get_style(code)(0, W, H, T)
    with pytest.raises(ValueError):
        get_style(code)(L, W, H, T, joint_panel="lid")
