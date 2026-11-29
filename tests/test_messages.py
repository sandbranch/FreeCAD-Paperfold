"""Translatable core messages (core.messages): English by default, the
template kept for the GUI, every core error built through it, and the
Swedish catalogue covering a whole fold report and layout summary."""

import ast
import json
import pathlib
import sys
import xml.etree.ElementTree as ET

import pytest

from freecad.paperfold.core import get_schema, get_style
from freecad.paperfold.core import fold, layout
from freecad.paperfold.core.messages import Msg, error, from_data, msg, out_of_range, render, word

ROOT = pathlib.Path(__file__).parents[1]
CORE = ROOT / "freecad" / "paperfold" / "core"
TS = ROOT / "freecad" / "paperfold" / "resources" / "translations" / "PaperFold_sv-SE.ts"


def swedish() -> dict[str, str]:
    root = ET.parse(TS).getroot()
    return {m.find("source").text: m.find("translation").text
            for c in root.findall("context") if c.find("name").text == "PaperFoldCore"
            for m in c.findall("message")}


def test_core_strings_up_to_date():
    sys.path.insert(0, str(ROOT / "tools"))
    import gen_core_strings

    current = (ROOT / "freecad" / "paperfold" / "gui" / "_core_strings.py").read_text(
        encoding="utf-8")
    assert current == gen_core_strings.render(), \
        "run: python3 tools/gen_core_strings.py, then tools/update_translations.sh"


def test_every_core_error_is_a_message():
    """No bare ValueError text left in the core (params.py raises only for
    a malformed schema, a programming error, not shown to users)."""
    for f in CORE.rglob("*.py"):
        if f.name in ("params.py", "messages.py"):
            continue
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)
                    and isinstance(node.exc.func, ast.Name)
                    and node.exc.func.id == "ValueError"):
                pytest.fail(f"{f.name}:{node.lineno} raises a plain ValueError")


def test_msg_is_the_english_string():
    m = msg("joint {tab}: no panel to glue to", tab="glue_tab")
    assert m == "joint glue_tab: no panel to glue to" and isinstance(m, str)
    assert m.template == "joint {tab}: no panel to glue to" and m.args == {"tab": "glue_tab"}
    e = out_of_range("tuck_length")
    assert str(e) == "tuck_length out of range" and isinstance(e.args[0], Msg)
    assert isinstance(error("arc radius is zero").args[0], Msg)
    import copy
    import pickle
    assert pickle.loads(pickle.dumps(m)).template == m.template
    assert copy.deepcopy(m).args == m.args


def test_render_nested_numbers_and_names():
    table = {"{a} lands {side}, gap {gap}": "{a} hamnar {side}, glipa {gap}",
             "inside": "inuti", "{name} out of range": "{name} utanför"}
    m = msg("{a} lands {side}, gap {gap}", a="tuck", side=word("inside"), gap="1.50")
    out = render(m, lambda t: table.get(t, t), ",")
    assert out == "tuck hamnar inuti, glipa 1,50"
    e = out_of_range("tuck_length").args[0]
    assert render(e, lambda t: table.get(t, t), name=lambda n: "Instick") == "Instick utanför"
    # untranslated templates and plain strings fall back to English
    assert render(msg("check: OK"), lambda t: t) == "check: OK"
    assert render("plain", lambda t: table.get(t, t)) == "plain"
    # a translation that drops or invents a placeholder does not crash
    assert render(m, lambda t: "{nope}" if t == m.template else t) == "tuck lands inside, gap 1.50"


@pytest.mark.parametrize("code", ["FEFCO 0201", "FEFCO 0711", "ECMA A20.20.03.01", "FEFCO 0215"])
def test_report_round_trips_and_translates(code):
    p = get_style(code)(300, 200, 150, 3)
    lines = fold.format_report(fold.check(p))
    assert all(isinstance(m, Msg) for m in lines)
    data = json.loads(json.dumps([m.to_data() for m in lines]))
    back = [from_data(d) for d in data]
    assert [str(b) for b in back] == [str(m) for m in lines]
    sv = swedish()
    out = [render(b, lambda t: sv.get(t) or t, sv["PAPERFOLD_DECIMAL_POINT"]) for b in back]
    assert out[-1].startswith("kontroll:")
    for m, s in zip(lines, out):
        assert m.template in sv, m.template  # every template is in the catalogue
        assert s != str(m) or m.template == "{style}, board {t} mm, base panel {base}"


def test_layout_summary_translates():
    p = get_style("0201")(300, 200, 150, 3)
    for common in (False, True):
        lay = layout.nest(p, 2000, 1500, common_line=common)
        s = layout.summary(lay)
        assert isinstance(s, Msg) and "blanks on" in s
        sv = swedish()
        out = render(s, lambda t: sv.get(t) or t, ",")
        assert "ämnen på" in out and "," in out.split("utnyttjande")[1]


def test_generator_errors_name_real_parameters():
    """The GUI shows a parameter's label for ``name``: every name a
    generator reports out of range is a parameter (or a dimension) of
    that style's schema."""
    cases = [("0427", {"tuck_length": 500}), ("0426", {"lock_tab_count": 7}),
             ("0216", {"snap_l_depth": 10}), ("A20.20.03.01", {"tuck_length": 900}),
             ("0711", {"crash_l_depth": 1}), ("0201", {"slot_width": -1})]
    for code, kw in cases:
        with pytest.raises(ValueError) as exc:
            get_style(code)(300, 200, 150, 3, **kw)
        m = exc.value.args[0]
        assert isinstance(m, Msg), (code, m)
        if "name" in m.args:
            sc = get_schema(code)
            names = {p.name for p in sc.params} | {"length", "width", "height",
                                                   "board_thickness"}
            assert m.args["name"] in names, (code, m)
