"""FEFCO 0301 telescope box (two trays with corner flaps), p. 33."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, PanelKind, get_style
from freecad.paperfold.core.fold import check, fold, split_interferences

L, B, H, T = 300.0, 200.0, 100.0, 4.0
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


@pytest.fixture
def box():
    return get_style("0301")(L, B, H, T)


def bad_pairs(p):
    bad, _ = split_interferences(check(p))
    return {frozenset(r[:2]) for r in bad}


def test_layout_follows_fefco(box):
    """Body: flaps on the end walls (left and right on the drawing); lid:
    flaps on the long walls, L+ across too; lid drawn right of the body."""
    assert len(box.cut_loops()) == 2
    assert box.metadata["viewed_from"] == "inside"
    assert all(e.fold.value == "valley" for e in box.edges_of(LineType.CREASE))
    body, lid = box.panel("base"), box.panel("lid_base")
    assert (body.width, body.height) == approx((L + T, B + T))
    assert (lid.width, lid.height) == approx((L + 5 * T + T, B + 3 * T + T))
    assert lid.bbox[0] > body.bbox[2]
    for k in (1, 2):
        for j in (1, 2):
            f = box.panel(f"flap_end_{k}_{j}")
            assert f.kind is PanelKind.GLUE_TAB and f.metadata["attached_to"] == f"end_{k}"
            g = box.panel(f"lid_flap_side_{k}_{j}")
            assert g.metadata["attached_to"] == f"lid_side_{k}"
    # the end walls (x ends) carry the body flaps: they sit beside the base in x
    for k in (1, 2):
        e = box.panel(f"end_{k}")
        assert e.bbox[0] >= body.bbox[2] - 1e-9 or e.bbox[2] <= body.bbox[0] + 1e-9


@pytest.mark.parametrize("dims", [(300, 200, 100, 4), (400, 300, 150, 5),
                                  (200, 150, 60, 3), (250, 240, 200, 4)])
def test_closes(dims):
    rep = check(get_style("0301")(*dims))
    assert rep["ok"] and rep["issues"] == [] and rep["interferences"] == []
    l, b, h, t = dims
    assert rep["inside"] == approx({"x": l, "y": b, "z": h})
    assert rep["clear"]["y"] == approx(b - 2 * t)  # body flaps inside the side walls
    assert len(rep["joints"]) == 8 and all(j["side"] == "inside" for j in rep["joints"])


def test_lid_sits_over_the_body(box):
    f = fold(box, 1.0)
    half = T / 2  # half the clearance on each side
    # across B: lid long walls straight against the body long walls
    assert f["lid_side_1"].interval(Y)[1] == approx(f["side_1"].interval(Y)[0] - half)
    assert f["lid_side_2"].interval(Y)[0] == approx(f["side_2"].interval(Y)[1] + half)
    # along L: lid flaps (inside the lid end walls) against the body end walls
    ends = sorted((f["end_1"].interval(X), f["end_2"].interval(X)))
    lid_flaps = sorted(f[f"lid_flap_side_1_{j}"].interval(X) for j in (1, 2))
    assert lid_flaps[0][1] == approx(ends[0][0] - half)
    assert lid_flaps[1][0] == approx(ends[1][1] + half)
    # the lid's top rests on the body's walls, its walls reach down
    assert f["lid_base"].interval(Z)[0] == approx(f["side_1"].interval(Z)[1])
    assert f["lid_side_1"].interval(Z)[0] == approx(T / 2)


def test_negative_controls():
    p = get_style("0301")(L, B, H, T)
    p.panel("lid_flap_side_1_1").metadata["fold_layer"] = -2.0  # into the body end wall
    pairs = bad_pairs(p)
    assert any("lid_flap_side_1_1" in pr for pr in pairs)
    p = get_style("0301")(L, B, H, T)
    p.panel("flap_end_1_1").metadata["fold_layer"] = 0.0  # into the side wall
    assert any("flap_end_1_1" in pr and ("side_1" in pr or "side_2" in pr)
               for pr in bad_pairs(p))


def test_options_and_errors():
    p = get_style("0301")(L, B, H, T, lid_height=40, lid_clearance=2, flap_length=50,
                          flute_direction="horizontal")
    assert check(p)["ok"]
    assert p.metadata["lid"]["inside"] == approx({"length": L + 4 * T + 2,
                                                  "width": B + 2 * T + 2, "height": 40})
    assert p.metadata["grain"]["axis"] == "x"
    with pytest.raises(ValueError):
        get_style("0301")(L, B, H, T, lid_clearance=-1)
    with pytest.raises(ValueError):
        get_style("0301")(L, B, H, T, flap_length=B)


def test_areas(box):
    assert sum(p.area for p in box.panels) == approx(box.blank_area())
