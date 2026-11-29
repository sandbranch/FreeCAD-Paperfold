"""Specification sheet (core/spec.py): layout, SVG and PDF writers."""

import re
import xml.etree.ElementTree as ET
import zlib

import pytest
from pytest import approx

from freecad.paperfold.core import get_style
from freecad.paperfold.core.spec import SHEETS, layout, to_pdf, to_svg, write


@pytest.fixture
def folder():
    return get_style("0426")(300, 200, 100, 3, flute_direction="horizontal")


def texts(sheet):
    return [p.text for p in sheet.prims if p.kind == "text"]


def pdf_content(data: bytes) -> str:
    m = re.search(rb"stream\n(.*?)\nendstream", data, re.S)
    return zlib.decompress(m.group(1)).decode("ascii")


def test_auto_sheet_and_scale(folder):
    sh = layout(folder)
    assert (sh.name, sh.scale) == ("A3", 5)
    assert (sh.width, sh.height) == SHEETS["A3"]
    small = layout(get_style("A20.20.03.01")(30, 15, 40, 0.4))
    assert (small.name, small.scale) == ("A3", 1)  # fits at 1:1
    full = layout(folder, sheet="A0", scale=1)
    assert (full.name, full.scale) == ("A0", 1)
    with pytest.raises(ValueError):
        layout(folder, sheet="A3", scale=1)
    with pytest.raises(ValueError):
        layout(folder, sheet="B5")


def test_blank_stays_inside_the_drawing_area(folder):
    for kw in ({}, {"sheet": "A2"}, {"sheet": "A0", "scale": 1}):
        sh = layout(folder, **kw)
        pts = [q for p in sh.prims for q in p.pts]
        assert all(10 - 1e-6 <= x <= sh.width - 10 + 1e-6 and
                   10 - 1e-6 <= y <= sh.height - 10 + 1e-6 for x, y in pts)


def test_dimensions_match_the_pattern(folder):
    sh = layout(folder)
    t = texts(sh)
    x0, y0, x1, y1 = folder.bbox
    assert "816.5" in t and "503" in t  # overall blank
    xs = sh.info["x_positions"]
    # chain across: every main crease, and the segments add up to the blank
    Lp, Bp, Hp = 303.0, 209.0, 103.0
    assert [round(b - a, 3) for a, b in zip(xs, xs[1:])] == approx(
        [Hp - 1.5 * 3 + 3, 6, Hp - 3, Bp, Hp, Bp - 9, Hp - 6], abs=1e-6)
    assert sum(b - a for a, b in zip(xs, xs[1:])) == approx(x1 - x0)
    for a, b in zip(xs, xs[1:]):
        lab = f"{b - a:.1f}".removesuffix(".0")
        assert lab in t


def test_title_block_and_legend(folder):
    t = texts(layout(folder, board="C flute", customer="Example AB", job="J1",
                     drawing_no="D1", date="2026-11-29"))
    joined = "\n".join(t)
    for s in ("FEFCO 0426", "inside L x B x H 300 x 200 x 100 mm", "C flute, caliper T 3 mm",
              "816.5 x 503 mm", "Example AB", "J1 / D1", "1:5", "2026-11-29", "Cut",
              "Crease, valley", "Grain / flute direction",
              "flute direction (FD): horizontal on this drawing", "FD",
              "Drawn viewed from the inside"):
        assert s in joined, s
    assert "Crease, mountain" not in joined  # not used by this style
    ecma = "\n".join(texts(layout(get_style("A20.20.03.01")(60, 30, 120, 0.5))))
    assert "crease centre to crease centre" in ecma and "Crease, mountain" in ecma
    assert "grain (MD): not specified" in ecma


def test_rule_lengths(folder):
    sh = layout(folder)
    from freecad.paperfold.core import LineType
    cut = sum(e.length for e in folder.edges if e.line_type is LineType.CUT)
    assert sh.info["knife_mm"] == approx(cut)
    assert sh.info["blank_m2"] == approx(folder.blank_area() / 1e6)


def test_svg_is_well_formed_ascii(folder):
    s = to_svg(folder, customer="Ångström & <Co>")
    s.encode("ascii")
    root = ET.fromstring(s)
    assert root.get("width") == "420mm" and root.get("viewBox") == "0 0 420 297"
    assert any(e.text and "?ngstr" in e.text for e in root.iter())


def test_pdf_structure(folder, tmp_path):
    data = to_pdf(folder, customer="(Paren) \\ test")
    assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF")
    # xref offsets point at their objects
    xref = int(re.search(rb"startxref\n(\d+)", data).group(1))
    assert data[xref:xref + 4] == b"xref"
    n = int(re.search(rb"xref\n0 (\d+)", data).group(1))
    offs = [int(m) for m in re.findall(rb"(\d{10}) 00000 n", data)]
    assert len(offs) == n - 1
    for i, off in enumerate(offs, 1):
        assert data[off:].startswith(f"{i} 0 obj".encode())
    c = pdf_content(data)
    assert "(816.5) Tj" in c and "(FEFCO 0426  " in c
    assert "(\\(Paren\\) \\\\ test) Tj" in c
    # page is A3 landscape in points
    assert b"/MediaBox [0 0 1190.55 841.89]" in data
    p = write(folder, str(tmp_path / "s.pdf"))
    assert open(p, "rb").read()[:8] == b"%PDF-1.4"
    write(folder, str(tmp_path / "s.svg"))
    with pytest.raises(ValueError):
        write(folder, str(tmp_path / "s.png"))


@pytest.mark.parametrize("code,dims", [("0201", (300, 200, 150, 4)),
                                       ("0320", (300, 200, 150, 4)),
                                       ("B40.20.00.00", (200, 150, 50, 0.5)),
                                       ("0711", (300, 200, 150, 4))])
def test_every_kind_of_style_lays_out(code, dims):
    sh = layout(get_style(code)(*dims))
    assert sh.info["blank"][0] > 0 and to_pdf(sh)[:4] == b"%PDF"
