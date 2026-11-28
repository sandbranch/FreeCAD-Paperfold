"""Fold kinematics and the structural check (core/fold.py), no FreeCAD."""

import math

import pytest
from pytest import approx

from freecad.paperfold.core import (
    Edge, EdgeRole, FlatPattern, Fold, LineType, Panel, PanelKind, get_style,
)
from freecad.paperfold.core.fold import (
    Rigid, build_tree, check, fold, format_report, inside_dimensions,
    intersection_volume, interferences, split_interferences, stage_fractions,
    transforms,
)
from freecad.paperfold.core.pattern import rect


def rsc(**kw):
    return get_style("0201")(300, 200, 150, 4, **kw)


def rte(**kw):
    return get_style("A20.20.03.01")(60, 30, 120, 0.5, **kw)


# Rigid transforms -------------------------------------------------------------


def test_rotation_about_offset_axis():
    r = Rigid.rotation((1.0, 0.0), (0.0, 1.0, 0.0), math.pi / 2)
    # a point one unit past the axis swings down to -z (right hand rule)
    assert r.apply((2.0, 5.0)) == approx((1.0, 5.0, -1.0))
    assert r.apply((1.0, 3.0)) == approx((1.0, 3.0, 0.0))  # on the axis


def test_composition_and_matrix():
    a = Rigid.rotation((0, 0), (0, 0, 1), math.pi / 2)
    b = Rigid((Rigid().R), (1.0, 0.0, 0.0))
    p = (1.0, 2.0, 3.0)
    assert (a @ b).apply(p) == approx(a.apply(b.apply(p)))
    m = (a @ b).matrix()
    assert len(m) == 16 and m[12:] == [0.0, 0.0, 0.0, 1.0]


# The tree ---------------------------------------------------------------------


@pytest.mark.parametrize("pat", [rsc(), rte(), rsc(joint_panel="width")])
def test_tree_spans_every_panel(pat):
    tree = build_tree(pat)
    assert tree.issues == []
    assert tree.loops == []
    assert sorted(tree.order) == sorted(p.name for p in pat.panels)
    assert tree.base == pat.panels_of(PanelKind.PANEL)[0].name


def test_stages_in_folding_order():
    assert build_tree(rsc()).stages == ["body", "joint", "minor", "major"]
    assert build_tree(rte()).stages == ["body", "joint", "minor", "tuck", "major"]
    tree = build_tree(rte())
    assert tree.hinges["tuck_top"].stage == "tuck"
    assert tree.hinges["lid_top"].stage == "major"
    assert tree.hinges["panel_2_dust_top"].stage == "minor"


def test_stage_fractions():
    tree = build_tree(rsc())
    fr = stage_fractions(tree, 0.5)
    assert fr["width_1"] == 1 and fr["glue_tab"] == 1
    assert fr["width_1_top"] == 0 and fr["length_1_top"] == 0
    fr = stage_fractions(tree, 0.625)  # halfway through the minor flaps
    assert fr["width_1_top"] == approx(0.5) and fr["length_2_top"] == 0
    assert set(stage_fractions(tree, 0.3, sequential=False).values()) == {0.3}


@pytest.mark.parametrize("pat", [rsc(), rte()])
@pytest.mark.parametrize("f", [0.0, 0.2, 0.55, 0.9, 1.0])
def test_creases_stay_joined(pat, f):
    """Both panels of every crease put the crease line in the same place."""
    tf = transforms(build_tree(pat), f)
    for e in pat.edges_of(LineType.CREASE):
        a, b = e.panels
        for p in (e.start, e.end):
            assert tf[a].apply(p) == approx(tf[b].apply(p), abs=1e-9)


def test_flat_at_zero():
    pat = rsc()
    folded = fold(pat, 0.0)
    for fp in folded.panels.values():
        assert fp.transform.close_to(Rigid())
        assert (fp.z0, fp.z1) == approx((-2.0, 2.0))  # centred, T = 4


def test_valley_folds_towards_viewer_mountain_away():
    # FEFCO is drawn from the inside with valleys, ECMA from the outside with
    # mountains; both must fold the walls the same way, inward
    f1 = fold(rsc(), 1.0)
    assert f1["width_1"].normal == approx((-1.0, 0.0, 0.0), abs=1e-12)
    assert min(p[2] for p in f1["width_1"].mid_points()) == approx(0.0, abs=1e-9)
    assert max(p[2] for p in f1["width_1"].mid_points()) > 100  # rises to +z
    f2 = fold(rte(), 1.0)
    assert max(p[2] for p in f2["panel_2"].mid_points()) == approx(0.0, abs=1e-9)
    assert min(p[2] for p in f2["panel_2"].mid_points()) < -10  # sinks to -z
    # either way the box closes on the side the walls went
    assert f1["length_2"].normal == approx((0.0, 0.0, -1.0), abs=1e-12)
    assert f2["panel_3"].normal == approx((0.0, 0.0, -1.0), abs=1e-12)


def test_fully_folded_wall_positions_0201():
    pat = rsc()
    Lp, Wp, Hp = (pat.metadata["score_to_score"][k] for k in ("length", "width", "height"))
    f = fold(pat, 1.0)
    # length_1 stays on the blank; width_1 stands at x = Lp, length_2 at z = Wp
    xs = [p[0] for p in f["width_1"].mid_points()]
    assert xs == approx([Lp] * len(xs))
    zs = [p[2] for p in f["length_2"].mid_points()]
    assert zs == approx([Wp] * len(zs))
    xs2 = [p[0] for p in f["width_2"].mid_points()]
    assert xs2 == approx([0.0] * len(xs2), abs=1e-9)
    # flaps lie in the planes of the flap creases, offset by their layer
    top_y = pat.metadata["flap_length"] + Hp
    assert f["width_1_top"].interval((0, 1, 0)) == approx((top_y - 4, top_y))  # inner
    assert f["length_1_top"].interval((0, 1, 0)) == approx((top_y, top_y + 4))  # outer


# Closed box -------------------------------------------------------------------


@pytest.mark.parametrize("dims,T", [((300, 200, 150), 4), ((400, 300, 250), 7),
                                    ((120, 110, 80), 3)])
@pytest.mark.parametrize("kw", [{}, {"joint_side": "outside"}, {"flap_gap": 3.0}])
def test_0201_closes_to_inside_dimensions(dims, T, kw):
    L, W, H = dims
    pat = get_style("0201")(L, W, H, T, **kw)
    rep = check(pat)
    assert rep["issues"] == []
    # base length_1: x runs along L, y along H, z across W
    assert rep["inside"] == approx({"x": L, "y": H, "z": W})
    (j,) = rep["joints"]
    assert j["target"] == "width_2"
    assert j["side"] == kw.get("joint_side", "inside")
    assert j["gap"] == approx(pat.metadata["joint"]["gap"])
    assert j["overlap"] == approx(pat.metadata["joint"]["glue_flap_width"] - j["gap"])
    assert j["mid_separation"] == approx(T)
    assert j["slab_clearance"] == approx(0.0, abs=1e-9)
    outer = [g for g in rep["flap_gaps"] if g["role"] == "outer"]
    assert len(outer) == 2
    for g in outer:
        assert g["gap"] == approx(kw.get("flap_gap", 0.0), abs=1e-9)


def test_0201_joint_on_width_panel():
    rep = check(rsc(joint_panel="width"))
    assert rep["inside"] == approx({"x": 200, "y": 150, "z": 300})
    assert rep["joints"][0]["target"] == "length_2"
    assert [g["gap"] for g in rep["flap_gaps"] if g["role"] == "outer"] == approx([0, 0], abs=1e-9)


def test_0201_inside_tab_meets_inner_flaps():
    """Known and expected: an inside tab running the full depth sits where
    the free panel's inner flaps fold. Volume checked by hand: overlap is T
    thick, from the joint gap to where the tab's taper clears T."""
    rep = check(rsc())
    T, G, t, jg = 4.0, 32.0, 10.0, 3.0
    u1 = T * G / t
    area = T * (u1 - jg) - t / G * (u1 ** 2 - jg ** 2) / 2
    vols = {frozenset((a, b)): v for a, b, v in rep["interferences"]}
    assert set(vols) == {frozenset(("glue_tab", "width_2_top")),
                         frozenset(("glue_tab", "width_2_bottom"))}
    for v in vols.values():
        assert v == approx(area * T, rel=1e-9)


def test_0201_outside_tab_is_clean():
    assert check(rsc(joint_side="outside"))["interferences"] == []


@pytest.mark.parametrize("dims", ["crease", "inside"])
def test_rte_closes(dims):
    A, B, H, T = 60, 30, 120, 0.5
    pat = get_style("A20.20.03.01")(A, B, H, T, dimensions=dims)
    rep = check(pat)
    assert rep["issues"] == []
    # crease dimensions are mid-plane to mid-plane, so one caliper less inside
    less = T if dims == "crease" else 0.0
    assert rep["inside"] == approx({"x": A - less, "y": H - less, "z": B - less})
    tucks = {t["tuck"]: t for t in rep["tucks"]}
    assert tucks["tuck_top"]["wall"] == "panel_3"
    assert tucks["tuck_bottom"]["wall"] == "panel_1"
    for t in tucks.values():
        assert t["side"] == "inside"
        assert t["wall_clearance"] == approx(0.0, abs=1e-9)  # lies against the wall
        assert len(t["dust"]) == 2
        for v in t["dust"].values():
            assert v == approx(T / 2)  # dust flaps stay inside the tuck
    dust = [g for g in rep["flap_gaps"] if g["role"] == "dust"]
    assert len(dust) == 2 and all(g["gap"] > 0 for g in dust)
    (j,) = rep["joints"]
    assert j["target"] == "panel_4" and j["side"] == "inside"
    assert j["gap"] == approx(T)


def test_rte_seam_clearance_clears_the_glue_flap():
    """The 2026-11-28 default (2T tuck clearance on the seam side) removes
    the bottom tuck / glue flap overlap the first fold check found; what is
    left is the glue flap's end under panel 4's top dust flap, classified
    as expected (inside glue tab under the flaps of its target panel)."""
    for dims in ((60, 30, 120, 0.5), (300, 200, 150, 4), (100, 40, 150, 0.6)):
        rep = check(get_style("A20.20.03.01")(*dims))
        assert rep["ok"]
        bad, ok = split_interferences(rep)
        assert bad == []
        assert {frozenset(r[:2]) for r in ok} <= {frozenset(("glue_flap", "panel_4_dust_top"))}
    # the old T clearance on both sides brings the overlap back, unexpected
    rep = check(rte(tuck_seam_clearance=0.5))
    bad, _ = split_interferences(rep)
    assert [frozenset((a, b)) for a, b, _ in bad] == [frozenset(("glue_flap", "tuck_bottom"))]
    assert bad[0][2] == approx(1.18, abs=0.01)
    assert not rep["ok"]
    assert "check: PROBLEMS" in format_report(rep)
    assert any(s.startswith("INTERFERENCE glue_flap / tuck_bottom") for s in format_report(rep))


def test_0201_inside_tab_overlap_is_expected():
    rep = check(rsc())
    assert rep["ok"]
    bad, ok = split_interferences(rep)
    assert bad == []
    assert {frozenset(r[:2]) for r in ok} == {frozenset(("glue_tab", "width_2_top")),
                                              frozenset(("glue_tab", "width_2_bottom"))}
    assert all("glued to" in r[3] for r in ok)
    lines = format_report(rep)
    assert sum(s.startswith("expected overlap glue_tab") for s in lines) == 2
    assert lines[-1] == "check: OK"


def test_expected_overlaps_from_metadata():
    pat = rte(tuck_seam_clearance=0.5)
    pat.metadata["expected_overlaps"] = [["tuck_bottom", "glue_flap", "test reason"]]
    rep = check(pat)
    assert rep["ok"]
    assert any(r[3] == "test reason" for r in split_interferences(rep)[1])


def test_old_dust_clearance_hits_the_tuck():
    rep = check(rte(dust_flap_tuck_clearance=0.5))  # the pre-milestone-6 layout
    for t in rep["tucks"]:
        assert all(v == approx(-0.25) for v in t["dust"].values())


def test_report_lines():
    lines = format_report(check(rsc()))
    assert lines[0].startswith("FEFCO 0201")
    assert any("joint glue_tab -> width_2 (inside): gap 3.00" in s for s in lines)


# Odd graphs -------------------------------------------------------------------


def _sheet(creases, extra_panels=()):
    panels = [Panel("a", PanelKind.PANEL, rect(0, 0, 10, 10)),
              Panel("b", PanelKind.PANEL, rect(10, 0, 20, 10)),
              Panel("c", PanelKind.PANEL, rect(10, 10, 20, 20)),
              Panel("d", PanelKind.PANEL, rect(0, 10, 10, 20)), *extra_panels]
    edges = [Edge(p, q, LineType.CREASE, Fold.VALLEY, 90.0, EdgeRole.PANEL_CREASE, names)
             for p, q, names in creases]
    return FlatPattern("test", panels, edges, {"board_thickness": 1.0})


def test_conflicting_loop_is_flagged():
    # four panels round one vertex, each crease folded 90 degrees: impossible
    pat = _sheet([((10, 0), (10, 10), ("a", "b")), ((10, 10), (20, 10), ("b", "c")),
                  ((10, 10), (10, 20), ("c", "d")), ((0, 10), (10, 10), ("d", "a"))])
    tree = build_tree(pat)
    assert len(tree.loops) == 1
    assert any("conflicts" in s for s in tree.issues)


def test_consistent_loop_passes():
    # one crease split in two pieces (say, by a cut-out): a loop, but consistent
    pat = _sheet([((10, 0), (10, 4), ("a", "b")), ((10, 6), (10, 10), ("a", "b")),
                  ((10, 10), (20, 10), ("b", "c")), ((0, 10), (10, 10), ("a", "d"))])
    tree = build_tree(pat)
    assert len(tree.loops) == 1 and tree.issues == []


def test_unknown_and_unreached_panels():
    pat = _sheet([((10, 0), (10, 10), ("a", "b")), ((10, 10), (20, 10), ("b", "zz"))])
    tree = build_tree(pat)
    assert any("unknown" in s for s in tree.issues)
    assert any("not joined" in s and "'c'" in s and "'d'" in s for s in tree.issues)
    f = fold(pat, 1.0)  # unreached panels stay flat
    assert f["c"].transform.close_to(Rigid())


def test_intersection_volume_of_crossing_slabs():
    # two flat 10 x 10 x 1 slabs, one rotated 90 degrees about x = 5:
    # they cross in a 1 x 1 x 10 bar only if the rotated one is centred
    pat = _sheet([])
    f = fold(pat, 0.0)
    a = f["a"]
    import dataclasses
    rot = Rigid.rotation((5.0, 0.0), (0.0, 1.0, 0.0), math.pi / 2)
    b = dataclasses.replace(f["a"], transform=rot)
    assert intersection_volume(a, b) == approx(1.0 * 1.0 * 10.0)
    assert interferences(f) == []  # flat, side by side: touching only


def test_nonconvex_panel_is_triangulated():
    L = Panel("l", PanelKind.PANEL, [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)])
    pat = FlatPattern("t", [L], [], {"board_thickness": 2.0})
    f = fold(pat, 0.0)
    assert intersection_volume(f["l"], f["l"]) == approx(L.area * 2.0)
