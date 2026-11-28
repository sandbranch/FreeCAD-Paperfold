"""package.xml against the Addon Manager manifest rules (FreeCAD Addon
Academy, "Addon Manifest", Source/Topics/Structuring/Manifest), checked
without FreeCAD. tests/freecad_package_check.py also reads it with
FreeCAD's own Addon Manager parser."""

import pathlib
import re
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).parents[1]
NS = {"p": "https://wiki.freecad.org/Package_Metadata"}


def pkg():
    return ET.parse(ROOT / "package.xml").getroot()


def text(el, tag):
    found = el.find(f"p:{tag}", NS)
    return None if found is None else (found.text or "").strip()


def test_root_and_required_tags():
    root = pkg()
    assert root.tag == "{%s}package" % NS["p"] and root.get("format") == "1"
    for tag in ("name", "version", "date", "description", "maintainer", "license",
                "icon", "content"):
        assert root.find(f"p:{tag}", NS) is not None, tag


def test_values():
    root = pkg()
    name = text(root, "name")
    assert name and not set(name) & set('/\\?%*:|"<>')
    # SemVer 2.0 (or CalVer); keep in step with pyproject's version
    assert re.fullmatch(r"\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?", text(root, "version"))
    assert re.fullmatch(r"\d{4}[-.]\d{2}[-.]\d{2}", text(root, "date"))
    assert "<" not in text(root, "description")
    m = root.find("p:maintainer", NS)
    assert re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]+", m.get("email"))
    lic = root.find("p:license", NS)
    assert lic.text.strip() == "LGPL-2.1-or-later"
    assert (ROOT / lic.get("file")).is_file()
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in (ROOT / lic.get("file")).read_text()
    assert "Version 2.1" in (ROOT / lic.get("file")).read_text()
    assert re.fullmatch(r"\d+\.\d+\.\d+", text(root, "freecadmin"))
    assert re.fullmatch(r"3\.\d+", text(root, "pythonmin"))


def test_urls():
    urls = {u.get("type"): u for u in pkg().findall("p:url", NS)}
    repo = urls["repository"]
    assert repo.get("branch") == "main"
    assert repo.text.strip().startswith("https://github.com/sandbranch/FreeCAD-Paperfold")
    assert "/raw/main/README.md" in urls["readme"].text  # a raw Markdown link


def test_icons_exist_and_are_svg():
    root = pkg()
    top = ROOT / text(root, "icon")
    assert top.is_file() and top.read_text().lstrip().startswith(("<svg", "<?xml"))
    wb = root.find("p:content/p:workbench", NS)
    sub = text(wb, "subdirectory") or text(wb, "name")
    assert (ROOT / sub / text(wb, "icon")).is_file()  # relative to the content folder


def test_workbench_classname_matches_init_gui():
    wb = pkg().find("p:content/p:workbench", NS)
    cls = text(wb, "classname")
    src = (ROOT / "freecad" / "paperfold" / "init_gui.py").read_text()
    assert re.search(rf"^class {cls}\(Gui\.Workbench\):", src, re.M)
    assert f"Gui.addWorkbench({cls}())" in src


def test_command_icons_exist():
    src = (ROOT / "freecad" / "paperfold" / "gui" / "commands.py").read_text()
    names = set(re.findall(r'icon\("([A-Za-z_]+)"\)', src))
    assert names
    for n in names:
        assert (ROOT / "freecad" / "paperfold" / "resources" / "icons" / f"{n}.svg").is_file(), n


def test_modern_layout_no_top_level_python():
    assert not (ROOT / "InitGui.py").exists() and not (ROOT / "Init.py").exists()
    assert not (ROOT / "freecad" / "__init__.py").exists()  # namespace package
    assert (ROOT / "freecad" / "paperfold" / "__init__.py").is_file()


def test_version_matches_pyproject():
    v = text(pkg(), "version")
    py = (ROOT / "pyproject.toml").read_text()
    m = re.search(r'^version = "([^"]+)"', py, re.M)
    # PEP 440 0.1.0.dev0 and SemVer 0.1.0-dev name the same pre-release
    assert m and m.group(1).split(".dev")[0] == v.split("-")[0]
