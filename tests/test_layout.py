"""Sheet layout (step and repeat): no overlaps, gutter, common line, yield."""

import math

import pytest
from pytest import approx

from freecad.paperfold.core import Edge, LineType, get_style
from freecad.paperfold.core.layout import (
    Profile, merge_common_lines, min_offset, nest, outline_polygons, summary,
)
from freecad.paperfold.core.layout import _place

CASES = [
    ("0201", (300, 200, 150, 4), (2000, 1600)),
    ("0427", (300, 200, 100, 3), (1600, 1200)),
    ("A20.20.03.01", (60, 30, 120, 0.5), (700, 500)),
    ("0711", (300, 200, 150, 4), (2000, 1600)),
    ("B40.20.00.00", (200, 150, 50, 0.5), (1000, 700)),
]


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _proper_cross(p1, p2, q1, q2, eps=1e-6):
    d1, d2 = _cross(q1, q2, p1), _cross(q1, q2, p2)
    d3, d4 = _cross(p1, p2, q1), _cross(p1, p2, q2)
    return ((d1 > eps and d2 < -eps) or (d1 < -eps and d2 > eps)) and \
        ((d3 > eps and d4 < -eps) or (d3 < -eps and d4 > eps))


def _strictly_inside(p, poly, eps=1e-6):
    n = len(poly)
    for i in range(n):  # on the boundary: not strictly inside
        a, b = poly[i], poly[(i + 1) % n]
        L = math.dist(a, b)
        if L > 0 and abs(_cross(a, b, p)) / L < eps and \
                min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps and \
                min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps:
            return False
    inside = False
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if (y0 > p[1]) != (y1 > p[1]):
            if x0 + (p[1] - y0) * (x1 - x0) / (y1 - y0) > p[0]:
                inside = not inside
    return inside


def overlapping(a, b):
    for i in range(len(a)):
        for j in range(len(b)):
            if _proper_cross(a[i], a[(i + 1) % len(a)], b[j], b[(j + 1) % len(b)]):
                return True
    return any(_strictly_inside(p, b) for p in a) or any(_strictly_inside(p, a) for p in b)


def copies(pattern, layout):
    base = max(outline_polygons(pattern), key=len)
    return [[_place(p, ang, x, y) for p in base]
            for ang, x, y in layout.metadata["layout"]["placements"]]


@pytest.mark.parametrize("code,dims,sheet", CASES)
@pytest.mark.parametrize("common", [False, True])
def test_copies_never_overlap_and_stay_on_the_sheet(code, dims, sheet, common):
    pat = get_style(code)(*dims)
    lay = nest(pat, *sheet, common_line=common)
    d = lay.metadata["layout"]
    polys = copies(pat, lay)
    assert d["count"] == len(polys) >= 2
    W, H = sheet
    m = d["margin"]
    for poly in polys:
        assert all(m - 1e-6 <= x <= W - m + 1e-6 and m - 1e-6 <= y <= H - m + 1e-6
                   for x, y in poly)
    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            assert not overlapping(polys[i], polys[j]), (code, i, j)
    assert d["yield"] == approx(d["count"] * pat.blank_area() / (W * H))
    assert 0 < d["yield"] <= d["yield_used"] <= 1


def test_gutter_is_kept_between_neighbours():
    pat = get_style("0201")(300, 200, 150, 4)
    lay = nest(pat, 2000, 1600, gutter=12, head_to_tail=False)
    polys = copies(pat, lay)
    assert lay.metadata["layout"]["gutter"] == 12

    def gap(a, b, axis):  # how far b lies beyond a along axis (inf: no shared line)
        t = min_offset([a], [b], axis)
        return math.inf if t is None else -t

    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            a, b = polys[i], polys[j]
            best = max(gap(a, b, 0), gap(b, a, 0), gap(a, b, 1), gap(b, a, 1))
            assert best >= 12 - 1e-6, (i, j, best)


def test_common_line_merges_shared_cuts():
    sq = lambda x: [Edge((x, 0), (x + 1, 0), LineType.CUT), Edge((x + 1, 0), (x + 1, 1), LineType.CUT),
                    Edge((x + 1, 1), (x, 1), LineType.CUT), Edge((x, 1), (x, 0), LineType.CUT)]
    merged = merge_common_lines(sq(0) + sq(1))
    assert sum(e.length for e in merged) == approx(7.0)  # 8 less the shared edge
    assert len(merged) == 5  # two long edges and three short ones
    pat = get_style("0201")(300, 200, 150, 4)
    sep = nest(pat, 2000, 1600, gutter=0, head_to_tail=False)
    cl = nest(pat, 2000, 1600, common_line=True, head_to_tail=False)
    assert cl.metadata["layout"]["count"] == sep.metadata["layout"]["count"]
    d = cl.metadata["layout"]
    assert d["gutter"] == 0 and d["knife_length"] < d["knife_length_separate"]
    assert "common line saves" in summary(cl)
    # the merged layout still cuts every blank out: each copy's outline lies on cuts
    assert len(cl.edges_of(LineType.CREASE)) == len(sep.edges_of(LineType.CREASE))


def test_grain_keeps_the_orientation():
    pat = get_style("0201")(300, 200, 150, 4, flute_direction="vertical")
    lay = nest(pat, 2000, 1600)
    assert set(lay.metadata["layout"]["rotations"]) <= {0, 180}
    assert lay.metadata["grain"]["axis"] == "y"
    free = nest(get_style("0201")(300, 200, 150, 4), 2000, 1600)
    assert free.metadata["layout"]["count"] >= lay.metadata["layout"]["count"]


def test_head_to_tail_helps_a_mailer():
    pat = get_style("0427")(300, 200, 100, 3)
    plain = nest(pat, 1600, 1200, head_to_tail=False)
    pairs = nest(pat, 1600, 1200, head_to_tail=True)
    assert pairs.metadata["layout"]["count"] >= plain.metadata["layout"]["count"]
    assert pairs.metadata["layout"]["head_to_tail"]


def test_layout_exports():
    from freecad.paperfold.core.export import read_cff2, to_cff2, to_dxf, to_svg

    lay = nest(get_style("A20.20.03.01")(60, 30, 120, 0.5), 700, 500, common_line=True)
    assert "CUT" in to_dxf(lay) and "<svg" in to_svg(lay)
    c = read_cff2(to_cff2(lay))
    assert len(c["lines"]) + len(c.get("arcs", [])) > 0


def test_rejects_impossible_sheets():
    pat = get_style("0201")(300, 200, 150, 4)
    with pytest.raises(ValueError):
        nest(pat, 500, 500)
    with pytest.raises(ValueError):
        nest(pat, 2000, 1600, gutter=-1)


def test_profile_is_exact_on_a_triangle():
    tri = [[(0, 0), (10, 0), (0, 10)]]
    p = Profile(tri, 0)
    assert p.query(5.0) == approx((0.0, 5.0))
    assert p.query(0.0) == approx((0.0, 10.0))
    assert p.query(11.0) is None
