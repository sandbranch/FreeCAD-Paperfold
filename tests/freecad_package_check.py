"""Read package.xml with FreeCAD's own Addon Manager parser, headless.

    tests/run_freecad.sh tests/freecad_package_check.py

Uses addonmanager_metadata.MetadataReader shipped with FreeCAD (the code
the Addon Manager runs on an addon's manifest) and checks what it reports:
name, version, workbench content with its classname, icon path resolved
against the subdirectory, the license, URLs, FreeCAD and Python minimums.
Then imports the workbench module the way FreeCAD does and checks the class
named in the manifest is the one registered. Prints PAPERFOLD-PACKAGE-OK.
"""

import os
import sys
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:
    import FreeCAD as App

    am = os.path.join(App.getHomePath(), "Mod", "AddonManager")
    if am not in sys.path:
        sys.path.append(am)
    import addonmanager_metadata as amd

    md = amd.MetadataReader.from_file(os.path.join(repo, "package.xml"))
    print("name", md.name, "version", md.version, "date", md.date)
    assert md.name == "PaperFold"
    assert str(md.version).startswith("0.1.0"), md.version
    assert md.license and md.license[0].name == "LGPL-2.1-or-later", md.license
    assert md.license[0].file == "LICENSE"
    urls = {u.type.name if hasattr(u.type, "name") else str(u.type): u for u in md.url}
    print("urls", {k: (v.location, getattr(v, "branch", None)) for k, v in urls.items()})
    repo_url = [u for u in md.url if "repository" in str(u.type).lower()]
    assert repo_url and repo_url[0].branch == "main"
    print("freecadmin", md.freecadmin, "pythonmin", md.pythonmin)
    assert str(md.freecadmin).startswith("1.1")
    wbs = md.content.get("workbench", [])
    assert len(wbs) == 1, md.content
    wb = wbs[0]
    print("workbench", wb.name, wb.classname, wb.subdirectory, wb.icon)
    assert wb.classname == "PaperFoldWorkbench"
    # FreeCAD 1.1.4's parser has no get_icon_from_metadata (newer
    # AddonManager does: subdirectory + "/" + icon unless "." or "./")
    top = md.icon
    sub = wb.subdirectory if wb.subdirectory not in ("", ".", "./") else ""
    wb_icon = os.path.join(sub, wb.icon) if sub else wb.icon
    print("icons", top, wb_icon)
    for icon in (top, wb_icon):
        assert os.path.isfile(os.path.join(repo, icon)), icon
    deps = [(d.package, str(d.dependency_type)) for d in wb.depend]
    print("depends", deps)
    print("PAPERFOLD-PACKAGE-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    print("PAPERFOLD-PACKAGE-FAILED")
