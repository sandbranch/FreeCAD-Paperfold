"""Time the FreeCAD side per style: Box recompute and fold preview.

    tests/run_freecad.sh tools/perf_check.py
    PAPERFOLD_STYLES=0427.1,0601 tests/run_freecad.sh tools/perf_check.py

For every style, at its sample size: creating and recomputing a Box, a
recompute after a height change, the fold preview recompute at fraction
1 (with the OCCT interference check), at 0.5, and a slider-like step
(0.5 -> 0.6). Prints a table (seconds, best of 3 where repeatable) and
flags anything over 0.5 s. Also times the pure-Python parts at fraction 1
(pattern generation, fold, check) so a slow step can be placed. Prints
PAPERFOLD-PERF-OK at the end (timings are not asserted).

Measured 2026-11-29 (FreeCAD 1.1.4 flatpak, headless): every step of
every style under 0.26 s (largest: 0427.1, 22 panels, preview 0.22 s;
0711 fold at 1 with the OCCT check 0.22 s; a slider step under 0.03 s).
The first Box of a session takes about 6 s, all of it inside FreeCAD's
own Document.addObject (cProfile: 5.86 s of 5.90 s; FreeCAD loading
its object types on first use), not in PaperFold's code.
"""

import os
import time
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import freecad  # noqa: E402

pkg = os.path.join(repo, "freecad")
if pkg not in freecad.__path__:
    freecad.__path__.append(pkg)

import FreeCAD as App  # noqa: E402

from freecad.paperfold.core import STYLES  # noqa: E402
from freecad.paperfold.core import fold as kin  # noqa: E402
from freecad.paperfold.fc import make_fold_preview, make_parametric_box  # noqa: E402

LIMIT = 0.5


def dims(code):
    if code.startswith("ECMA B"):
        return (200, 150, 50, 0.5)
    if code.startswith("ECMA"):
        return (60, 30, 120, 0.5)
    if code.endswith(("0426", "0427", "0427.1", "0421")):
        return (300, 200, 100, 3)
    return (300, 200, 150, 4)


def timed(fn, repeat=1):
    best = None
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        dt = time.perf_counter() - t0
        best = dt if best is None or dt < best else best
    return best


try:
    # FreeCADCmd's argv holds its own options; pick styles by environment
    only = [o for o in os.environ.get("PAPERFOLD_STYLES", "").split(",") if o]
    # warm up: the first Box loads Part, Sketcher and the workbench modules
    t0 = time.perf_counter()
    wdoc = App.newDocument("Warmup")
    make_fold_preview(make_parametric_box("0201", 300, 200, 150, 4, doc=wdoc), 1.0, doc=wdoc)
    App.closeDocument(wdoc.Name)
    print("first Box and preview (module loading): %.3f s" % (time.perf_counter() - t0))
    rows = []
    for code in STYLES:
        if only and not any(code.endswith(o) for o in only):
            continue
        doc = App.newDocument("Perf")
        d = dims(code)
        holder = {}

        def create():
            holder["box"] = make_parametric_box(code, *d, doc=doc)
            doc.recompute()

        t_create = timed(create)
        box = holder["box"]

        def height():
            box.Height = box.Height.Value + 1
            doc.recompute()

        t_height = timed(height, 3)

        def preview():
            holder["pv"] = make_fold_preview(box, 1.0, doc=doc)

        t_pv1 = timed(preview)
        pv = holder["pv"]

        def at(f):
            def run():
                pv.Fraction = f
                doc.recompute()
            return run

        def full():
            pv.Fraction = 0.99
            doc.recompute()
            pv.Fraction = 1.0
            t0 = time.perf_counter()
            doc.recompute()
            holder["t"] = time.perf_counter() - t0

        full()
        t_full = holder["t"]
        t_half = timed(at(0.5), 1)
        t_step = timed(lambda: (at(0.6)(), at(0.5)()), 3) / 2
        pat = STYLES[code](*d)
        t_gen = timed(lambda: STYLES[code](*d), 3)
        t_fold = timed(lambda: kin.fold(pat, 1.0), 3)
        t_check = timed(lambda: kin.check(pat), 3)
        rows.append((code, len(pat.panels), t_create, t_height, t_pv1, t_full, t_half, t_step,
                     t_gen, t_fold, t_check))
        App.closeDocument(doc.Name)
    head = ("style", "panels", "create", "height", "preview", "fold 1", "fold .5",
            "step", "gen", "py fold", "py check")
    print(f"{head[0]:20s} {head[1]:>6s}" + "".join(f"{h:>9s}" for h in head[2:]))
    slow = []
    for r in rows:
        print(f"{r[0]:20s} {r[1]:6d}" + "".join(f"{v:9.3f}" for v in r[2:]))
        for name, v in zip(head[2:8], r[2:8]):
            if v > LIMIT:
                slow.append((r[0], name, v))
    print("over %.1f s:" % LIMIT, slow if slow else "none")
    print("PAPERFOLD-PERF-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    print("PAPERFOLD-PERF-FAILED")
