"""FEFCO 0320 full telescope: two blanks, folded and assembled."""

import pytest
from pytest import approx

from freecad.paperfold.core import PanelKind, get_style
from freecad.paperfold.core.fold import (
    Rigid, build_tree, check, fold, split_interferences, stage_fractions,
)

L, W, H, T = 300.0, 200.0, 150.0, 4.0


@pytest.fixture
def tele():
    return get_style("0320")(L, W, H, T)


def test_two_blanks(tele):
    assert len(tele.cut_loops()) == 2
    pieces = {p.metadata["piece"] for p in tele.panels}
    assert pieces == {"body", "lid"}
    body = [p for p in tele.panels if p.metadata["piece"] == "body"]
    lid = [p for p in tele.panels if p.metadata["piece"] == "lid"]
    assert len(body) == len(lid) == 9
    # lid blank lies wholly above the body blank, flaps on top as drawn
    assert min(q[1] for p in lid for q in p.polygon) > max(q[1] for p in body for q in p.polygon)
    for f in (p for p in lid if p.kind is PanelKind.FLAP):
        assert f.metadata["closure"] == "top"
    for f in (p for p in body if p.kind is PanelKind.FLAP):
        assert f.metadata["closure"] == "bottom"


def test_lid_inside_is_body_outside_plus_clearance(tele):
    li = tele.metadata["lid"]["inside"]
    assert li == approx({"length": L + 2 * T + T, "width": W + 2 * T + T, "height": H})
    # lid flaps half its own score-to-score width (1/2 B+)
    assert tele.panel("lid_length_1_top").height == approx((li["width"] + T) / 2)
    assert tele.panel("length_1_bottom").height == approx((W + T) / 2)


def test_assembly_is_the_last_stage(tele):
    tree = build_tree(tele)
    assert tree.issues == []
    assert tree.stages[-1] == "assemble"
    assert set(tree.places) == {"lid_length_1"}
    fr = stage_fractions(tree, 0.5)
    assert fr["lid_length_1"] == 0
    f0 = fold(tele, 0.0)
    assert all(fp.transform.close_to(Rigid()) for fp in f0.panels.values())


@pytest.mark.parametrize("kw", [{}, {"lid_clearance": 0.0}, {"lid_height": 60},
                                {"joint_panel": "width"}, {"lid_joint_side": "inside",
                                                           "lid_clearance": 2 * 4.0}])
def test_closes(kw):
    rep = check(get_style("0320")(L, W, H, T, **kw))
    assert rep["ok"], rep["interferences"]
    if kw.get("joint_panel") == "width":
        assert rep["inside"] == approx({"x": W, "y": H, "z": L})
    else:
        assert rep["inside"] == approx({"x": L, "y": H, "z": W})
    assert split_interferences(rep)[0] == []


def test_lid_walls_sit_outside_body_walls(tele):
    f = fold(tele, 1.0)
    for body, lid in (("length_1", "lid_length_1"), ("width_1", "lid_width_1"),
                      ("length_2", "lid_length_2"), ("width_2", "lid_width_2")):
        n = f[body].normal
        a, b = f[body].interval(n), f[lid].interval(n)
        mid_a, mid_b = sum(a) / 2, sum(b) / 2
        assert abs(mid_a - mid_b) == approx(T + T / 2)  # one wall plus half clearance
    # the lid's inner flaps rest on the body's top edge
    top_edge = max(p[1] for fp in (f["length_1"], f["width_1"]) for p in fp.mid_points())
    lo, _ = f["lid_width_1_top"].interval((0, 1, 0))
    assert lo == approx(top_edge)


def test_inside_lid_tab_without_room_interferes():
    """Negative control: an inside lid tab with no clearance for it runs
    into the body wall."""
    rep = check(get_style("0320")(L, W, H, T, lid_joint_side="inside", lid_clearance=0))
    bad, _ = split_interferences(rep)
    assert any("lid_glue_tab" in (a, b) for a, b, _ in bad)


def test_blank_area_counts_both_blanks(tele):
    assert tele.blank_area() == approx(sum(p.area for p in tele.panels))
    assert tele.blank_area() > abs(tele.outline_area()) * 1.5
