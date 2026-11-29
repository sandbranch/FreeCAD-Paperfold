"""Specification sheet (core/spec.py): layout, SVG and PDF writers."""

import re
import xml.etree.ElementTree as ET
import zlib

import pytest
from pytest import approx

from freecad.paperfold.core import get_style
from freecad.paperfold.core.spec import (SHEETS, _esc_pdf, _winansi, layout, text_width,
                                         to_pdf, to_svg, write)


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


NORDIC = "Åsa Öberg, Ærø Æble ØST, Müller Straße, Café Noël, Ça 5 €"


def test_svg_is_well_formed_utf8(folder, tmp_path):
    s = to_svg(folder, customer="Ångström & <Co>\x07", job=NORDIC)
    assert s.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    root = ET.fromstring(s.encode("utf-8"))
    assert root.get("width") == "420mm" and root.get("viewBox") == "0 0 420 297"
    found = [e.text for e in root.iter() if e.text]
    assert "Ångström & <Co> " in found  # control character became a space
    assert any(NORDIC in t for t in found)
    p = write(folder, str(tmp_path / "s.svg"), customer="Åsa")
    assert "Åsa" in open(p, encoding="utf-8").read()


def test_winansi_reduction():
    assert _winansi(NORDIC) == NORDIC  # all in code page 1252
    assert _winansi("Łódź Șerban 中") == "?ódz Serban ?"
    assert _winansi("a\tb\x85c") == "a b c"
    # Adobe widths: a ring = a, AE wider than A
    assert text_width("å", 10) == text_width("a", 10) == approx(5.56)
    assert text_width("Æ", 10) == approx(10.0) and text_width("Æ", 10, True) == approx(10.0)
    assert text_width("ß", 10, bold=True) == approx(6.11)


def test_pdf_escapes_latin1():
    # octal escapes in WinAnsiEncoding, parentheses and backslash escaped
    assert _esc_pdf("Åsa (ö) \\ €") == "\\305sa \\(\\366\\) \\\\ \\200"


def _tool(name):
    import shutil
    path = shutil.which(name)
    if not path:
        pytest.skip(f"{name} not installed")
    return path


def test_pdf_text_round_trip(folder, tmp_path):
    """pdftotext reads the Nordic and other Latin-1 text back exactly;
    qpdf finds no structural problem."""
    import subprocess
    pdftotext, qpdf = _tool("pdftotext"), _tool("qpdf")
    p = write(folder, str(tmp_path / "n.pdf"), customer="Åsa Öberg AB (Västerås)",
              job=NORDIC, drawn_by="Jürgen Lefèvre", title="Förpackning ÅÄÖ åäö")
    assert subprocess.run([qpdf, "--check", p], capture_output=True).returncode == 0
    txt = subprocess.run([pdftotext, "-enc", "UTF-8", p, "-"], capture_output=True,
                         check=True).stdout.decode("utf-8")
    for want in ("Åsa Öberg AB (Västerås)", NORDIC, "Jürgen Lefèvre",
                 "Förpackning ÅÄÖ åäö", "m²"):
        assert want in txt, want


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


def _label_boxes(sheet):
    from freecad.paperfold.core.spec import DIM_TEXT, text_width as tw

    out = []
    for p in sheet.prims:
        if p.kind != "text" or p.size != DIM_TEXT:
            continue
        (x, y), = p.pts
        w, h = tw(p.text, p.size), 0.75 * p.size
        if p.angle:
            out.append((x - h, y - w / 2, x, y + w / 2))
        else:
            out.append((x - w / 2, y - h, x + w / 2, y))
    return out


ALL_STYLES = [
    ("0200", (300, 200, 150, 4)), ("0201", (300, 200, 150, 4)), ("0203", (300, 200, 150, 4)),
    ("0301", (300, 200, 150, 4)), ("0320", (300, 200, 150, 4)), ("0409", (300, 200, 150, 4)),
    ("0410", (300, 200, 150, 4)), ("0421", (300, 200, 100, 3)), ("0426", (300, 200, 100, 3)),
    ("0427", (300, 200, 100, 3)), ("0601", (300, 200, 150, 3)), ("0711", (300, 200, 150, 4)),
    ("A01.01.00.00", (60, 30, 120, 0.5)), ("A20.20.01.01", (60, 30, 120, 0.5)),
    ("A20.20.03.01", (60, 30, 120, 0.5)), ("A20.21.03.03", (60, 30, 120, 0.5)),
    ("A60.20.00.03", (60, 30, 120, 0.5)), ("B40.20.00.00", (200, 150, 50, 0.5)),
]


@pytest.mark.parametrize("code,dims", ALL_STYLES)
def test_every_crease_dimensioned_without_label_collisions(code, dims):
    from freecad.paperfold.core import LineType

    p = get_style(code)(*dims)
    for kw in ({}, {"sheet": "A2"}):
        sh = layout(p, **kw)
        # every straight crease's position is in a chain
        for e in p.edges:
            if e.line_type is LineType.CREASE and not e.is_arc:
                for ax, key in ((0, "x_positions"), (1, "y_positions")):
                    if abs(e.start[ax] - e.end[ax]) < 1e-6:
                        assert any(abs(e.start[ax] - v) < 0.011 for v in sh.info[key])
        boxes = _label_boxes(sh)
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                overlap = (min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1]))
                assert not (overlap[0] > 0.05 and overlap[1] > 0.05), (code, kw, a, b)
        pts = [q for prim in sh.prims for q in prim.pts]
        assert all(10 - 1e-6 <= x <= sh.width - 10 + 1e-6 and
                   10 - 1e-6 <= y <= sh.height - 10 + 1e-6 for x, y in pts)


def test_a4_puts_the_notes_on_page_two(tmp_path):
    import shutil
    import subprocess

    p = get_style("A20.20.03.01")(60, 30, 120, 0.5)
    sh = layout(p, sheet="A4")
    assert (sh.width, sh.height) == SHEETS["A4"] and len(sh.pages) == 1
    page1 = "\n".join(texts(sh))
    page2 = "\n".join(q.text for q in sh.pages[0] if q.kind == "text")
    assert "Notes: see page 2." in page1 and "page 1 of 2" in page1
    assert "Unconfirmed proportions" not in page1 and "Unconfirmed proportions" in page2
    assert "page 2 of 2" in page2
    # the auto sheet still keeps the notes in the band on one page
    assert layout(p).pages == [] and not layout(p).info["notes_page"]
    out = write(p, str(tmp_path / "a4.pdf"), sheet="A4")
    data = open(out, "rb").read()
    assert b"/Count 2" in data and data.count(b"/Type /Page ") == 2
    if shutil.which("qpdf"):
        assert subprocess.run(["qpdf", "--check", out], capture_output=True).returncode == 0
    svg = to_svg(sh)
    root = ET.fromstring(svg.encode("utf-8"))
    assert root.get("height") == f"{2 * 210 + 10}mm"
    assert len([g for g in root if g.tag.endswith("g")]) == 2
