"""Workbench translations: the generated schema texts, the .ts files and
the compiled .qm files stay in step with the code (no FreeCAD needed)."""

import ast
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = pathlib.Path(__file__).parents[1]
PKG = ROOT / "freecad" / "paperfold"
TR = PKG / "resources" / "translations"
LOCALES = sorted(p.stem.split("_", 1)[1] for p in TR.glob("PaperFold_*.ts"))


def marked_strings() -> set[tuple[str, str]]:
    """(context, text) of every translate()/QT_TRANSLATE_NOOP() call with
    literal arguments in the package, as lupdate sees them."""
    out = set()
    for f in PKG.rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("translate", "QT_TRANSLATE_NOOP")
                    and len(node.args) == 2
                    and all(isinstance(a, ast.Constant) and isinstance(a.value, str)
                            for a in node.args)):
                out.add((node.args[0].value, node.args[1].value))
    return out


def ts_messages(path) -> dict[tuple[str, str], ET.Element]:
    root = ET.parse(path).getroot()
    return {(c.find("name").text, m.find("source").text): m.find("translation")
            for c in root.findall("context") for m in c.findall("message")}


def test_schema_strings_up_to_date():
    sys.path.insert(0, str(ROOT / "tools"))
    import gen_schema_strings

    current = (PKG / "gui" / "_schema_strings.py").read_text(encoding="utf-8")
    assert current == gen_schema_strings.render(), \
        "run: python3 tools/gen_schema_strings.py, then tools/update_translations.sh"


def test_template_matches_code():
    msgs = ts_messages(TR / "PaperFold.ts")
    marked = marked_strings()
    assert marked - set(msgs) == set(), "run tools/update_translations.sh"
    assert set(msgs) - marked == set(), "obsolete texts in the template"
    assert len(marked) > 300


def test_swedish_present():
    assert "sv-SE" in LOCALES  # FreeCAD's code for Swedish (Translator.cpp)


@pytest.mark.parametrize("locale", LOCALES)
def test_translation_complete(locale):
    msgs = ts_messages(TR / f"PaperFold_{locale}.ts")
    assert set(msgs) == marked_strings()
    for (ctx, src), tr in msgs.items():
        assert tr.get("type") is None and tr.text, (ctx, src)
        # format placeholders kept
        assert set(re.findall(r"\{\w+\}", src)) == set(re.findall(r"\{\w+\}", tr.text)), src
        assert chr(0x2013) not in tr.text and chr(0x2014) not in tr.text, src
        # file dialog filters keep their patterns
        assert re.findall(r"\(\*\.\w+\)", src) == re.findall(r"\(\*\.\w+\)", tr.text), src


@pytest.mark.parametrize("locale", LOCALES)
def test_qm_compiled_from_ts(locale):
    """Every translation is in the .qm (Qt stores them as UTF-16BE), so the
    .qm was compiled from the current .ts."""
    qm = (TR / f"PaperFold_{locale}.qm").read_bytes()
    assert qm[:16] == bytes.fromhex("3cb86418caef9c95cd211cbf60a1bddd")  # Qt .qm magic
    for (ctx, src), tr in ts_messages(TR / f"PaperFold_{locale}.ts").items():
        if tr.text != src:
            assert tr.text.encode("utf-16-be") in qm, (ctx, src)


def test_shared_property_names_are_neutral():
    """FreeCAD's property editor shows one name per property, so an option
    shared by styles with different labels needs a neutral label
    (params.SHARED_LABELS), and the property name's translation must be
    that label's translation, not one style's wording."""
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "tools"))
    from collections import defaultdict

    import gen_schema_strings as gss
    from freecad.paperfold.core import SCHEMAS
    from freecad.paperfold.core.params import SHARED_LABELS

    labels = defaultdict(set)
    for sc in SCHEMAS.values():
        for p in sc.params:
            labels[p.name].add(p.label)
    differing = {n for n, ls in labels.items() if len(ls) > 1}
    assert differing == set(SHARED_LABELS), differing ^ set(SHARED_LABELS)
    for locale in LOCALES:
        msgs = ts_messages(TR / f"PaperFold_{locale}.ts")
        for name, label in SHARED_LABELS.items():
            prop = "".join(w.capitalize() for w in name.split("_"))
            want = msgs[("PaperFoldStyle", label)].text
            got = msgs[("App::Property", gss.display_name(prop))].text
            assert got == want, (name, got, want)
