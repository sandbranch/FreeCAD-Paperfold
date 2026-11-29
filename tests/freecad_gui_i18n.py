"""The workbench in Swedish: FreeCAD started with its language set to
Swedish in a throwaway user config (run through tests/run_gui_i18n.sh,
which writes renders/i18n/user.cfg and passes it with -u).

Checks that FreeCAD really runs on that config, that the PaperFold
translations load (addLanguagePath + updateLocale in init_gui), and that
the user sees Swedish: command menu texts and tooltips, the workbench
menu, the task panel (title, group, labels from the style schema, choice
values shown translated while the value stays English), the fold and
layout panels. Logs to renders/gui_i18n.log (ending PAPERFOLD-I18N-OK),
screenshot renders/i18n_panel_sv.png.
"""

import os
import time
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(repo, "renders")
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, "gui_i18n.log"), "w", encoding="utf-8")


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

    try:
        from PySide import QtWidgets
    except ImportError:
        from PySide import QtGui as QtWidgets

    cfg = App.ConfigGet("UserParameter")
    say("user config", cfg)
    assert os.path.join("renders", "i18n", "user.cfg") in cfg, \
        "not running on the throwaway config; use tests/run_gui_i18n.sh"
    lang = App.ParamGet("User parameter:BaseApp/Preferences/General").GetString("Language")
    say("language", lang)
    assert lang == "Swedish", lang

    pkg = os.path.join(repo, "freecad")
    if pkg not in freecad.__path__:
        freecad.__path__.append(pkg)
    import freecad.paperfold.init_gui  # noqa: F401  (registers, installs translations)
    from freecad.paperfold.gui.i18n import translate

    # the lookup itself
    assert translate("PaperFold", "Style") == "Typ", translate("PaperFold", "Style")
    assert translate("PaperFoldStyle", "Regular slotted container (RSC)") == "Amerikanerlåda (RSC)"
    assert translate("App::Property", "Board caliper T") == "Materialtjocklek T"

    Gui.getMainWindow().resize(1600, 1150)
    Gui.activateWorkbench("PaperFoldWorkbench")
    pump(1.0)

    # commands: FreeCAD translates MenuText/ToolTip with the command name
    texts = {}
    for name in ("PaperFold_NewBox", "PaperFold_EditBox", "PaperFold_FoldPreview",
                 "PaperFold_SheetLayout", "PaperFold_ExportDieline", "PaperFold_SpecSheet"):
        action = Gui.Command.get(name).getAction()[0]
        texts[name] = (action.text(), action.toolTip())
        say(name, "->", action.text(), "|", action.toolTip()[:60])
    assert texts["PaperFold_NewBox"][0] == "Ny låda", texts["PaperFold_NewBox"]
    assert texts["PaperFold_SpecSheet"][0] == "Specifikationsblad...", texts
    assert "parametrisk låda" in texts["PaperFold_NewBox"][1]

    # the workbench menu shows the same texts
    mw = Gui.getMainWindow()
    # FreeCAD's own menus are Swedish too (the language switch itself)
    bar = [a.text().replace("&", "") for a in mw.menuBar().actions()]
    say("menu bar:", bar)
    assert "Arkiv" in bar, bar
    bar_actions = mw.menuBar().actions()  # keep the wrappers alive
    entry = next(a for a in bar_actions if a.text().replace("&", "") == "PaperFold")
    menu = entry.menu()
    pump(0.2)
    items = [a.text() for a in list(menu.actions()) if a.text()]
    say("menu PaperFold:", items)
    assert "Ny låda" in items and "Vikningsvy" in items, items

    # the task panel
    from freecad.paperfold.gui import commands

    App.newDocument("I18nTest")
    pump(0.5)
    Gui.runCommand("PaperFold_NewBox")
    pump(1.0)
    panel = commands.last_panel
    assert panel.form.windowTitle() == "PaperFold-låda", panel.form.windowTitle()
    assert panel.dims_box.title() == "Mått"
    assert panel.adv_toggle.text() == "Avancerat"
    labels = [panel.dim_labels[i].text() for i in range(4)]
    say("dimension labels", labels)
    assert labels[0] == "Längd L (invändig)" and labels[3] == "Materialtjocklek T", labels
    assert "Amerikanerlåda" in panel.style.currentText(), panel.style.currentText()
    p, w, auto = panel.fields["joint_panel"]
    shown = [w.itemText(i) for i in range(w.count())]
    say("joint_panel choices shown", shown, "value", w.currentData())
    assert shown == ["längd", "bredd"] and w.currentData() == "length"
    # choosing the translated item stores the English value
    w.setCurrentIndex(1)
    pump(0.5)
    assert panel.box.JointPanel == "width", panel.box.JointPanel
    auto_box = panel.fields["slot_width"][2]
    assert auto_box.text() == "auto" and auto_box.toolTip().startswith("Beräkna automatiskt:")
    status = panel.status.text()
    say("status", status)
    assert status.startswith("Ämne ") and "ritat från insidan" in status, status
    panel.adv_toggle.setChecked(True)
    pump(0.8)
    # the longer Swedish texts must not make the panel wider than a narrow dock
    from PySide import QtCore

    right = panel.form.mapTo(mw, QtCore.QPoint(panel.form.width(), 0)).x()
    say("panel right edge", right, "window width", mw.width(), "form width",
        panel.form.width(), "min hint", panel.form.minimumSizeHint().width())
    mw.grab().save(os.path.join(out, "i18n_panel_sv.png"))
    # a fresh config docks the task panel narrow (about 380 to 400 px,
    # depending on the fonts); the panel must not need more than that
    assert panel.form.minimumSizeHint().width() <= 420, panel.form.minimumSizeHint()
    # core messages (core.messages) and property editor texts
    from freecad.paperfold.core import get_schema
    from freecad.paperfold.core.messages import out_of_range
    from freecad.paperfold.gui.i18n import tr_core

    t = tr_core(out_of_range("slot_width").args[0], get_schema("0201"))
    say("out of range ->", t)
    assert t == "Slitsbredd utanför tillåtet intervall", t
    assert translate("App::Property", "Slot Width") == "Slitsbredd"
    # a property shared by styles with different labels has a neutral name
    assert translate("App::Property", "Lock Tab Count") == "Antal låsflikar"
    assert translate("App::Property", "Width of the slots between flaps") == \
        "Bredd på slitsarna mellan flikarna"
    sw = panel.fields["slot_width"]
    sw[2].setChecked(False)
    sw[1].setValue(5000.0)
    pump(0.3)
    assert not panel.apply()
    status = panel.status.text()
    say("error status", status)
    # the generator's own message, in Swedish too (which check trips first
    # depends on the order of the generator's checks)
    assert "Inte tillämpat: " in status and ("lämnar ingen panel" in status
                                             or "bredare än en panel" in status), status
    sw[2].setChecked(True)
    pump(0.3)
    assert panel.apply()
    path = os.path.join(out, "i18n_panel_sv.png")
    mw.grab().save(path)
    say("screenshot", path)
    assert panel.accept()
    pump(0.5)

    # fold panel and layout panel
    box = App.ActiveDocument.Objects[0]
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(box)
    Gui.runCommand("PaperFold_FoldPreview")
    pump(1.5)
    fold = commands.last_panel
    assert fold.form.windowTitle() == "Vikningsvy", fold.form.windowTitle()
    assert fold.sequential.text().startswith("Vik i steg"), fold.sequential.text()
    fold.slider.setValue(fold.slider.maximum())
    fold.apply()
    pump(0.5)
    rep = fold.report.toPlainText()
    say("fold report:", rep.replace("\n", " | ")[:400])
    assert "kontroll: OK" in rep and "invändigt (väggar/förslutningar)" in rep, rep
    fold.reject()
    pump(0.5)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(box)
    Gui.runCommand("PaperFold_SheetLayout")
    pump(1.0)
    lay = commands.last_panel
    assert lay.form.windowTitle() == "Arklayout"
    assert lay.common.text().startswith("Gemensam skärlinje"), lay.common.text()
    lay.update()
    pump(0.3)
    say("layout summary:", lay.report.text())
    assert "ämnen på" in lay.report.text() and "utnyttjande" in lay.report.text()
    lay.reject()
    pump(0.3)

    # specification sheet and dieline export follow the GUI language
    spec_svg = os.path.join(out, "i18n_spec_sv.svg")
    QtWidgets.QFileDialog.getSaveFileName = staticmethod(
        lambda *a, **k: (spec_svg, "SVG, mm (*.svg)"))
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(box)
    Gui.runCommand("PaperFold_SpecSheet")
    pump(0.3)
    with open(spec_svg, encoding="utf-8") as f:
        sheet = f.read()
    for want in ("Förpackningsspecifikation", "Anmärkningar", "Stållängd",
                 "Ritad sedd från lådans insida.", "Amerikanerlåda"):
        assert want in sheet, want
    assert "Packaging specification" not in sheet
    dieline = os.path.join(out, "i18n_export_sv.svg")
    QtWidgets.QFileDialog.getSaveFileName = staticmethod(
        lambda *a, **k: (dieline, "SVG, layered, mm (*.svg)"))
    Gui.runCommand("PaperFold_ExportDieline")
    pump(0.3)
    with open(dieline, encoding="utf-8") as f:
        assert "PaperFold stansritning:" in f.read()
    say("spec sheet and export in Swedish:", spec_svg, dieline)
    say("PAPERFOLD-I18N-OK")
except Exception:  # noqa: BLE001
    say(traceback.format_exc())
    say("PAPERFOLD-I18N-FAILED")
finally:
    log.close()
    os._exit(0)  # no save prompts, and nothing written back to the config
