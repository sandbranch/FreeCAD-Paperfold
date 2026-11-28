import json
import math

import pytest

from freecad.paperfold.core import EdgeRole, Fold, LineType, PanelKind, get_style
from freecad.paperfold.core.pattern import Edge, loop_area
from freecad.paperfold.core.styles import ecma_a20_20_03_01 as rte
from freecad.paperfold.core.svg import to_svg

A, B, H, T = 60.0, 30.0, 120.0, 0.5


@pytest.fixture
def box():
    return rte.generate(A, B, H, T)


def approx(x):
    return pytest.approx(x, abs=1e-9)


# Code, registry, conventions --------------------------------------------------


def test_registry_and_metadata(box):
    assert get_style("A20.20.03.01") is rte.generate
    assert get_style("ECMA A20.20.03.01") is rte.generate
    assert box.style == "ECMA A20.20.03.01"
    assert box.metadata["former_code"] == "A2120"
    # ECMA drawings are printed side up, i.e. viewed from the outside
    assert box.metadata["viewed_from"] == "outside"
    assert box.metadata["dimensions"] == "crease"
    json.dumps(box.to_dict())


def test_panels_numbered_from_glue_seam(box):
    body = box.panels_of(PanelKind.PANEL)
    assert [p.name for p in body] == ["panel_1", "panel_2", "panel_3", "panel_4"]
    assert [p.metadata["side"] for p in body] == ["A", "B", "A", "B"]
    (glue,) = box.panels_of(PanelKind.GLUE_TAB)
    assert glue.metadata["attached_to"] == "panel_1"
    (joint,) = [e for e in box.edges if e.role is EdgeRole.JOINT_CREASE]
    assert joint.panels == ("glue_flap", "panel_1")


def test_code_positions_tuck_panels(box):
    # A20.20.03.01: bottom tuck on panel 3, top tuck on panel 1
    assert box.panel("lid_top").metadata["parent"] == "panel_1"
    assert box.panel("lid_bottom").metadata["parent"] == "panel_3"
    assert box.panel("tuck_top").metadata["parent"] == "lid_top"
    assert box.panel("tuck_bottom").metadata["parent"] == "lid_bottom"
    dust = [p for p in box.panels if p.metadata.get("role") == "dust"]
    assert sorted((p.metadata["parent"], p.metadata["closure"]) for p in dust) == [
        ("panel_2", "bottom"), ("panel_2", "top"), ("panel_4", "bottom"), ("panel_4", "top"),
    ]


# Dimensions -------------------------------------------------------------------


def test_crease_centre_dimensions_are_panel_sizes(box):
    p1, p2, p3, p4 = (box.panel(f"panel_{k}") for k in range(1, 5))
    assert p1.width == approx(A) and p3.width == approx(A)
    assert p2.width == approx(B)
    assert p4.width == approx(B - T)  # joint gap at the free edge
    # H runs between the side (dust) flap creases
    tops = [e for e in box.edges if e.panels == ("panel_2", "panel_2_dust_top")]
    bots = [e for e in box.edges if e.panels == ("panel_2", "panel_2_dust_bottom")]
    assert tops[0].start[1] - bots[0].start[1] == approx(H)
    assert p2.height == approx(H)


def test_lid_hinges_parallel_to_A(box):
    for where, parent in (("top", "panel_1"), ("bottom", "panel_3")):
        (e,) = [e for e in box.edges if e.panels == (parent, f"lid_{where}")]
        assert e.start[1] == approx(e.end[1])  # horizontal, along the A panel
        assert e.length == approx(A)


def test_inside_dimensions_add_one_caliper():
    p = rte.generate(A, B, H, T, dimensions="inside")
    assert p.panel("panel_1").width == approx(A + T)
    assert p.panel("panel_2").width == approx(B + T)
    assert p.panel("panel_2").height == approx(H + T)
    assert p.metadata["crease_to_crease"] == {"A": A + T, "B": B + T, "H": H + T}


def test_lid_geometry(box):
    lid = box.panel("lid_top")
    assert lid.width == approx(A)
    assert lid.height == approx(B - T)  # tuck flap lies one caliper inside panel 3
    # the lid crease sits one caliper beyond the dust flap crease
    assert box.panel("panel_1").height == approx(H + 2 * T)
    tuck = box.panel("tuck_top")
    # T clearance on the plain side, 2T on the glue seam side (decided
    # 2026-11-28: the glue flap lies one caliper inside panel 4)
    assert tuck.width == approx(A - 3 * T)
    assert tuck.height == approx(box.metadata["tuck"]["length"])
    x0, _, x1, _ = lid.bbox
    assert tuck.bbox[0] - x0 == approx(2 * T)  # top lid: seam side at x0
    assert x1 - tuck.bbox[2] == approx(T)
    bl, bt = box.panel("lid_bottom"), box.panel("tuck_bottom")
    assert bt.bbox[0] - bl.bbox[0] == approx(T)
    assert bl.bbox[2] - bt.bbox[2] == approx(2 * T)  # bottom lid: seam side at x3


def test_tuck_seam_clearance_override(box):
    p = get_style("A20.20.03.01")(A, B, H, T, tuck_seam_clearance=T)
    assert p.panel("tuck_top").width == approx(A - 2 * T)
    assert p.metadata["params"]["tuck_seam_clearance"] == T
    assert box.metadata["params"]["tuck_seam_clearance"] == 2 * T


def test_dust_flaps_fit_between_walls(box):
    # T relief at the plain end, 2T at the end facing the tuck (which lies
    # one caliper inside that wall), so the hinge is B - 3T
    x1 = box.panel("panel_2").bbox[0]
    for name, left in (("panel_2_dust_top", T), ("panel_2_dust_bottom", 2 * T)):
        f = box.panel(name)
        assert f.width == approx(B - 3 * T)
        assert f.bbox[0] - x1 == approx(left)
        # two dust flaps from opposite walls must not meet across A
        assert 2 * f.height <= A - T + 1e-9
    free = box.panel("panel_4").bbox[2]
    f4 = box.panel("panel_4_dust_top")
    x0, _, x1, _ = f4.bbox
    assert x1 == approx(free)  # flush with free edge: plain end, joint gap T
    assert x1 - x0 == approx(B - 3 * T)  # same span once the joint gap closes
    b4 = box.panel("panel_4_dust_bottom")
    assert b4.bbox[2] == approx(free - T)  # tuck end: 2T from panel 1's crease
    assert b4.width == approx(B - 3 * T)


def test_dust_taper_faces_tuck_panel(box):
    # top: slanted edge on the side towards panel 3; bottom: towards panel 1
    def slant_side(name):
        f = box.panel(name)
        x0, y0, x1, y1 = f.bbox
        tip_y = y1 if f.metadata["closure"] == "top" else y0
        tip = [p for p in f.polygon if abs(p[1] - tip_y) < 1e-9]
        xs = sorted(p[0] for p in tip)
        return "left" if xs[0] > x0 + 1e-9 else "right"

    assert slant_side("panel_2_dust_top") == "right"  # panel 3 is to the right
    assert slant_side("panel_4_dust_top") == "left"  # panel 3 is to the left
    assert slant_side("panel_2_dust_bottom") == "left"  # panel 1 is to the left
    assert slant_side("panel_4_dust_bottom") == "right"  # glue seam, panel 1


# Outline and arcs -------------------------------------------------------------


def test_one_closed_cut_loop(box):
    loops = box.cut_loops()
    assert len(loops) == 1
    assert loops[0][0] == pytest.approx(loops[0][-1])


def test_tuck_corners_are_arcs(box):
    arcs = [e for e in box.edges if e.is_arc]
    assert len(arcs) == 4
    r = box.metadata["tuck"]["corner_radius"]
    for e in arcs:
        assert e.line_type is LineType.CUT
        assert e.radius == approx(r)
        assert e.sweep == approx(math.pi / 2)  # convex corners, outline is ccw
        assert e.length == approx(r * math.pi / 2)


def test_panels_tile_the_outline(box):
    exact = box.outline_area()
    assert exact > 0
    tiled = sum(p.area for p in box.panels)
    # panel polygons sample the arcs, so they fall short by a hair
    assert tiled == pytest.approx(exact, rel=1e-4)
    assert tiled < exact
    assert all(p.area > 0 for p in box.panels)


def test_no_corner_radius_gives_square_tuck():
    p = rte.generate(A, B, H, T, tuck_corner_radius=0)
    assert not any(e.is_arc for e in p.edges)
    assert sum(q.area for q in p.panels) == pytest.approx(p.outline_area())


def test_zero_lid_offset_puts_end_creases_in_line():
    p = rte.generate(A, B, H, T, lid_crease_offset=0)
    assert p.panel("panel_1").height == approx(H)
    assert len(p.cut_loops()) == 1
    assert sum(q.area for q in p.panels) == pytest.approx(p.outline_area(), rel=1e-4)


def test_joint_gap_smaller_than_clearance_leaves_corner_cut():
    p = rte.generate(A, B, H, T, joint_gap=0)
    f4 = p.panel("panel_4_dust_top")
    assert f4.bbox[2] == approx(p.panel("panel_4").bbox[2] - T)
    assert len(p.cut_loops()) == 1
    assert sum(q.area for q in p.panels) == pytest.approx(p.outline_area(), rel=1e-4)


# Line types -------------------------------------------------------------------


def test_creases_fold_inward_viewed_from_outside(box):
    creases = box.edges_of(LineType.CREASE)
    # 3 panel + 1 joint + 2 lids + 2 tucks + 4 dust flaps
    assert len(creases) == 12
    for e in creases:
        assert e.fold is Fold.MOUNTAIN
        assert e.angle == 90.0
        assert len(e.panels) == 2
        assert e.ecma_code() == "FL"
        assert e.fefco_code("outside") == "CI"  # inward bend, whatever the view


def test_counts(box):
    c = box.counts()
    # 46: panel 4's bottom dust flap stops short of the free edge (its tuck
    # side relief 2T exceeds the joint gap T), adding one step
    assert c == {"cut": 46, "crease": 12, "perforation": 0}
    assert {e.ecma_code() for e in box.edges_of(LineType.CUT)} == {"CL"}


def test_svg_has_arc_paths(box):
    svg = to_svg(box)
    assert svg.count("<path") == 4
    assert svg.count("<line") == len(box.edges) - 4


# Arc edge model -----------------------------------------------------------------


def test_arc_edge_validation_and_area():
    with pytest.raises(ValueError):
        Edge((1, 0), (0, 2), LineType.CUT, center=(0, 0))
    # a full disc out of two half circles
    a = Edge((1, 0), (-1, 0), LineType.CUT, center=(0, 0))
    b = Edge((-1, 0), (1, 0), LineType.CUT, center=(0, 0))
    assert loop_area([a, b]) == pytest.approx(math.pi)
    cw = Edge((1, 0), (0, -1), LineType.CUT, center=(0, 0), clockwise=True)
    assert cw.sweep == pytest.approx(-math.pi / 2)


# Validation ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs",
    [
        {"length": 0},
        {"board_thickness": 0},
        {"dimensions": "outside"},
        {"tuck_length": H + 1},
        {"tuck_corner_radius": 1000},
        {"dust_flap_length": A},
        {"dust_flap_clearance": B},
        {"glue_flap_taper": H},
        {"lid_crease_offset": -1},
    ],
)
def test_rejects_bad_input(kwargs):
    args = {"length": A, "width": B, "height": H, "board_thickness": T}
    args.update(kwargs)
    with pytest.raises(ValueError):
        rte.generate(**args)


@pytest.mark.parametrize("dims", [(60, 30, 120), (200, 40, 60), (30, 30, 30), (120, 80, 25)])
def test_various_sizes_stay_well_formed(dims):
    p = rte.generate(*dims, 0.6)
    assert len(p.cut_loops()) == 1
    assert sum(q.area for q in p.panels) == pytest.approx(p.outline_area(), rel=1e-3)
