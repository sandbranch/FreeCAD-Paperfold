"""Sheet layout command and task panel in the GUI.

    tests/run_freecad.sh --gui tests/freecad_gui_layout.py

Selects a Box, runs PaperFold_SheetLayout, changes the sheet size and
common line in the panel (the live report follows), accepts, checks the
Part, and saves renders/layout_panel.png and renders/layout_sheet.png.
Logs to renders/gui_layout.log, ending PAPERFOLD-GUILAYOUT-OK.
"""

import os
import time
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(repo, "renders")
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, "gui_layout.log"), "w", encoding="utf-8")


def say(*a):
    log.write(" ".join(str(x) for x in a) + "\n")
    log.flush()


def pump(seconds=0.5):
    import FreeCADGui as Gui

    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        time.sleep(0.05)


try:
    import freecad
    import FreeCAD as App
    import FreeCADGui as Gui

    pkg = os.path.join(repo, "freecad")
    if pkg not in freecad.__path__:
        freecad.__path__.append(pkg)
    import freecad.paperfold.init_gui  # noqa: F401

    mw = Gui.getMainWindow()
    mw.resize(1600, 1150)
    Gui.activateWorkbench("PaperFoldWorkbench")
    pump(1.0)
    from freecad.paperfold.fc import make_parametric_box
    from freecad.paperfold.fc.feature import child_sketches
    from freecad.paperfold.gui import commands

    doc = App.newDocument("LayoutGui")
    box = make_parametric_box("0427", 200, 150, 60, 3, doc=doc)
    doc.recompute()
    Gui.ActiveDocument.ActiveView.viewTop()
    Gui.ActiveDocument.ActiveView.fitAll()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(box)
    pump(0.5)
    Gui.runCommand("PaperFold_SheetLayout")
    pump(1.0)
    panel = commands.last_panel
    first = panel.report.text()
    say("default report:", first)
    panel.width.setValue(1400)
    panel.height.setValue(1000)
    panel.common.setChecked(True)
    pump(1.0)
    second = panel.report.text()
    say("after edit:", second)
    assert "blanks on 1400 x 1000" in second and "common line saves" in second, second
    assert not panel.gutter.isEnabled()
    pump(0.3)
    mw.grab().save(os.path.join(out, "layout_panel.png"))
    n_before = len(doc.Objects)
    assert panel.accept()
    pump(0.8)
    part = panel.part
    assert part is not None and part.Count >= 2 and part.CommonLine
    assert len(doc.Objects) > n_before
    say("part:", part.Label, part.Summary)
    box.ViewObject.Visibility = False
    for s in child_sketches(box):
        s.ViewObject.Visibility = False
    view = Gui.ActiveDocument.ActiveView
    view.viewTop()
    view.fitAll()
    pump(0.8)
    view.saveImage(os.path.join(out, "layout_sheet.png"), 1400, 1100, "White")
    say("saved", os.path.join(out, "layout_sheet.png"))
    App.closeDocument(doc.Name)
    say("PAPERFOLD-GUILAYOUT-OK")
except Exception:  # noqa: BLE001
    say(traceback.format_exc())
    say("PAPERFOLD-GUILAYOUT-FAILED")
finally:
    log.close()
    os._exit(0)
