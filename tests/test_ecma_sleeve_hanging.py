"""ECMA A01.01.00.00 sleeve and A20.21.03.03 tuck end carton with a
hanging tab (euro slot)."""

import math

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, fold, get_style
from freecad.paperfold.core.pattern import loop_area

SIZES = [(60, 30, 120, 0.5), (100, 40, 150, 0.6), (40, 40, 80, 0.4), (200, 80, 260, 0.8)]


@pytest.mark.parametrize("A,B,H,T", SIZES)
def test_sleeve(A, B, H, T):
    p = get_style("A01.01.00.00")(A, B, H, T)
    G = min(15.0, B / 2)
    assert p.blank_size == approx((2 * A + 2 * B - T + G, H))
    assert p.counts() == {"cut": 6, "crease": 4, "perforation": 0}
    rep = fold.check(p)
    assert fold.is_ok(rep), fold.format_report(rep)
    ins = rep["inside"]
    # crease dimensions: one caliper less inside; the tube is H long
    assert sorted((ins["x"], ins["z"])) == approx(sorted((A - T, B - T)))
    assert ins["y"] == approx(H)
    (j,) = rep["joints"]
    assert j["target"] == "panel_4" and j["side"] == "inside" and j["gap"] == approx(T)
    inside = get_style("A01.01.00.00")(A, B, H, T, dimensions="inside")
    ins = fold.check(inside)["inside"]
    assert sorted((ins["x"], ins["z"])) == approx(sorted((A, B)))


def test_sleeve_panel_order_as_drawn():
    # p. 19: B, A, B, A from the left, glue flap on the right hand A panel
    p = get_style("A01.01.00.00")(60, 30, 120, 0.5)
    xs = [p.panel(f"panel_{k}").bbox[0] for k in (4, 3, 2, 1)]
    assert xs == sorted(xs)
    assert p.panel("glue_flap").bbox[0] == approx(p.panel("panel_1").bbox[2])
    assert p.panel("panel_1").width == approx(60) and p.panel("panel_2").width == approx(30)


def euro_area(L, w, d):
    w2, R = w / 2, d / 2
    stadium = (L - w) * w + math.pi * w2 * w2
    band = 2 * (w2 * math.sqrt(R * R - w2 * w2) + R * R * math.asin(w2 / R))
    return stadium + math.pi * R * R - band


@pytest.mark.parametrize("A,B,H,T", SIZES)
def test_hanging_tab_double(A, B, H, T):
    g = get_style("A20.21.03.03")
    p = g(A, B, H, T)
    rte = get_style("A20.20.03.01")(A, B, H, T)
    h, clr = 35.0, T
    loops = [lp for lp in p.cut_loop_edges()]
    assert len(loops) == 3  # outline + two euro slots
    slot = euro_area(30, 7, 12)
    areas = sorted(abs(loop_area(lp)) for lp in loops)
    assert areas[0] == approx(slot) and areas[1] == approx(slot)
    # the blank is the reverse tuck carton plus the tab, minus the slots
    assert p.blank_area() == approx(rte.blank_area() + A * (2 * h - clr) - 2 * slot)
    # slots mirror about the fold crease
    m = p.metadata
    yt = H + T
    yf = yt + h
    cy = sorted(sum(e.start[1] for e in lp) / len(lp) for lp in loops[1:])
    assert (cy[0] + cy[1]) / 2 == approx(yf, abs=1e-6)
    assert m["header"]["back_height"] == approx(h - clr)
    root = next(e for e in p.edges if e.panels == ("panel_3", "header"))
    assert root.angle == 0.0 and root.line_type is LineType.CREASE
    rep = fold.check(p)
    assert fold.is_ok(rep), fold.format_report(rep)


def test_hanging_tab_folds_behind_and_clears_lid():
    g = get_style("A20.21.03.03")
    f = fold.fold(g(60, 30, 120, 0.5), 1.0)
    hd, hb = f["header"], f["header_back"]
    n = hd.normal
    c = fold._dot(fold.box_centre(f), n)
    # the folded half is one caliper nearer the carton's centre than the tab
    assert abs(sum(hb.interval(n)) / 2 - c) < abs(sum(hd.interval(n)) / 2 - c)
    assert abs(sum(hb.interval(n)) / 2 - sum(hd.interval(n)) / 2) == approx(0.5)
    # negative control: no fold-back clearance runs the folded half into the lid
    bad = fold.check(g(60, 30, 120, 0.5, header_fold_clearance=0))
    assert not fold.is_ok(bad)
    assert any({"lid_top", "header_back"} == {a, b} for a, b, v in bad["interferences"])


def test_hanging_tab_options():
    g = get_style("A20.21.03.03")
    single = g(60, 30, 120, 0.5, header_walls="single")
    assert len(single.cut_loop_edges()) == 2
    assert not any("header_back" in e.panels for e in single.edges)
    assert fold.is_ok(fold.check(single))
    plain = g(60, 30, 120, 0.5, euro_slot="no")
    assert len(plain.cut_loop_edges()) == 1
    with pytest.raises(ValueError):
        g(60, 30, 120, 0.5, euro_slot_length=59)
    with pytest.raises(ValueError):
        g(60, 30, 120, 0.5, euro_slot_hole=6)
    with pytest.raises(ValueError):
        g(60, 30, 120, 0.5, header_height=10)  # no room for the slot
    with pytest.raises(ValueError):
        g(60, 30, 120, 0.5, header_walls="triple")
    # every reverse tuck end keyword passes through
    p = g(60, 30, 120, 0.5, tuck_length=12, grain="vertical")
    assert p.metadata["params"]["tuck_length"] == 12 and p.metadata["grain"]
