"""FEFCO 0427 mailer: layout per the FEFCO drawing (p. 44) and the fold
check closing it."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, PanelKind, get_style
from freecad.paperfold.core.fold import build_tree, check, fold, split_interferences

L, B, H, T = 300.0, 200.0, 100.0, 3.0


@pytest.fixture
def mailer():
    return get_style("0427")(L, B, H, T)


def test_layout_columns_follow_fefco(mailer):
    # across: front H, base B, rear H, lid B - T, tuck; L along the creases
    front, base, rear, lid = (mailer.panel(n) for n in ("front", "base", "rear", "lid"))
    Lp, Bp, Hp = L + 5 * T, B + T, H + T
    assert (front.width, front.height) == approx((Hp, Lp))
    assert (base.bbox[2] - base.bbox[0], base.height) == approx((Bp, Lp))
    assert rear.width == approx(Hp)
    assert lid.width == approx(Bp - T)
    assert front.bbox[2] == approx(base.bbox[0]) and base.bbox[2] == approx(rear.bbox[0])
    assert rear.bbox[2] == approx(lid.bbox[0])
    assert mailer.panel("tuck").bbox[0] == approx(lid.bbox[2])
    assert mailer.metadata["viewed_from"] == "inside"
    assert mailer.metadata["erection"] == "M"


def test_double_end_walls(mailer):
    for end in ("end_1", "end_2"):
        outer = mailer.panel(f"end_outer_{end}")
        rim = mailer.panel(f"end_rim_{end}")
        inner = mailer.panel(f"end_inner_{end}")
        assert outer.height == approx(H + T - T)  # to the rim, lid rests on it
        assert rim.height == approx(2 * T)  # ears sandwiched between the panels
        assert inner.height == approx(H + T - 1.5 * T + T)  # plus locking tab
        assert outer.width == approx(B + T - 2 * T)
    # two slots per end (12th edition), each a closed interior cut loop,
    # plus the outline
    loops = mailer.cut_loops()
    assert len(loops) == 5 and all(lp[0] == approx(lp[-1]) for lp in loops)


def test_all_creases_inward(mailer):
    creases = mailer.edges_of(LineType.CREASE)
    assert all(e.fold.value == "valley" and e.angle == 90 for e in creases)
    assert mailer.counts() == {"cut": 88, "crease": 22, "perforation": 0}  # + flap fillets
    old = get_style("0427")(L, B, H, T, edition="2007")  # one tab per end
    assert old.counts() == {"cut": 60, "crease": 20, "perforation": 0}
    plain = get_style("0427")(L, B, H, T, tuck_ears="no", edition="2007")
    assert plain.counts() == {"cut": 58, "crease": 18, "perforation": 0}


def test_without_lock_tabs():
    p = get_style("0427")(L, B, H, T, lock_tabs="no")
    assert len(p.cut_loops()) == 1
    assert p.counts() == {"cut": 56, "crease": 18, "perforation": 0}
    assert check(p)["ok"]


def test_fold_stages_follow_erection(mailer):
    assert build_tree(mailer).stages == ["body", "ears", "end", "rim", "inner",
                                         "lid_flaps", "lid"]


@pytest.mark.parametrize("dims", [(300, 200, 100, 3), (400, 300, 150, 4),
                                  (200, 150, 60, 1.5), (150, 100, 80, 3)])
def test_closes_to_inside_dimensions(dims):
    rep = check(get_style("0427")(*dims))
    assert rep["ok"] and rep["issues"] == []
    Li, Bi, Hi, t = dims
    # base on the blank: x across B, y along L, z up
    assert rep["inside"] == approx({"x": Bi, "y": Li, "z": Hi})
    # lid side flaps sit one caliper inside each inner end panel, the tuck
    # ears one more
    assert rep["clear"]["y"] == approx(Li - 4 * t)
    assert rep["interferences"] == []
    (tk,) = rep["tucks"]
    assert tk["wall"] == "front" and tk["side"] == "inside"
    assert tk["wall_clearance"] == approx(0.0, abs=1e-9)
    assert all(v == approx(t / 2) for v in tk["dust"].values())
    ears = [g for g in rep["flap_gaps"] if g["role"] == "ear"]
    assert len(ears) == 2 and all(g["gap"] == approx(2 * t) for g in ears)


def test_locking_tab_goes_through_its_slot(mailer):
    f = fold(mailer, 1.0)
    base_top = T / 2
    for end in ("end_1", "end_2"):
        lo, hi = f[f"end_inner_{end}"].interval((0, 0, 1))
        assert lo == approx(-base_top)  # tab reaches the base's underside
        assert hi == approx(H + T - T)  # top at the rim's mid-plane


def test_check_catches_wrong_layers():
    """Negative controls: the layer stack is what keeps the end walls clean."""
    p = get_style("0427")(L, B, H, T)
    p.panel("lid_flap_end_1").metadata["fold_layer"] = -2.0  # into the inner panel
    bad, _ = split_interferences(check(p))
    assert frozenset(("lid_flap_end_1", "end_inner_end_1")) in {frozenset(r[:2]) for r in bad}
    p = get_style("0427")(L, B, H, T)
    p.panel("ear_front_end_2").metadata["fold_layer"] = 0.0  # into the outer panel
    bad, _ = split_interferences(check(p))
    assert frozenset(("ear_front_end_2", "end_outer_end_2")) in {frozenset(r[:2]) for r in bad}


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        get_style("0427")(L, B, H, T, ear_length=B)
    with pytest.raises(ValueError):
        get_style("0427")(L, B, H, T, tuck_length=H + T)
    with pytest.raises(ValueError):
        get_style("0427")(L, B, H, T, lock_tabs="maybe")


def test_blank_area_takes_the_slots_off(mailer):
    slots = 4 * (min(0.2 * (B + T), 30) + T) * 3 * T  # two per end
    assert mailer.blank_area() == approx(abs(mailer.outline_area()) - slots)
    # the panels tile the blank (arcs sampled in the tuck ear polygons)
    assert sum(p.area for p in mailer.panels) == approx(mailer.blank_area(), rel=1e-4)


def test_tuck_ears_follow_the_drawing(mailer):
    """FEFCO p. 44: the tuck column runs past the end creases with rounded
    ears, so tuck and ears read as one near semicircular end."""
    tuck = mailer.panel("tuck")
    e1, e2 = mailer.panel("tuck_ear_end_1"), mailer.panel("tuck_ear_end_2")
    depth = (H + T - 2 * T) - T  # tuck length less the clearance under the lid
    for e in (e1, e2):
        assert e.width == approx(depth) and e.height == approx(depth)
        # a quarter circle of radius = depth (arc sampled)
        assert e.area == approx(3.14159265 * depth ** 2 / 4, rel=2e-3)
        assert e.metadata["parent"] == "tuck" and e.metadata["fold_layer"] == -1.0
    assert e1.bbox[3] == approx(tuck.bbox[1]) and e2.bbox[1] == approx(tuck.bbox[3])
    arcs = [e for e in mailer.edges if e.is_arc and e.start[0] > tuck.bbox[0] - 1e-9]
    assert len(arcs) == 2 and all(e.radius == approx(depth) for e in arcs)


def test_tuck_ears_fold_inside_the_lid_flaps():
    rep = check(get_style("0427")(L, B, H, T))
    assert rep["ok"] and rep["interferences"] == []
    p = get_style("0427")(L, B, H, T)
    p.panel("tuck_ear_end_1").metadata["fold_layer"] = 0.0  # into the lid flap
    bad, _ = split_interferences(check(p))
    assert frozenset(("tuck_ear_end_1", "lid_flap_end_1")) in {frozenset(r[:2]) for r in bad}


@pytest.mark.parametrize("kw", [{"tuck_ear_radius": 0.0}, {"tuck_ear_length": 50.0},
                                {"tuck_ear_radius": 30.0}])
def test_tuck_ear_options(kw):
    p = get_style("0427")(L, B, H, T, **kw)
    assert check(p)["ok"]
    assert sum(q.area for q in p.panels) == approx(p.blank_area(), rel=1e-3)
