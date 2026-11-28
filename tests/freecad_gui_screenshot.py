"""Run the bare macro in the FreeCAD GUI and save screenshots.

    xvfb-run -a -s "-screen 0 1600x1200x24" \
        flatpak run --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/freecad_gui_screenshot.py

Qt's offscreen platform has no GL context in this FreeCAD build ("No valid
GL context found!" and saveImage hangs), so a virtual X server is used.
print() goes to the Report view in the GUI, so this logs to
renders/gui_screenshot.log and ends with PAPERFOLD-GUI-OK there. Images:
renders/gui_0201.png and renders/gui_ecma.png.
"""

import os
import time
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(repo, "renders")
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, "gui_screenshot.log"), "w", encoding="utf-8")


def say(*a):
    log.write(" ".join(str(x) for x in a) + "\n")
    log.flush()


try:
    import FreeCAD as App
    import FreeCADGui as Gui

    macro = os.path.join(repo, "macros", "PaperFold_MakeBox.FCMacro")
    src = open(macro, encoding="utf-8").read()
    for tag, edits in (
        ("0201", {}),
        ("ecma", {"STYLE": '"A20.20.03.01"', "LENGTH": "60.0", "WIDTH": "30.0",
                  "HEIGHT": "120.0", "BOARD_THICKNESS": "0.5"}),
    ):
        App.newDocument("PaperFold_" + tag)
        text = src
        for k, v in edits.items():
            line = next(ln for ln in text.splitlines() if ln.startswith(k + " "))
            text = text.replace(line, f"{k} = {v}")
        exec(compile(text, macro, "exec"), {"__file__": macro, "__name__": "__main__"})
        doc = App.ActiveDocument
        part = next(o for o in doc.Objects if o.TypeId == "App::Part")
        styles = {sk.LineClass: (sk.ViewObject.DrawStyle, tuple(round(c, 2) for c in sk.ViewObject.LineColor[:3]))
                  for sk in part.Group}
        say(tag, part.Label, part.Style, "sketches:", styles)
        # let the new MDI view get its real size before fitting the camera,
        # otherwise fitAll() can frame nothing
        for _ in range(3):
            Gui.updateGui()
            time.sleep(0.5)
        view = Gui.ActiveDocument.ActiveView
        view.viewTop()
        view.fitAll()
        Gui.updateGui()
        time.sleep(0.5)
        say("view of", Gui.ActiveDocument.Document.Name, "camera:",
            " ".join(view.getCamera().split()))
        path = os.path.join(out, f"gui_{tag}.png")
        view.saveImage(path, 1400, 1000, "White")
        say("saved", path, os.path.getsize(path))
    say("PAPERFOLD-GUI-OK")
except Exception:  # noqa: BLE001
    say(traceback.format_exc())
    say("PAPERFOLD-GUI-FAILED")
finally:
    log.close()
    os._exit(0)
