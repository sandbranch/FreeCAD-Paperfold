"""ECMA B40.22.00.61 (ECMA code p. 42): collapsible glued tray with a
hinged cover tray, two-point preglued, one blank."""

import pytest
from pytest import approx

from freecad.paperfold.core import LineType, fold, get_style

SIZES = [(200, 150, 50, 0.5), (300, 200, 60, 1.0), (120, 100, 40, 0.4), (250, 80, 30, 0.6)]


def gen(*a, **k):
    return get_style("B40.22.00.61")(*a, **k)


@pytest.mark.parametrize("A,B,H,T", SIZES)
def test_closes(A, B, H, T):
    rep = fold.check(gen(A, B, H, T, dimensions="inside"))
    assert fold.is_ok(rep), fold.format_report(rep)
    assert rep["inside"] == approx({"x": A, "y": B, "z": H})
    rep = fold.check(gen(A, B, H, T))
    assert fold.is_ok(rep)
    assert rep["inside"] == approx({"x": A - T, "y": B - T, "z": H - T})
    # only the triangles' corners on their walls' creases (a slab artefact)
    unexpected, expected = fold.split_interferences(rep)
    assert not unexpected and len(expected) == 6
    assert all(v < T ** 3 for *_, v, _ in expected)
    # every square lands on the panel the style glues it to, flat against it
    joints = {j["tab"]: j for j in rep["joints"]}
    p = gen(A, B, H, T)
    for tab, j in joints.items():
        assert j["target"] == p.panel(tab).metadata["glued_to"]
        assert j["mid_separation"] == approx(T) and j["slab_clearance"] == approx(0, abs=1e-9)


def test_layout_as_drawn():
    A, B, H, T = 200.0, 110.0, 40.0, 1.0
    p = gen(A, B, H, T)
    assert p.metadata["viewed_from"] == "outside" and p.metadata["erection"] == "M"
    assert len(p.cut_loops()) == 1
    creases = p.edges_of(LineType.CREASE)
    assert all(e.fold.value == "mountain" for e in creases)
    diag = [e for e in creases if e.angle == 0.0]
    assert len(diag) == 6  # one per body end wall, two per cover end wall
    for e in diag:  # 45 degrees, from the crease to the free edge
        dx, dy = e.end[0] - e.start[0], e.end[1] - e.start[1]
        assert abs(dx) == approx(abs(dy))
    assert p.panel("cover").width == approx(A + 4 * T)
    assert p.panel("cover").height == approx(B + T)
    assert p.panel("rear").height == approx(H)
    assert p.panel("front").height == approx(H - T)
    for end in ("end_1", "end_2"):
        assert p.panel(f"end_tri_{end}").area == approx((H - T) ** 2 / 2)
        assert p.panel(f"cover_end_rear_tri_{end}").area == approx(H ** 2 / 2)
        assert p.panel(f"cover_end_front_tri_{end}").area == approx(H ** 2 / 2)
    assert p.blank_area() == approx(sum(q.area for q in p.panels))


def test_layers_at_the_ends():
    """Inside out: front square, body end wall, rear and cover squares, cover
    end wall; each touching the next."""
    T = 0.5
    f = fold.fold(gen(200, 150, 50, T), 1.0)
    x = {n: f.panels[n].interval((1.0, 0.0, 0.0)) for n in
         ("square_front_end_1", "end_wall_end_1", "square_rear_end_1", "square_cover_end_1",
          "cover_end_end_1", "cover_end_rear_tri_end_1")}
    assert x["end_wall_end_1"][0] == approx(x["square_rear_end_1"][1])
    assert x["end_wall_end_1"][1] == approx(x["square_front_end_1"][0])
    assert x["square_cover_end_1"] == approx(x["square_rear_end_1"])
    assert x["cover_end_end_1"][1] == approx(x["square_cover_end_1"][0])
    assert x["cover_end_rear_tri_end_1"] == approx(x["cover_end_end_1"])
    # the cover's front wall hangs one caliper outside the body's
    y = {n: f.panels[n].interval((0.0, 1.0, 0.0)) for n in ("front", "cover_front")}
    assert y["front"][0] - y["cover_front"][1] == approx(0, abs=1e-9)


@pytest.mark.parametrize("panel,layer", [("square_front_end_1", 1.0),
                                         ("square_rear_end_2", -1.0),
                                         ("cover_end_end_1", -1.0),
                                         ("square_cover_end_2", 0.0)])
def test_negative_controls(panel, layer):
    p = gen(200, 150, 50, 0.5)
    p.panel(panel).metadata["fold_layer"] = layer
    rep = fold.check(p)
    if panel == "square_rear_end_2":
        # inside the body's end wall it meets nothing, but no longer lies on
        # the cover's triangle it is glued to
        j = {j["tab"]: j for j in rep["joints"]}[panel]
        assert j["mid_separation"] == approx(3 * 0.5)
    else:
        assert not fold.is_ok(rep)


def test_errors():
    with pytest.raises(ValueError):
        gen(200, 150, 80, 0.5)  # B < 2H: the cover's diagonals would cross
    with pytest.raises(ValueError):
        gen(200, 150, 50, 0.5, corner_flap_length=80)
    with pytest.raises(ValueError):
        gen(200, 150, 50, 0.5, dimensions="outside")
    assert gen(200, 150, 50, 0.5, grain="horizontal").metadata["grain"]["axis"] == "x"
