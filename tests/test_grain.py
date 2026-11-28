"""Grain (ECMA fibre / machine direction) on ECMA cartons and in exports."""

import pytest
from pytest import approx

from freecad.paperfold.core import get_style
from freecad.paperfold.core.export import (
    GRAIN_LAYER, grain_arrow, read_cff2, read_dxf_entities, to_cff2, to_dxf, to_svg,
)


def rte(**kw):
    return get_style("A20.20.03.01")(60, 30, 120, 0.5, **kw)


def test_default_is_unspecified_and_draws_nothing():
    p = rte()
    assert p.metadata["grain"] is None and p.metadata["params"]["grain"] == "unspecified"
    assert grain_arrow(p) == []
    assert GRAIN_LAYER not in to_dxf(p) and GRAIN_LAYER not in to_svg(p)
    assert ",46," not in to_cff2(p)


@pytest.mark.parametrize("code", ["A20.20.03.01", "A20.20.01.01"])
@pytest.mark.parametrize("way,axis", [("vertical", "y"), ("horizontal", "x")])
def test_grain_metadata(code, way, axis):
    p = get_style(code)(60, 30, 120, 0.5, grain=way)
    assert p.metadata["grain"]["axis"] == axis and p.metadata["grain"]["kind"] == "MD"


def test_arrow_is_double_headed_on_the_first_wall():
    p = rte(grain="vertical")
    segs = grain_arrow(p)
    assert len(segs) == 5
    (a, b) = segs[0]
    assert a[0] == approx(b[0])  # vertical shaft
    x0, y0, x1, y1 = p.panel("panel_1").bbox
    assert x0 < a[0] < x1 and y0 < a[1] < b[1] < y1
    ends = {seg[0] for seg in segs[1:]}
    assert ends == {a, b}  # heads at both ends


def test_exports_carry_the_grain():
    p = rte(grain="vertical")
    dxf = to_dxf(p)
    grain_lines = [e for e in read_dxf_entities(dxf) if e.get("layer") == GRAIN_LAYER]
    assert len(grain_lines) == 5
    assert "grain (MD) vertical on this drawing" in dxf
    svg = to_svg(p)
    assert 'data-grain="MD"' in svg and 'data-axis="y"' in svg
    c = read_cff2(to_cff2(p))
    arrows = [r for r in c["lines"] if r["line_type"] == 46]
    assert len(arrows) == 1 and arrows[0]["aux"] == 3  # 46/3: heads both ends
    assert "Grain : MD vertical" in to_cff2(p)


def test_mirroring_keeps_the_axis():
    p = rte(grain="horizontal")
    svg = to_svg(p, face="inside")
    assert 'data-axis="x"' in svg


def test_rejects_unknown_grain():
    with pytest.raises(ValueError):
        rte(grain="diagonal")


FEFCO = ["0200", "0201", "0203", "0320", "0409", "0410", "0427", "0711"]


@pytest.mark.parametrize("code", FEFCO)
def test_fefco_flute_direction(code):
    p = get_style(code)(300, 200, 150, 4)
    assert p.metadata["grain"] is None
    assert p.metadata["params"]["flute_direction"] == "unspecified"
    p = get_style(code)(300, 200, 150, 4, flute_direction="vertical")
    assert p.metadata["grain"] == {"axis": "y", "kind": "FD", "label": "flute direction"}
    assert len(grain_arrow(p)) == 5
    with pytest.raises(ValueError):
        get_style(code)(300, 200, 150, 4, flute_direction="sideways")


def test_fefco_exports_say_fd():
    p = get_style("0201")(300, 200, 150, 4, flute_direction="horizontal")
    assert "grain (FD) horizontal on this drawing" in to_dxf(p)
    assert 'data-grain="FD"' in to_svg(p)
    cff = to_cff2(p)
    assert "Grain : FD horizontal" in cff
    assert len([r for r in read_cff2(cff)["lines"] if r["line_type"] == 46]) == 1


@pytest.mark.parametrize("code", ["B40.20.00.00", "A60.20.00.03"])
def test_new_ecma_styles_take_grain(code):
    p = get_style(code)(60, 30, 120, 0.5, grain="vertical")
    assert p.metadata["grain"]["kind"] == "MD"
