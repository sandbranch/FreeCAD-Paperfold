"""View images of every style's fold preview at 0, 50 and 100 %, GUI.

    tests/run_freecad.sh --gui tests/freecad_gui_styles.py

Saves renders/styles/fold_<code>_<pct>.png (isometric, fitted) and logs to
renders/gui_styles.log, ending PAPERFOLD-GUISTYLES-OK.
"""

import os
import time
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(repo, "renders", "styles")
os.makedirs(out, exist_ok=True)
log = open(os.path.join(repo, "renders", "gui_styles.log"), "w", encoding="utf-8")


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

    Gui.getMainWindow().resize(1600, 1150)
    Gui.activateWorkbench("PaperFoldWorkbench")
    pump(1.0)
    from freecad.paperfold.core import STYLES
    from freecad.paperfold.fc import make_fold_preview, make_parametric_box
    from freecad.paperfold.fc.feature import line_sketches

    only = os.environ.get("PAPERFOLD_STYLES")
    for code in STYLES:
        tag = code.split()[-1].replace(".", "")
        if only and tag not in only.split(","):
            continue
        doc = App.newDocument("Styles" + tag)
        pump(0.5)
        dims = (60, 30, 120, 0.5) if code.startswith("ECMA") else (300, 200, 150, 4)
        if code.endswith(("0426", "0427")):
            dims = (300, 200, 100, 3)
        if code.startswith("ECMA B"):  # trays
            dims = (200, 150, 50, 0.5)
        box = make_parametric_box(code, *dims, doc=doc)
        if code.startswith("ECMA B"):
            # drawn from the outside, so the tray folds downwards: turn it
            # over to look into it
            box.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(1, 0, 0), 180))
        pv = make_fold_preview(box, 0.0)
        box.ViewObject.Visibility = False
        for s in line_sketches(box):
            s.ViewObject.Visibility = False
        for pct in (0, 50, 100):
            pv.Fraction = pct / 100
            doc.recompute()
            pump(0.4)
            view = Gui.ActiveDocument.ActiveView
            view.viewIsometric()
            view.fitAll()
            pump(0.6)
            path = os.path.join(out, f"fold_{tag}_{pct:03d}.png")
            view.saveImage(path, 1200, 900, "White")
            say(code, pct, "%:", path, os.path.getsize(path))
        say(code, "report:\n  " + "\n  ".join(pv.Report))
        assert pv.CheckOK, code
        App.closeDocument(doc.Name)
        pump(0.3)
    say("PAPERFOLD-GUISTYLES-OK")
except Exception:  # noqa: BLE001
    say(traceback.format_exc())
    say("PAPERFOLD-GUISTYLES-FAILED")
finally:
    log.close()
    os._exit(0)
