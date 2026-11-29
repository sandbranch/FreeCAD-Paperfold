"""Style catalogue (core.catalogue, CLI ``paperfold catalogue``): one A4
page per style plus an index page, written by the spec sheet's PDF
writer."""

import shutil
import subprocess

import pytest

from freecad.paperfold.cli import main
from freecad.paperfold.core import STYLES
from freecad.paperfold.core.catalog import load
from freecad.paperfold.core.catalogue import sample_pattern, style_page, to_pdf, write

needs_poppler = pytest.mark.skipif(not shutil.which("pdftotext"), reason="poppler-utils")


def test_every_style_has_a_sample():
    for code in STYLES:
        assert sample_pattern(code) is not None, code


def test_page_primitives_stay_on_the_page():
    for code in STYLES:
        for p in style_page(code, 2, 3, date="2026-11-29"):
            for x, y in p.pts:
                assert 0 <= x <= 210 and 0 <= y <= 297, (code, p)


def test_pdf_structure():
    pdf = to_pdf(date="2026-11-29")
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF")
    assert f"/Count {len(STYLES) + 1}".encode() in pdf


@needs_poppler
def test_text_and_qpdf(tmp_path):
    out = write(str(tmp_path / "cat.pdf"), ["0427.1", "A55.20.01.03"], date="2026-11-29")
    txt = subprocess.run(["pdftotext", "-enc", "UTF-8", out, "-"], capture_output=True,
                         text=True, check=True).stdout
    assert "PaperFold style catalogue" in txt and "FEFCO 0427.1" in txt
    assert "ECMA A55.20.01.03" in txt and "page 3 of 3" in txt
    if shutil.which("qpdf"):
        subprocess.run(["qpdf", "--check", out], check=True, capture_output=True)
    sv = write(str(tmp_path / "sv.pdf"), ["0427.1"], lang=load("sv"), date="2026-11-29")
    txt = subprocess.run(["pdftotext", "-enc", "UTF-8", sv, "-"], capture_output=True,
                         text=True, check=True).stdout
    assert "Vikask i två delar" in txt and "sida 2 av 2" in txt


def test_cli(tmp_path, capsys):
    out = tmp_path / "c.pdf"
    assert main(["catalogue", "-o", str(out), "--styles", "0201,a10.10.03.03"]) == 0
    assert out.read_bytes().count(b"/Type /Page ") == 3
    with pytest.raises(SystemExit):
        main(["catalogue", "-o", str(tmp_path / "c.svg")])
