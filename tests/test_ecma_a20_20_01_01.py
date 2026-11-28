"""ECMA A20.20.01.01 straight tuck end: both tucks on panel 1."""

import pytest
from pytest import approx

from freecad.paperfold.core import PanelKind, get_style
from freecad.paperfold.core.fold import check, split_interferences

A, B, H, T = 60.0, 30.0, 120.0, 0.5


@pytest.fixture
def ste():
    return get_style("A20.20.01.01")(A, B, H, T)


def test_code_and_metadata(ste):
    assert ste.style == "ECMA A20.20.01.01"
    assert ste.metadata["former_code"] == "A2320"
    assert ste.metadata["viewed_from"] == "outside"


def test_both_lids_on_panel_1(ste):
    assert ste.panel("lid_top").metadata["parent"] == "panel_1"
    assert ste.panel("lid_bottom").metadata["parent"] == "panel_1"
    x0, _, x1, _ = ste.panel("panel_1").bbox
    for lid in ("lid_top", "lid_bottom"):
        bx0, _, bx1, _ = ste.panel(lid).bbox
        assert (bx0, bx1) == approx((x0, x1))
    # the tucks are the same shape, mirrored top to bottom
    t, b = ste.panel("tuck_top"), ste.panel("tuck_bottom")
    assert (t.width, t.height) == approx((b.width, b.height))
    assert t.bbox[0] == approx(b.bbox[0]) and t.bbox[2] == approx(b.bbox[2])


def test_dust_flaps_slant_towards_panel_3(ste):
    x2 = ste.panel("panel_3").bbox[0]
    x3 = ste.panel("panel_3").bbox[2]
    for where in ("top", "bottom"):
        p2 = ste.panel(f"panel_2_dust_{where}")
        p4 = ste.panel(f"panel_4_dust_{where}")
        # 2T relief on the side facing panel 3, T on the other
        assert x2 - p2.bbox[2] == approx(2 * T)
        assert p4.bbox[0] - x3 == approx(2 * T)


def test_outline_closes_and_tiles(ste):
    assert len(ste.cut_loops()) == 1
    assert sum(p.area for p in ste.panels) == approx(ste.outline_area(), rel=1e-2)
    assert ste.counts() == {"cut": 44, "crease": 12, "perforation": 0}
    assert len(ste.panels_of(PanelKind.FLAP)) == 8


@pytest.mark.parametrize("dims", [(60, 30, 120, 0.5), (300, 200, 150, 4), (100, 40, 150, 0.6)])
def test_closes_with_both_tucks_in_panel_3(dims):
    rep = check(get_style("A20.20.01.01")(*dims))
    assert rep["ok"]
    t = dims[3]
    assert rep["inside"] == approx({"x": dims[0] - t, "y": dims[2] - t, "z": dims[1] - t})
    for tk in rep["tucks"]:
        assert tk["wall"] == "panel_3" and tk["side"] == "inside"
        assert tk["wall_clearance"] == approx(0.0, abs=1e-9)
        assert all(v == approx(t / 2) for v in tk["dust"].values())
    bad, ok = split_interferences(rep)
    assert bad == []
    assert {frozenset(r[:2]) for r in ok} <= {
        frozenset(("glue_flap", "panel_4_dust_top")),
        frozenset(("glue_flap", "panel_4_dust_bottom"))}


def test_reverse_tuck_unchanged_by_the_refactor():
    p = get_style("A20.20.03.01")(A, B, H, T)
    assert p.panel("lid_bottom").metadata["parent"] == "panel_3"
    assert p.counts() == {"cut": 46, "crease": 12, "perforation": 0}
