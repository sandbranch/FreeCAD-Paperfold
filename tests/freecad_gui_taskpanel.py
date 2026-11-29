"""Drive the PaperFold workbench and task panel in the real FreeCAD GUI.

    xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \
        --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/freecad_gui_taskpanel.py

Loads init_gui from the checkout, activates the workbench, runs "New box",
sets fields in the panel the way a user would (setValue on the widgets, so
the panel's own signals and preview timer run), checks the Box follows
(live preview), checks invalid input is refused, accepts; then edits and
cancels, switches style, cancels a new box, and exports through the export
command with the file dialog stubbed. Logs to renders/gui_taskpanel.log
(ending PAPERFOLD-TASKPANEL-OK) and saves screenshots renders/panel_*.png.
"""

import os
import time
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(repo, "renders")
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, "gui_taskpanel.log"), "w", encoding="utf-8")


def say(*a):
    log.write(" ".join(str(x) for x in a) + "\n")
    log.flush()


def pump(seconds=0.5):
    import FreeCADGui as Gui

    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        time.sleep(0.05)


def shot(name):
    import FreeCADGui as Gui

    pump(0.6)
    path = os.path.join(out, f"panel_{name}.png")
    Gui.getMainWindow().grab().save(path)
    say("screenshot", path, os.path.getsize(path))


def view_shot(name):
    import FreeCADGui as Gui

    view = Gui.ActiveDocument.ActiveView
    view.viewTop()
    view.fitAll()
    pump(0.6)
    path = os.path.join(out, f"panel_{name}.png")
    view.saveImage(path, 1400, 1000, "White")
    say("view image", path, os.path.getsize(path))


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
    say("workbench", Gui.activeWorkbench().MenuText)
    for c in ("PaperFold_NewBox", "PaperFold_EditBox", "PaperFold_ExportDieline",
              "PaperFold_SpecSheet"):
        assert c in Gui.listCommands(), c
    from freecad.paperfold.fc.feature import line_sketches, option_properties, pattern_of
    from freecad.paperfold.gui import commands

    doc = App.newDocument("PanelTest")
    pump(1.0)

    # 1. New box: panel opens with a default 0201
    Gui.runCommand("PaperFold_NewBox")
    pump(1.0)
    panel = commands.last_panel
    assert Gui.Control.activeDialog(), "no task dialog"
    box = panel.box
    cut = next(s for s in line_sketches(box) if s.LineClass == "Cut")
    say("new box", box.Label, box.Style, "fields", list(panel.fields))
    assert [panel.dim_labels[i].text() for i in range(3)][0].startswith("Length L")
    shot("new_0201")

    # 1b. style browser: open for a new box, one thumbnail per style;
    # clicking one switches the style, and the combo moves the selection
    from freecad.paperfold.core import STYLES

    br = panel.browser
    assert br is not None and br.isVisible() and br.count() == len(STYLES), br
    assert not br.item(0).icon().isNull()
    say("browser items", br.count(), "panel min width", panel.form.minimumSizeHint().width())
    assert panel.form.minimumSizeHint().width() <= 420
    i427 = next(i for i in range(br.count()) if br.item(i).text() == "FEFCO 0427")
    br.itemClicked.emit(br.item(i427))
    pump(0.6)
    assert box.Style == "FEFCO 0427", box.Style
    shot("browser_0427")
    panel.form.grab().save(os.path.join(out, "panel_browser_form.png"))
    panel.style.setCurrentIndex(panel.style.findData("FEFCO 0201"))
    pump(0.6)
    assert box.Style == "FEFCO 0201" and br.currentItem().text() == "FEFCO 0201"
    panel.browse_toggle.setChecked(False)
    assert not br.isVisible()

    # 2. live preview: typing a height updates the Box after the delay
    len0 = cut.Shape.Length
    panel.height.setValue(180)
    assert box.Height.Value == 150, "applied before the preview delay"
    pump(0.6)
    assert box.Height.Value == 180, box.Height
    assert cut.Shape.Length > len0
    say("live preview: height 180 applied, cut length", round(len0, 1), "->",
        round(cut.Shape.Length, 1))

    # 3. advanced section: explicit value, and an auto field un-ticked
    panel.adv_toggle.setChecked(True)
    p, w, auto = panel.fields["joint_gap"]
    assert auto.isChecked() and abs(w.value() - 3) < 1e-9  # auto: max(3, 0.75 T)
    auto.setChecked(False)
    w.setValue(6)
    p, w, auto = panel.fields["slot_width"]
    assert auto.isChecked() and not w.isEnabled() and abs(w.value() - 4) < 1e-9
    auto.setChecked(False)
    w.setValue(5)
    pump(0.6)
    assert abs(box.JointGap.Value - 6) < 1e-9 and not box.SlotWidthAuto
    assert pattern_of(box).metadata["slot_width"] == 5
    say("advanced: joint gap 6, slot width 5 applied")
    shot("advanced_0201")

    # 4. invalid input is refused with a message, Box keeps last good values
    panel.length.setValue(0)
    pump(0.6)
    assert panel.error and "length" in panel.error, panel.error
    assert box.Length.Value == 300 and "Invalid" not in box.State
    say("invalid length refused:", panel.error)
    shot("invalid")
    panel.length.setValue(320)
    pump(0.6)
    assert not panel.error

    # 5. OK
    assert panel.accept()
    pump(0.5)
    assert not Gui.Control.activeDialog()
    assert box.Length.Value == 320 and box.Height.Value == 180
    say("accepted:", box.Label, box.Length, box.Height, "undo:", doc.UndoNames)
    view_shot("view_0201")

    # 6. edit, switch style to ECMA, then Cancel restores the 0201
    Gui.ActiveDocument.setEdit(box.Name, 0)
    pump(1.0)
    panel = commands.last_panel
    assert panel.box is box and not panel.new
    panel.style.setCurrentIndex(panel.style.findData("ECMA A20.20.03.01"))
    pump(0.2)
    assert "dimensions" in panel.fields and panel.fields["dimensions"][0].main
    assert panel.dim_labels[0].text().startswith("A ")
    for f, v in ((panel.length, 60), (panel.width, 30), (panel.height, 120),
                 (panel.thickness, 0.5)):
        f.setValue(v)
    panel.fields["dimensions"][1].setCurrentIndex(1)  # inside
    pump(0.6)
    assert box.Style == "ECMA A20.20.03.01" and box.Dimensions == "inside"
    arcs = [g for g in cut.Geometry if "ArcOfCircle" in g.TypeId]
    assert len(arcs) == 4
    say("edit: style ECMA previewed,", len(cut.Geometry), "cut edges,", len(arcs), "arcs")
    panel.adv_toggle.setChecked(True)
    shot("edit_ecma")
    view_shot("view_ecma_preview")
    assert panel.reject()
    pump(0.5)
    assert box.Style == "FEFCO 0201" and box.Height.Value == 180 and box.Length.Value == 320
    assert "TuckLength" not in option_properties(box) and abs(box.JointGap.Value - 6) < 1e-9
    assert abs(box.SlotWidth.Value - 5) < 1e-9 and not box.SlotWidthAuto
    say("cancel restored:", box.Style, box.Length, box.Height, "JointGap", box.JointGap)

    # 7. edit again, ECMA, OK
    Gui.ActiveDocument.setEdit(box.Name, 0)
    pump(1.0)
    panel = commands.last_panel
    panel.style.setCurrentIndex(panel.style.findData("ECMA A20.20.03.01"))
    for f, v in ((panel.length, 60), (panel.width, 30), (panel.height, 120),
                 (panel.thickness, 0.5)):
        f.setValue(v)
    assert panel.accept()
    pump(0.5)
    assert box.Style == "ECMA A20.20.03.01" and box.Height.Value == 120
    say("accepted ECMA:", counts := {s.LineClass: len(s.Geometry) for s in line_sketches(box)})

    # 8. New box, Cancel: nothing left behind
    names = sorted(o.Name for o in doc.Objects)
    Gui.runCommand("PaperFold_NewBox")
    pump(1.0)
    assert len(doc.Objects) == len(names) + 6  # Box, 4 line sketches, grain sketch
    assert commands.last_panel.reject()
    pump(0.5)
    assert sorted(o.Name for o in doc.Objects) == names, [o.Name for o in doc.Objects]
    say("new box cancelled, objects back to", names)

    # 9. tree: Box claims its sketches
    claimed = [o.Name for o in box.ViewObject.claimChildren()]
    assert len(claimed) == 5, claimed  # 4 line sketches and the grain sketch
    say("tree children of", box.Name, claimed)

    # 10. export command, file dialog stubbed
    try:
        from PySide import QtWidgets
    except ImportError:
        from PySide import QtGui as QtWidgets
    target = os.path.join(out, "panel_export.dxf")
    QtWidgets.QFileDialog.getSaveFileName = staticmethod(
        lambda *a, **k: (target, "DXF R12 (*.dxf)"))
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, cut.Name)
    assert Gui.Command.get("PaperFold_ExportDieline").isActive()
    if os.path.exists(target):
        os.remove(target)
    Gui.runCommand("PaperFold_ExportDieline")
    pump(0.3)
    text = open(target).read()
    assert "CREASE_MOUNTAIN" in text and "\nARC\n" in text
    say("export command wrote", target, len(text), "bytes")
    # CFF2 through the dialog's filter, no extension typed
    target2 = os.path.join(out, "panel_export")
    QtWidgets.QFileDialog.getSaveFileName = staticmethod(
        lambda *a, **k: (target2, "CFF2 die file (*.cf2)"))
    if os.path.exists(target2 + ".cf2"):
        os.remove(target2 + ".cf2")
    Gui.runCommand("PaperFold_ExportDieline")
    pump(0.3)
    text2 = open(target2 + ".cf2").read()
    assert text2.startswith("$BOF\nV2\n") and text2.rstrip().endswith("$EOF")
    assert "\nA,2,1,0," in text2 and "\nL,2,2,0," in text2
    say("export command wrote", target2 + ".cf2", len(text2), "bytes")

    # 11. specification sheet command, PDF chosen by filter, no extension
    target3 = os.path.join(out, "panel_spec")
    QtWidgets.QFileDialog.getSaveFileName = staticmethod(
        lambda *a, **k: (target3, "PDF (*.pdf)"))
    if os.path.exists(target3 + ".pdf"):
        os.remove(target3 + ".pdf")
    assert Gui.Command.get("PaperFold_SpecSheet").isActive()
    Gui.runCommand("PaperFold_SpecSheet")
    pump(0.3)
    data = open(target3 + ".pdf", "rb").read()
    assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF")
    say("spec sheet command wrote", target3 + ".pdf", len(data), "bytes")

    shot("final")
    say("PAPERFOLD-TASKPANEL-OK")
except Exception:  # noqa: BLE001
    say(traceback.format_exc())
    say("PAPERFOLD-TASKPANEL-FAILED")
finally:
    log.close()
    os._exit(0)
