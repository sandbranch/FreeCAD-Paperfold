import json
import math
import pathlib

import pytest

from freecad.paperfold.core import (
    EdgeRole,
    Fold,
    LineType,
    PanelKind,
    get_style,
)
from freecad.paperfold.core.pattern import polygon_area
from freecad.paperfold.core.styles import fefco_0201
from freecad.paperfold.core.svg import to_svg

L, W, H, T = 300.0, 200.0, 150.0, 4.0


@pytest.fixture
def rsc():
    return fefco_0201.generate(L, W, H, T)


def approx(x):
    return pytest.approx(x, abs=1e-9)


# Panel dimensions ---------------------------------------------------------


def test_panel_order_and_score_to_score_sizes(rsc):
    names = [p.name for p in rsc.panels_of(PanelKind.PANEL)]
    assert names == ["length_1", "width_1", "length_2", "width_2"]
    assert rsc.panel("length_1").width == approx(L + T)
    assert rsc.panel("width_1").width == approx(W + T)
    assert rsc.panel("length_2").width == approx(L + T)
    # free end panel is shortened by the manufacturer's joint gap
    assert rsc.panel("width_2").width == approx(W + T - 3.0)
    for p in rsc.panels_of(PanelKind.PANEL):
        assert p.height == approx(H + 2 * T)


def test_blank_size(rsc):
    G = fefco_0201.DEFAULT_GLUE_FLAP_WIDTH
    w, h = rsc.blank_size
    assert w == approx(G + 2 * (L + T) + 2 * (W + T) - 3.0)
    assert h == approx((H + 2 * T) + (W + T))


def test_joint_on_width_panel():
    p = fefco_0201.generate(L, W, H, T, joint_panel="width")
    names = [x.name for x in p.panels_of(PanelKind.PANEL)]
    assert names == ["width_1", "length_1", "width_2", "length_2"]
    assert p.panel("length_2").width == approx(L + T - 3.0)


# Flaps ----------------------------------------------------------------------


def test_eight_flaps_all_same_length_half_width(rsc):
    flaps = rsc.panels_of(PanelKind.FLAP)
    assert len(flaps) == 8
    for f in flaps:
        # half the score-to-score width: outer flaps meet in the centre
        assert f.height == approx((W + T) / 2)
    outer = [f for f in flaps if f.metadata["role"] == "outer"]
    assert {f.metadata["parent"] for f in outer} == {"length_1", "length_2"}
    # two outer flaps on one closure exactly span the inside width plus
    # one caliper (wall mid-plane to wall mid-plane): they meet, no overlap
    assert sum(f.height for f in outer if f.metadata["closure"] == "top") == approx(W + T)


def test_flap_gap_shortens_flaps():
    p = fefco_0201.generate(L, W, H, T, flap_gap=4.0)
    f = p.panel("length_1_top")
    assert 2 * f.height + 4.0 == approx(W + T)


def test_flap_widths_lose_half_a_slot_per_crease(rsc):
    s = T
    assert rsc.panel("length_1_top").width == approx(L + T - s)  # joint + crease
    assert rsc.panel("width_1_top").width == approx(W + T - s)
    assert rsc.panel("width_2_top").width == approx(W + T - 3.0 - s / 2)  # free end


# Glue flap --------------------------------------------------------------------


def test_glue_tab(rsc):
    (tab,) = rsc.panels_of(PanelKind.GLUE_TAB)
    assert tab.width == approx(fefco_0201.DEFAULT_GLUE_FLAP_WIDTH)
    assert tab.height == approx(H + 2 * T)  # spans the body depth only
    x0, _, x1, _ = tab.bbox
    assert x1 == approx(0.0) and x0 < 0  # attached left of the first panel
    (crease,) = [e for e in rsc.edges if e.role is EdgeRole.JOINT_CREASE]
    assert crease.panels == ("glue_tab", "length_1")
    assert crease.fold is Fold.VALLEY  # inside joint, viewed from inside
    assert crease.length == approx(H + 2 * T)


def test_outside_joint_still_folds_inward():
    # An outside tab turns round the outer corner of the case, the same
    # way as the walls; a mountain crease would fold it away from the case
    # (found with the fold preview, milestone 6).
    p = fefco_0201.generate(L, W, H, T, joint_side="outside")
    (crease,) = [e for e in p.edges if e.role is EdgeRole.JOINT_CREASE]
    assert crease.fold is Fold.VALLEY
    assert crease.fefco_code() == "CI"
    assert p.panel("glue_tab").metadata["side"] == "outside"


# Outline ----------------------------------------------------------------------


def test_cuts_form_one_closed_loop(rsc):
    loops = rsc.cut_loops()
    assert len(loops) == 1
    loop = loops[0]
    assert loop[0] == pytest.approx(loop[-1])


def test_panels_tile_the_outline(rsc):
    outline = rsc.metadata["outline"]
    area = polygon_area(outline)
    assert area > 0  # counter-clockwise
    assert sum(p.area for p in rsc.panels) == pytest.approx(area)
    assert all(p.area > 0 for p in rsc.panels)


# Line types -------------------------------------------------------------------


def test_line_type_counts(rsc):
    counts = rsc.counts()
    # 4 + 4 flap creases, 3 panel creases, 1 joint crease
    assert counts["crease"] == 12
    assert counts["perforation"] == 0
    # outline: 8 flap ends + right edge + 3 glue tab edges = 12;
    # slots: per closure a half slot at the joint (2) and 3 full slots (3
    # each) = 11, two closures = 22
    assert counts["cut"] == 34
    codes = [e.fefco_code() for e in rsc.edges]
    assert codes.count("CL") == 12
    assert codes.count("SC") == 22
    assert codes.count("CI") == 12


def test_all_creases_fold_inward_90(rsc):
    for e in rsc.edges_of(LineType.CREASE):
        assert e.fold is Fold.VALLEY
        assert e.angle == 90.0
        assert len(e.panels) == 2


def test_crease_lengths(rsc):
    flap = [e for e in rsc.edges if e.role is EdgeRole.FLAP_CREASE]
    panel = [e for e in rsc.edges if e.role is EdgeRole.PANEL_CREASE]
    assert len(flap) == 8 and len(panel) == 3
    for e in panel:
        assert e.length == approx(H + 2 * T)


# Thickness allowances -----------------------------------------------------------


@pytest.mark.parametrize("t", [1.6, 3.2, 4.8, 7.0])
def test_default_allowances_scale_with_thickness(t):
    p = fefco_0201.generate(L, W, H, t)
    a = p.metadata["allowances"]
    assert a == {"length": approx(t), "width": approx(t), "height": approx(2 * t)}
    assert p.metadata["score_to_score"]["height"] == approx(H + 2 * t)


def test_explicit_allowances_override():
    p = fefco_0201.generate(
        L, W, H, T, length_allowance=5, width_allowance=6, height_allowance=9,
        slot_width=8, joint_gap=0,
    )
    assert p.panel("length_1").width == approx(L + 5)
    assert p.panel("width_2").width == approx(W + 6)
    assert p.panel("length_1").height == approx(H + 9)
    assert p.panel("width_1_top").width == approx(W + 6 - 8)
    assert p.panel("width_1_top").height == approx((W + 6) / 2)


def test_converter_table_values_reproduced():
    # Atlantic Packaging table, C flute: subtract 3/16, 3/16, 3/8 in from
    # score-to-score to get inside size. 12 x 5 x 8 in box measures
    # 12 3/16, 5 3/16, 8 3/8 score to score.
    inch = 25.4
    p = fefco_0201.generate(12 * inch, 5 * inch, 8 * inch, 3 / 16 * inch, joint_gap=0)
    sts = p.metadata["score_to_score"]
    assert sts["length"] == approx((12 + 3 / 16) * inch)
    assert sts["width"] == approx((5 + 3 / 16) * inch)
    assert sts["height"] == approx((8 + 3 / 8) * inch)


# Validation and plumbing ----------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs",
    [
        {"length": 0},
        {"board_thickness": -1},
        {"slot_width": 0},
        {"flap_gap": W + T},
        {"joint_panel": "side"},
        {"glue_tab_taper": 1000},
    ],
)
def test_rejects_bad_input(kwargs):
    args = {"length": L, "width": W, "height": H, "board_thickness": T}
    args.update(kwargs)
    with pytest.raises(ValueError):
        fefco_0201.generate(**args)


def test_registry_and_metadata(rsc):
    assert get_style("0201") is fefco_0201.generate
    assert get_style("FEFCO 0201") is fefco_0201.generate
    with pytest.raises(KeyError):
        get_style("0999")
    assert rsc.metadata["viewed_from"] == "inside"
    assert rsc.metadata["units"] == "mm"
    json.dumps(rsc.to_dict())  # plain data all the way down


def test_svg_preview(rsc):
    svg = to_svg(rsc)
    assert svg.startswith("<svg")
    assert svg.count("<line") == len(rsc.edges)
    assert svg.count("<polygon") == len(rsc.panels)


def test_core_never_imports_freecad():
    core = pathlib.Path(__file__).parents[1] / "freecad" / "paperfold" / "core"
    for src in core.rglob("*.py"):
        text = src.read_text(encoding="utf-8")
        for bad in ("import FreeCAD", "import FreeCADGui", "import Part", "from FreeCAD"):
            assert bad not in text, f"{src} imports FreeCAD"


def test_no_dashes_in_sources():
    root = pathlib.Path(__file__).parents[1]
    files = [p for p in root.rglob("*") if p.suffix in (".py", ".FCMacro", ".svg", ".ui")
             and not ({".git", ".refs", "renders"} & set(p.parts))
             and not any(part.startswith(".venv") for part in p.parts)]
    for src in files + list(root.glob("*.md")):
        if "CLAUDE.md" in src.name:
            continue  # the original plan predates this rule
        text = src.read_text(encoding="utf-8")
        assert chr(0x2014) not in text and chr(0x2013) not in text, src
