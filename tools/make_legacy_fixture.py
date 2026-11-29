"""Save a fixture document with an older PaperFold version, for the
backward compatibility tests (tests/test_legacy.py,
tests/freecad_legacy_check.py).

Run from a git worktree of the old commit, with this file and a job file
copied to the worktree's root (FreeCAD loads the worktree's package, not
the current one)::

    git worktree add .refs/wt/<sha> <sha>
    cp tools/make_legacy_fixture.py .refs/wt/<sha>/
    echo '{"commit": "<sha>", "extras": [["0427", {"lock_tab_count": 2}]]}' \\
        > .refs/wt/<sha>/fixture_job.json
    tests/run_freecad.sh .refs/wt/<sha>/make_legacy_fixture.py
    cp .refs/wt/<sha>/legacy_<sha>.FCStd tests/data/

``tools/make_legacy_fixtures.sh`` does all of that for every fixture.

The document holds one Box per style the old version had, at the sizes the
styles check uses (FEFCO 300 x 200 x 150 T4, ECMA 60 x 30 x 120 T0.5), a
second Box at other sizes (FEFCO 400 x 250 x 120 T3, ECMA 80 x 40 x 150
T0.6; ECMA B trays 200 x 150 x 50 T0.5 and 250 x 180 x 60 T0.6), and the
job's extras (style, keyword arguments, optionally [L, W, H, T]). Prints
PAPERFOLD-FIXTURE-OK.
"""

import json
import os
import traceback

here = os.path.dirname(os.path.abspath(__file__))

import freecad  # noqa: E402

pkg = os.path.join(here, "freecad")
if pkg not in freecad.__path__:
    freecad.__path__.insert(0, pkg)

import FreeCAD as App  # noqa: E402

try:
    from freecad.paperfold.core import STYLES  # noqa: E402
    from freecad.paperfold.fc import make_parametric_box  # noqa: E402

    import freecad.paperfold as fp
    assert fp.__file__.startswith(pkg), fp.__file__  # the old version, not the current one

    with open(os.path.join(here, "fixture_job.json")) as f:
        job = json.load(f)
    commit = job["commit"]
    doc = App.newDocument("legacy_" + commit)
    sizes = {
        "a": {"FEFCO": (300, 200, 150, 4), "ECMA": (60, 30, 120, 0.5)},
        "b": {"FEFCO": (400, 250, 120, 3), "ECMA": (80, 40, 150, 0.6)},
    }
    trays = {"a": (200, 150, 50, 0.5), "b": (250, 180, 60, 0.6)}  # ECMA B
    made = 0
    for key in STYLES:
        for tag, by_std in sizes.items():
            dims = trays[tag] if key.startswith("ECMA B") else by_std[key.split()[0]]
            box = make_parametric_box(key, *dims, doc=doc, recompute=False,
                                      name=f"{key} {tag}")
            made += 1
    for i, (code, kw, *dims) in enumerate(job.get("extras", [])):
        std = "ECMA" if code.upper().startswith(("ECMA", "A", "B")) else "FEFCO"
        dims = dims[0] if dims else sizes["a"][std]
        make_parametric_box(code, *dims, doc=doc, recompute=False,
                            name=f"{code} extra{i}", **kw)
        made += 1
    doc.recompute()
    bad = [o.Label for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
    assert not bad, bad
    out = os.path.join(here, f"legacy_{commit}.FCStd")
    doc.saveAs(out)
    print(f"saved {made} boxes to {out}")
    print("PAPERFOLD-FIXTURE-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
