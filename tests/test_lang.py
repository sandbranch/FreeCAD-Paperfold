"""Specification sheet, export file notes and command line output in
Swedish (core.catalog reads the shipped .ts, no Qt; core.messages.Lang)."""

import os
import shutil
import subprocess

import pytest

from freecad.paperfold import cli
from freecad.paperfold.core import STYLES, get_style
from freecad.paperfold.core.catalog import languages, load, read_ts
from freecad.paperfold.core.export import ascii_text, to_cff2, to_dxf, to_svg
from freecad.paperfold.core.messages import ENGLISH, msg
from freecad.paperfold.core.spec import layout, write

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SV = load("sv")


@pytest.fixture
def folder():
    return get_style("0426")(300, 200, 100, 3, flute_direction="horizontal")


def texts(sheet):
    out = [p.text for p in sheet.prims if p.kind == "text"]
    for page in sheet.pages:
        out += [p.text for p in page if p.kind == "text"]
    return out


def test_load_codes():
    assert load(None) is ENGLISH and load("en") is ENGLISH
    for code in ("sv", "sv-SE", "sv_SE", "SV"):
        assert load(code)(msg("Cut")) == "Skär"
    assert SV.decimal_point == "," and ENGLISH.decimal_point == "."
    assert {"en", "sv", "sv-SE"} <= set(languages())
    with pytest.raises(ValueError, match="unknown language"):
        load("xx")


def test_catalog_skips_unfinished(tmp_path, monkeypatch):
    ts = tmp_path / "PaperFold_xx-YY.ts"
    ts.write_text('<?xml version="1.0" encoding="utf-8"?><TS version="2.1"><context>'
                  "<name>PaperFoldCore</name>"
                  "<message><source>Cut</source><translation>Kut</translation></message>"
                  '<message><source>Lines</source><translation type="unfinished">L</translation>'
                  "</message></context></TS>", encoding="utf-8")
    table = read_ts(str(ts))
    assert table == {("PaperFoldCore", "Cut"): "Kut"}


def test_sheet_in_swedish(folder):
    t = "\n".join(texts(layout(folder, board="C-våg", date="2026-11-29", lang=SV)))
    for want in ("Förpackningsspecifikation", "Linjer", "Skär", "Bigg, dalveck",
                 "Fiber- / vågriktning", "Anmärkningar", "Ritad sedd från lådans insida.",
                 "Vågriktning (FD): vågrät på denna ritning (pil).",
                 "invändigt L x B x H 300 x 200 x 100 mm", "C-våg, tjocklek T 3 mm",
                 "816,5 x 503 mm", "0,3659 m²", "Stållängd", "skär 4,226 m",
                 "1:5   ark A3   2026-11-29", "Vikask med dubbel framvägg", "101,5"):
        assert want in t, want
    for english in ("Packaging specification", "Lines", "Notes", "Cut", "caliper", "sheet A3",
                    "Drawn viewed", "Flute direction", "816.5", "101.5"):
        assert english not in t, english


def test_sheet_english_unchanged(folder):
    t = "\n".join(texts(layout(folder, board="C flute", date="2026-11-29")))
    for want in ("Packaging specification", "C flute, caliper T 3 mm", "816.5 x 503 mm",
                 "1:5   sheet A3   2026-11-29", "Drawn viewed from the inside of the box."):
        assert want in t, want


@pytest.mark.parametrize("code", sorted(STYLES))
def test_every_style_sheet_has_no_english_label(code):
    dims = (60, 30, 120, 0.5) if code.startswith("ECMA") else (300, 200, 150, 4)
    if code.startswith("ECMA B"):  # trays
        dims = (200, 150, 50, 0.5)
    sh = layout(get_style(code)(*dims), sheet="A4", lang=SV)
    t = texts(sh)
    assert "sida 1 av 2" in "\n".join(t) and "Anmärkningar" in t
    english = {"Lines", "Notes", "Cut", "Style", "Box", "Board", "Blank", "Rule", "Customer",
               "Scale", "Perforation", "Packaging specification"}
    assert not english & set(t)


def test_pdf_reads_back_swedish(folder, tmp_path):
    pdftotext = shutil.which("pdftotext")
    if not pdftotext:
        pytest.skip("pdftotext not installed")
    p = write(folder, str(tmp_path / "sv.pdf"), lang=SV)
    txt = subprocess.run([pdftotext, "-enc", "UTF-8", p, "-"], capture_output=True,
                         check=True).stdout.decode("utf-8")
    for want in ("Förpackningsspecifikation", "Anmärkningar", "lådans insida", "Stållängd"):
        assert want in txt, want


def test_export_notes(folder):
    pat = get_style("0201")(300, 200, 150, 4, flute_direction="vertical")
    dxf = to_dxf(pat, lang=SV)
    assert dxf.isascii()
    assert ("PaperFold stansritning: FEFCO 0201, ritad sedd fran ladans insida; dalveck och "
            "bergveck avser den sidan; enhet mm; fiberriktning (FD) lodrat pa denna ritning") in dxf
    svg = to_svg(pat, lang=SV)
    assert "<desc>PaperFold stansritning: FEFCO 0201, ritad sedd från lådans insida;" in svg
    cf2 = to_cff2(pat, lang=SV)
    assert cf2.isascii()
    for want in ("Typ : FEFCO 0201", "Ritad fran : ladans insida",
                 "Biggar : typ 2, CFF2 saknar vikriktning", "Fiberriktning : FD lodrat",
                 "Units : mm", "Generator : PaperFold"):
        assert want in cf2, want
    # English is what it was
    assert ("PaperFold dieline: FEFCO 0201, drawn viewed from the inside of the box; valley "
            "and mountain are relative to that face; units mm; grain (FD) vertical on this "
            "drawing") in to_dxf(pat)
    assert "Drawn from : inside of the box" in to_cff2(pat)


def test_ascii_text():
    assert ascii_text("Lådans öra, Øst") == "Ladans ora, ?st"


def run(capsys, *args):
    code = cli.main(list(args))
    return code, capsys.readouterr()


def test_cli_lang(capsys, tmp_path):
    out = str(tmp_path / "s.svg")
    for args in (("--lang", "sv", "spec"), ("spec",)):
        extra = () if args[0] == "--lang" else ("--lang", "sv")
        code, _ = run(capsys, *args, "0426", "300", "200", "100", "3", "-o", out, *extra)
        assert code == 0
        with open(out, encoding="utf-8") as f:
            assert "Förpackningsspecifikation" in f.read()
    code, cap = run(capsys, "--lang", "sv", "check", "0201", "300", "200", "150", "4")
    assert code == 0 and "material 4,00 mm" in cap.out
    code, cap = run(capsys, "--lang", "sv", "layout", "0201", "300", "200", "150", "4",
                    "--sheet", "1600x1200")
    assert code == 0 and "ark" in cap.out
    dxf = str(tmp_path / "a.dxf")
    run(capsys, "export", "0201", "300", "200", "150", "4", "-o", dxf, "--lang", "sv")
    with open(dxf, encoding="ascii") as f:
        assert "stansritning" in f.read()


def test_cli_errors_translated(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--lang", "sv", "spec", "0201", "300", "200", "150", "4", "-o", "x.txt"])
    assert e.value.code == 2
    assert "måste sluta på .pdf eller .svg" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:
        cli.main(["--lang", "xx", "styles"])
    assert e.value.code == 2 and "unknown language" in capsys.readouterr().err


def test_ts_shipped():
    with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as f:
        assert "resources/translations/*.ts" in f.read()
