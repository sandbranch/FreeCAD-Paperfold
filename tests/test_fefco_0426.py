"""FEFCO 0426 folder: layout per the FEFCO drawing (p. 44, read at 500 dpi)
and the fold check closing it."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, PanelKind, get_style
from freecad.paperfold.core.fold import build_tree, check, fold, split_interferences
from freecad.paperfold.core.pattern import rect

L, B, H, T = 300.0, 200.0, 100.0, 3.0
Lp, Bp, Hp = L + T, B + 3 * T, H + T


@pytest.fixture
def folder():
    return get_style("0426")(L, B, H, T)


def bad_pairs(p):
    bad, _ = split_interferences(check(p))
    return {frozenset(r[:2]) for r in bad}


def test_layout_columns_follow_fefco(folder):
    # across: inner front, rim, outer front, base B, rear H, lid, tuck
    names = ("front_inner", "front_rim", "front_outer", "base", "rear", "lid", "tuck")
    boxes = [folder.panel(n).bbox for n in names]
    for (a, b) in zip(boxes[1:-1], boxes[2:]):
        assert a[2] == approx(b[0])
    assert boxes[0][2] == approx(boxes[1][0])
    base = folder.panel("base")
    assert (base.bbox[2] - base.bbox[0], base.height) == approx((Bp, Lp))
    assert folder.panel("front_outer").width == approx(Hp - T)
    assert folder.panel("front_rim").width == approx(2 * T)
    assert folder.panel("rear").width == approx(Hp)
    assert folder.panel("lid").width == approx(Bp - 3 * T)
    # front column, rear wall and lid stop T short of the base's end creases
    for n in ("front_outer", "front_rim", "rear", "lid"):
        assert folder.panel(n).height == approx(Lp - 2 * T)
    assert folder.metadata["viewed_from"] == "inside"
    assert folder.metadata["erection"] == "M"


def test_end_walls_carry_the_ears(folder):
    for end in ("end_1", "end_2"):
        wall = folder.panel(f"end_{end}")
        assert (wall.width, wall.height) == approx((Bp, Hp - T))
        for side in ("front", "rear"):
            ear = folder.panel(f"ear_{side}_{end}")
            assert ear.metadata["parent"] == f"end_{end}"
            assert ear.metadata["fold_layer"] == -1.0
            assert ear.height == approx(Hp - 3 * T)  # T clear of base and top
        # FEFCO draws the rear ears shorter: they must clear the lid flaps
        assert folder.panel(f"ear_front_{end}").width == approx(Lp / 2 - T)
        assert folder.panel(f"ear_rear_{end}").width == approx(min(Lp / 2 - T, Hp + T))


def test_counts_and_creases(folder):
    creases = folder.edges_of(LineType.CREASE)
    assert all(e.fold.value == "valley" and e.angle == 90 for e in creases)
    assert folder.counts() == {"cut": 66, "crease": 17, "perforation": 0}
    loops = folder.cut_loops()
    assert len(loops) == 4  # outline and three slots (12th edition, p. 53)
    old = get_style("0426")(L, B, H, T, edition="2007")  # two slots (11th, p. 44)
    assert old.counts() == {"cut": 58, "crease": 16, "perforation": 0}
    assert len(old.cut_loops()) == 3 and check(old)["ok"]
    assert old.metadata["params"]["lock_tab_offset"] == approx(0.16 * Lp)
    same = get_style("0426")(L, B, H, T, lock_tab_count=2, lock_tab_offset=0.16 * Lp)
    assert same.to_dict()["edges"] == old.to_dict()["edges"]
    mids = sorted((lp[0][1] + lp[2][1]) / 2 for lp in loops if len(lp) == 5)
    assert mids == approx([0.21 * Lp, Lp / 2, 0.79 * Lp])
    arcs = [e for e in folder.edges if e.is_arc]
    assert len(arcs) == 6  # two per lid side flap, two on the tuck


def test_without_lock_tabs():
    p = get_style("0426")(L, B, H, T, lock_tabs="no")
    assert len(p.cut_loops()) == 1
    assert p.counts() == {"cut": 42, "crease": 14, "perforation": 0}
    assert check(p)["ok"]


def test_fold_stages_follow_erection(folder):
    assert build_tree(folder).stages == ["end", "ears", "body", "rim", "inner",
                                         "lid_flaps", "lid"]


@pytest.mark.parametrize("dims", [(300, 200, 100, 3), (400, 300, 150, 4),
                                  (200, 150, 60, 1.5), (150, 100, 80, 3)])
def test_closes_to_inside_dimensions(dims):
    rep = check(get_style("0426")(*dims))
    assert rep["ok"] and rep["issues"] == []
    assert rep["interferences"] == []
    Li, Bi, Hi, t = dims
    # base on the blank: x across B, y along L, z up
    assert rep["inside"] == approx({"x": Bi, "y": Li, "z": Hi})
    # rear ears (and the tuck) take one caliper off B, the lid flaps one
    # off L at each end, the rim T/2 off H
    assert rep["clear"] == approx({"x": Bi - 2 * t, "y": Li - 2 * t, "z": Hi - t})
    (tk,) = rep["tucks"]
    assert tk["wall"] == "front_inner" and tk["side"] == "inside"
    assert tk["wall_clearance"] == approx(0.0, abs=1e-9)
    # the side flaps run to the tuck crease, beside the tuck (not behind it)
    assert all(v == approx(-t / 2) for v in tk["dust"].values())


def test_front_ears_are_sandwiched(folder):
    f = fold(folder, 1.0)
    x = (1, 0, 0)
    outer, inner = f["front_outer"].interval(x), f["front_inner"].interval(x)
    for end in ("end_1", "end_2"):
        ear = f[f"ear_front_{end}"].interval(x)
        assert ear[0] == approx(min(outer[1], inner[1]))
        assert ear[1] == approx(max(outer[0], inner[0]))


def test_lock_tabs_go_through_their_slots(folder):
    f = fold(folder, 1.0)
    lo, hi = f["front_inner"].interval((0, 0, 1))
    assert lo == approx(-T / 2)  # tabs reach the base's underside
    assert hi == approx(Hp - T)  # top at the rim's mid-plane
    p = get_style("0426")(L, B, H, T)  # negative control: no slots in the base
    p.panel("base").polygon[:] = rect(*p.panel("base").bbox)
    assert frozenset(("front_inner", "base")) in bad_pairs(p)


def test_check_catches_wrong_layers():
    """Negative controls: the layer stack is what keeps the walls clean."""
    p = get_style("0426")(L, B, H, T)
    p.panel("ear_front_end_1").metadata["fold_layer"] = 0.0  # into the outer panel
    assert frozenset(("ear_front_end_1", "front_outer")) in bad_pairs(p)
    p = get_style("0426")(L, B, H, T)
    p.panel("ear_rear_end_2").metadata["fold_layer"] = 0.0  # into the rear wall
    assert frozenset(("ear_rear_end_2", "rear")) in bad_pairs(p)
    p = get_style("0426")(L, B, H, T)
    p.panel("lid_flap_end_1").metadata["fold_layer"] = 1.0  # into the end wall
    assert frozenset(("lid_flap_end_1", "end_end_1")) in bad_pairs(p)
    # tuck one caliper further out (a lid B - 2T deep): it hits the inner panel
    p = get_style("0426")(L, B, H, T)
    p.panel("tuck").metadata["fold_layer"] = 1.0
    assert frozenset(("tuck", "front_inner")) in bad_pairs(p)


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        get_style("0426")(L, B, H, T, ear_length=L)
    with pytest.raises(ValueError):
        get_style("0426")(L, B, H, T, rear_ear_length=Hp + 3 * T)
    with pytest.raises(ValueError):
        get_style("0426")(L, B, H, T, tuck_length=H + T)
    with pytest.raises(ValueError):
        get_style("0426")(L, B, H, T, lock_tabs="maybe")
    with pytest.raises(ValueError):
        get_style("0426")(L, B, H, T, lock_tab_offset=2.0)


def test_blank_area_takes_the_slots_off(folder):
    slots = 3 * (min(0.12 * Lp, 40) + T) * 3 * T
    assert folder.blank_area() == approx(abs(folder.outline_area()) - slots)
    assert sum(p.area for p in folder.panels) == approx(folder.blank_area(), rel=1e-3)


@pytest.mark.parametrize("kw", [{"lid_flap_radius_rear": 0.0, "lid_flap_radius_front": 0.0},
                                {"tuck_corner_radius": 0.0}, {"lock_tab_offset": 80.0},
                                {"ear_length": 60.0, "rear_ear_length": 40.0},
                                {"flute_direction": "vertical"}])
def test_options(kw):
    p = get_style("0426")(L, B, H, T, **kw)
    assert check(p)["ok"]
    assert sum(q.area for q in p.panels) == approx(p.blank_area(), rel=1e-3)


def test_panel_kinds(folder):
    walls = {p.name for p in folder.panels_of(PanelKind.PANEL)}
    assert walls == {"base", "front_outer", "front_inner", "rear", "end_end_1", "end_end_2"}
