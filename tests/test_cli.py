"""The ``paperfold`` command line tool (freecad/paperfold/cli.py)."""

import json
import os
import subprocess
import sys

import pytest

from freecad.paperfold import cli
from freecad.paperfold.core import STYLES
from freecad.paperfold.core.export import read_cff2, read_dxf_entities

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(capsys, *args):
    code = cli.main(list(args))
    out = capsys.readouterr().out
    return code, out


def test_styles(capsys):
    code, out = run(capsys, "styles")
    assert code == 0 and len(out.splitlines()) == len(STYLES)
    code, out = run(capsys, "styles", "--json")
    data = json.loads(out)
    assert [d["code"] for d in data] == list(STYLES)
    assert {d["standard"] for d in data} == {"FEFCO", "ECMA"}


def test_schema(capsys):
    code, out = run(capsys, "schema", "0426")
    assert code == 0 and "lock_tabs" in out and "*ear_length" in out
    code, out = run(capsys, "schema", "A20.20.03.01", "--json")
    data = json.loads(out)
    assert data["code"] == "ECMA A20.20.03.01"
    names = {p["name"]: p for p in data["params"]}
    assert names["grain"]["choices"] == ["unspecified", "vertical", "horizontal"]


def test_info_with_params(capsys):
    code, out = run(capsys, "info", "0427", "300", "200", "100", "3", "-p", "lock_tabs=no",
                    "--json")
    data = json.loads(out)
    assert code == 0 and data["params"]["lock_tabs"] == "no"
    assert data["counts"] == {"cut": 56, "crease": 18, "perforation": 0}  # + flap fillets
    code, out = run(capsys, "info", "0201", "300", "200", "150", "4", "-p", "glue-flap-width=40")
    assert "glue_flap_width" in out and " 40" in out


def test_export_formats(capsys, tmp_path):
    for ext in ("dxf", "svg", "cf2"):
        path = str(tmp_path / f"b.{ext}")
        code, out = run(capsys, "export", "0201", "300", "200", "150", "4", "-o", path)
        assert code == 0 and out.strip() == path and os.path.getsize(path) > 0
    ents = read_dxf_entities(open(tmp_path / "b.dxf").read())
    assert {e["layer"] for e in ents} >= {"CUT", "CREASE_VALLEY"}
    assert read_cff2(open(tmp_path / "b.cf2").read())["lines"]
    path = str(tmp_path / "s.dxf")
    run(capsys, "export", "0201", "300", "200", "150", "4", "-o", path, "--layers", "simple")
    assert "CREASE_VALLEY" not in open(path).read()


def test_spec(capsys, tmp_path):
    path = str(tmp_path / "s.pdf")
    code, _ = run(capsys, "spec", "0426", "300", "200", "100", "3", "-o", path,
                  "--board", "C flute", "--drawing-no", "D1", "--date", "2026-11-29")
    data = open(path, "rb").read()
    assert code == 0 and data.startswith(b"%PDF-1.4")
    code, _ = run(capsys, "spec", "0426", "300", "200", "100", "3", "-o",
                  str(tmp_path / "s.svg"), "--sheet", "A0", "--scale", "1")
    assert "scale 1:1" in open(tmp_path / "s.svg").read()


def test_check_exit_status(capsys):
    code, out = run(capsys, "check", "0426", "300", "200", "100", "3")
    assert code == 0 and out.rstrip().endswith("check: OK")
    # negative control: an inside lid tab with no clearance (see test_fefco_0320)
    code, out = run(capsys, "check", "0320", "300", "200", "150", "4",
                    "-p", "lid_joint_side=inside", "-p", "lid_clearance=0")
    assert code == 1 and "INTERFERENCE" in out and out.rstrip().endswith("PROBLEMS")
    code, out = run(capsys, "check", "0201", "300", "200", "150", "4", "--json")
    data = json.loads(out)
    assert data["ok"] is True and data["inside"]["x"] is not None


def test_layout(capsys, tmp_path):
    path = str(tmp_path / "l.dxf")
    code, out = run(capsys, "layout", "0427", "200", "150", "60", "3", "--sheet",
                    "1600x1200", "--common-line", "-o", path, "--json")
    data = json.loads(out)
    assert code == 0 and data["count"] == 6 and data["common_line"] is True
    assert data["knife_length"] < data["knife_length_separate"]
    assert os.path.getsize(path) > 0


@pytest.mark.parametrize("args", [
    ["info", "9999", "1", "1", "1", "1"],                          # unknown style
    ["info", "0201", "300", "200", "150", "4", "-p", "bogus=1"],   # unknown parameter
    ["info", "0427", "300", "200", "100", "3", "-p", "lock_tabs=maybe"],
    ["info", "0427", "300", "200", "100", "3", "-p", "ear_length"],  # no value
    ["info", "0427", "300", "200", "100", "3", "-p", "ear_length=999"],  # out of range
    ["layout", "0201", "300", "200", "150", "4", "--sheet", "100x100"],  # does not fit
    ["export", "0201", "300", "200", "150", "4", "-o", "x.png"],
])
def test_errors_exit_2(capsys, args):
    with pytest.raises(SystemExit) as e:
        cli.main(args)
    assert e.value.code == 2
    assert capsys.readouterr().err.startswith("paperfold: ")


def test_runs_as_module():
    r = subprocess.run([sys.executable, "-m", "freecad.paperfold.cli", "styles"],
                       cwd=ROOT, capture_output=True, text=True, check=True)
    assert "FEFCO 0201" in r.stdout


def test_entry_point_declared():
    try:
        import tomllib
    except ImportError:  # Python 3.10
        pytest.skip("tomllib needs Python 3.11")
    data = tomllib.load(open(os.path.join(ROOT, "pyproject.toml"), "rb"))
    assert data["project"]["scripts"]["paperfold"] == "freecad.paperfold.cli:main"
