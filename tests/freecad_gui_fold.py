"""Drive the fold preview command and panel in the real FreeCAD GUI.

    tests/run_freecad.sh --gui tests/freecad_gui_fold.py

For a FEFCO 0201 and an ECMA reverse tuck end: select the Box, run "Fold
preview", move the slider to 0, 50 and 100 % (setValue on the widget, so
the panel's own signal and timer run), save an isometric view image at
each (renders/fold_<style>_<pct>.png), check the report shows in the panel
and the faces are coloured by panel kind, accept. Then edit and cancel
(Fraction restored) and cancel a new preview (removed, Box shown again).
Logs to renders/gui_fold.log, ending PAPERFOLD-GUIFOLD-OK.
"""

import os
import time
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(repo, "renders")
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, "gui_fold.log"), "w", encoding="utf-8")


def say(*a):
    log.write(" ".join(str(x) for x in a) + "\n")
    log.flush()


def pump(seconds=0.5):
    import FreeCADGui as Gui

    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        time.sleep(0.05)


def view_shot(name, iso=True):
    import FreeCADGui as Gui

    view = Gui.ActiveDocument.ActiveView
    if iso:
        view.viewIsometric()
    view.fitAll()
    pump(0.6)
    path = os.path.join(out, f"fold_{name}.png")
    view.saveImage(path, 1400, 1000, "White")
    say("view image", path, os.path.getsize(path))


def shot(name):
    import FreeCADGui as Gui

    pump(0.6)
    path = os.path.join(out, f"fold_{name}.png")
    Gui.getMainWindow().grab().save(path)
    say("screenshot", path, os.path.getsize(path))


try:
    import freecad
    import FreeCAD as App
    import FreeCADGui as Gui

    pkg = os.path.join(repo, "freecad")
    if pkg not in freecad.__path__:
        freecad.__path__.append(pkg)
    import freecad.paperfold.init_gui  # noqa: F401  (registers the workbench)

    Gui.getMainWindow().resize(1600, 1150)
    Gui.activateWorkbench("PaperFoldWorkbench")
    pump(1.0)
    assert "PaperFold_FoldPreview" in Gui.listCommands()
    from freecad.paperfold.fc import make_parametric_box
    from freecad.paperfold.fc.feature import line_sketches
    from freecad.paperfold.fc.preview import previews_of
    from freecad.paperfold.gui import commands

    doc = App.newDocument("FoldGui")
    pump(1.0)

    for tag, style, dims, kw in (("0201", "0201", (300, 200, 150, 4), {}),
                                 ("ecma", "A20.20.03.01", (60, 30, 120, 0.5),
                                  {"dimensions": "inside"})):
        box = make_parametric_box(style, *dims, doc=doc, **kw)
        pump(0.5)
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, box.Name)
        assert Gui.Command.get("PaperFold_FoldPreview").isActive()
        Gui.runCommand("PaperFold_FoldPreview")
        pump(1.0)
        panel = commands.last_panel
        assert Gui.Control.activeDialog(), "no task dialog"
        pv = panel.obj
        assert previews_of(box) == [pv] and panel.new
        assert not box.ViewObject.Visibility
        assert all(not s.ViewObject.Visibility for s in line_sketches(box))
        text = panel.report.toPlainText()
        assert "inside (walls/closures)" in text, text
        say(f"[{tag}] report in panel:\n  " + text.replace("\n", "\n  "))
        nfaces = len(pv.Shape.Faces)
        mats = pv.ViewObject.ShapeAppearance
        assert len(mats) == nfaces, (len(mats), nfaces)
        kinds = {tuple(round(c, 2) for c in m.DiffuseColor[:3]) for m in mats}
        assert len(kinds) == 3, kinds  # walls, flaps, joint tab
        say(f"[{tag}] {nfaces} faces coloured, {len(kinds)} colours")
        for pct in (0, 50, 100):
            panel.slider.setValue(pct)
            pump(0.4)
            assert abs(pv.Fraction - pct / 100) < 1e-9, pv.Fraction
            view_shot(f"{tag}_{pct:03d}")
        shot(f"{tag}_panel")
        assert panel.accept()
        pump(0.5)
        assert not Gui.Control.activeDialog()
        assert pv.Fraction == 1.0
        say(f"[{tag}] accepted, interference {pv.InterferenceVolume:.3f} mm^3:",
            list(pv.Interferences))

        # edit, move the slider, cancel: Fraction restored
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, pv.Name)
        Gui.runCommand("PaperFold_FoldPreview")  # existing preview: opens it
        pump(0.8)
        panel = commands.last_panel
        assert panel.obj is pv and not panel.new
        panel.slider.setValue(30)
        pump(0.4)
        assert abs(pv.Fraction - 0.3) < 1e-9
        assert panel.reject()
        pump(0.5)
        assert pv.Fraction == 1.0, pv.Fraction
        say(f"[{tag}] edit cancelled, Fraction back to 1")
        pv.ViewObject.Visibility = False

    # a new preview cancelled: removed, Box shown again
    box = make_parametric_box("0201", 200, 150, 100, 3, doc=doc)
    pump(0.5)
    names = sorted(o.Name for o in doc.Objects)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, box.Name)
    Gui.runCommand("PaperFold_FoldPreview")
    pump(0.8)
    assert len(doc.Objects) == len(names) + 1
    assert commands.last_panel.reject()
    pump(0.5)
    assert sorted(o.Name for o in doc.Objects) == names
    assert box.ViewObject.Visibility
    say("new preview cancelled: removed, Box visible again")

    say("PAPERFOLD-GUIFOLD-OK")
except Exception:  # noqa: BLE001
    say(traceback.format_exc())
    say("PAPERFOLD-GUIFOLD-FAILED")
finally:
    log.close()
    os._exit(0)
