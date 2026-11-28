"""CFF2 export (Common File Format revision 2), read back with the module's
reader and checked against the pattern and the spec's grammar.

The independent read-back with Aspose.CAD lives in
``tests/cff2_readback_aspose.py`` (separate venv, not run by pytest).
"""

import math

import pytest

from freecad.paperfold.core import LineType, get_style
from freecad.paperfold.core.export import (
    _CFF2_CHARS, as_viewed_from, export, read_cff2, to_cff2,
)


def rsc():
    return get_style("0201")(300, 200, 150, 4)


def rte():
    return get_style("A20.20.03.01")(60, 30, 120, 0.5)


@pytest.mark.parametrize("make", [rsc, rte])
def test_structure_follows_the_spec(make):
    text = to_cff2(make())
    lines = text.splitlines()
    assert lines[:3] == ["$BOF", "V2", "ORDER"]
    assert lines[-1] == "$EOF"
    end = lines.index("END")
    assert lines[end + 1].startswith("MAIN,")
    assert lines[end + 2] == "UM"
    assert lines[end + 3].startswith("LL,") and lines[end + 4].startswith("UR,")
    assert lines[end + 5] == "SCALE,1,1"
    assert lines[-2] == "END"
    for ln in lines:
        # only the characters the spec allows
        assert set(ln) <= _CFF2_CHARS, ln
        if ln[:2] in ("L,", "A,"):
            f = ln.split(",")
            assert len(f) == (10 if ln[0] == "L" else 13)
            assert all(v == v.strip() for v in f)
            # no trailing zeros, as the spec asks
            for v in f[1:]:
                assert not ("." in v and v.endswith("0")), ln


@pytest.mark.parametrize("make", [rsc, rte])
def test_round_trip_matches_the_pattern(make):
    pat = make()
    r = read_cff2(to_cff2(pat))
    assert r["units"] == "UM"
    x0, y0, x1, y1 = pat.bbox
    assert r["ll"] == pytest.approx((0, 0)) and r["ur"] == pytest.approx((x1 - x0, y1 - y0))
    items = r["lines"] + r["arcs"]
    assert len(items) == len(pat.edges)
    want = {LineType.CUT: 1, LineType.CREASE: 2, LineType.PERFORATION: 3}
    for e, got in zip([e for e in pat.edges if not e.is_arc],
                      r["lines"]):
        assert got["line_type"] == want[e.line_type]
        assert got["start"] == pytest.approx((e.start[0] - x0, e.start[1] - y0))
        assert got["end"] == pytest.approx((e.end[0] - x0, e.end[1] - y0))
        assert got["pointage"] == 2 and got["aux"] == 0 and got["bridges"] == 0
    for e, got in zip([e for e in pat.edges if e.is_arc], r["arcs"]):
        assert got["center"] == pytest.approx((e.center[0] - x0, e.center[1] - y0))
        assert got["dir"] == (-1 if e.clockwise else 1)
    # total length is kept
    def length(rec):
        if rec["type"] == "L":
            return math.dist(rec["start"], rec["end"])
        c, s, t = rec["center"], rec["start"], rec["end"]
        a0 = math.atan2(s[1] - c[1], s[0] - c[0])
        a1 = math.atan2(t[1] - c[1], t[0] - c[0])
        sw = (a1 - a0) % (2 * math.pi)
        if rec["dir"] < 0:
            sw = 2 * math.pi - sw
        return sw * math.dist(c, s)
    assert sum(map(length, items)) == pytest.approx(sum(e.length for e in pat.edges))


def test_arc_direction_sense():
    # the ECMA tuck corners turn counter-clockwise round the outline as drawn
    arcs = read_cff2(to_cff2(rte()))["arcs"]
    assert len(arcs) == 4 and all(a["dir"] == 1 for a in arcs)
    # first one: from (105.5, 6) to (111.5, 0) about (111.5, 6), the lower
    # left quarter, which is counter-clockwise (180 to 270 degrees)
    a = arcs[0]
    assert a["start"] == pytest.approx((105.5, 6)) and a["end"] == pytest.approx((111.5, 0))
    assert a["center"] == pytest.approx((111.5, 6))
    # mirrored to the inside face, the same corners run clockwise
    inside = read_cff2(to_cff2(rte(), face="inside"))["arcs"]
    assert all(a["dir"] == -1 for a in inside)


def test_face_and_order_block():
    text = to_cff2(rte())
    assert "Drawn from : outside of the box" in text
    text = to_cff2(rte(), face="inside")
    assert "Drawn from : inside of the box" in text
    pat = as_viewed_from(rte(), "inside")
    assert len(read_cff2(text)["lines"]) == sum(not e.is_arc for e in pat.edges)


def test_line_type_and_pointage_maps():
    text = to_cff2(rte(), line_types={"crease_mountain": (2, 5)},
                   pointage={"cut": 3})
    r = read_cff2(text)
    cuts = [x for x in r["lines"] + r["arcs"] if x["line_type"] == 1]
    creases = [x for x in r["lines"] if x["line_type"] == 2]
    assert cuts and all(x["pointage"] == 3 for x in cuts)
    assert creases and all(x["pointage"] == 2 and x["aux"] == 5 for x in creases)
    with pytest.raises(KeyError):
        to_cff2(rte(), line_types={"knife": (1, 0)})
    with pytest.raises(KeyError):
        to_cff2(rte(), pointage={"knife": 3})


def test_subroutine_form_reads_the_same():
    a = read_cff2(to_cff2(rte()))
    b = read_cff2(to_cff2(rte(), subroutine=True))
    assert b["calls"] == [("ECMAA202", 0.0, 0.0)]
    assert a["lines"] == b["lines"] and a["arcs"] == b["arcs"]


def test_export_by_extension(tmp_path):
    p = export(rsc(), str(tmp_path / "rsc.cf2"))
    text = open(p, encoding="ascii").read()
    assert text.startswith("$BOF\nV2\n")
    assert export(rsc(), str(tmp_path / "rsc.cff2")).endswith(".cff2")
    with pytest.raises(ValueError):
        export(rsc(), str(tmp_path / "rsc.pdf"))
