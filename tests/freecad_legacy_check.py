"""Reopen documents saved by older PaperFold versions in FreeCAD, headless.

    tests/run_freecad.sh tests/freecad_legacy_check.py

The fixtures (tests/data/legacy_<commit>.FCStd, tools/make_legacy_fixtures.sh)
were saved by FreeCAD running older commits. For every Box: the blank after
reopening and a full recompute is the one the old version saved, edge for
edge; boxes of the styles that gained an ``edition`` come back as "2007"
and change when switched to "2022"; a resaved document reopens unchanged
(no second migration). Prints PAPERFOLD-LEGACY-OK.
"""

import glob
import json
import os
import sys
import traceback

repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = os.path.join(repo, "renders")
os.makedirs(out, exist_ok=True)
sys.path.insert(0, os.path.join(repo, "tests"))

import freecad  # noqa: E402

pkg = os.path.join(repo, "freecad")
if pkg not in freecad.__path__:
    freecad.__path__.append(pkg)

import FreeCAD as App  # noqa: E402

from freecad.paperfold.core.legacy import FORMAT, STEPS  # noqa: E402
from freecad.paperfold.fc import make_parametric_box, pattern_of  # noqa: E402
from freecad.paperfold.fc.feature import child_sketches, is_box  # noqa: E402
from legacy_fixtures import FIXTURES, edge_set  # noqa: E402

EDITION_STYLES = dict((s[0], s[1]) for s in STEPS)["Edition"]
FOLD_FIXES = {("95e8963", "0201 extra0")}  # see tests/test_legacy.py


def edges(box):
    return edge_set(json.loads(box.PatternJSON))


def geometry(es):
    return [e[:5] + e[6:] for e in es]


try:
    assert not App.GuiUp
    assert len(FIXTURES) >= 6, FIXTURES
    n_boxes = n_edition = 0
    for path in FIXTURES:
        commit = os.path.basename(path)[7:-6]
        # a temporary copy, so the fixture itself is never written
        work = os.path.join(out, f"legacy_{commit}_work.FCStd")
        with open(path, "rb") as src, open(work, "wb") as dst:
            dst.write(src.read())
        doc = App.openDocument(work)
        boxes = [o for o in doc.Objects if is_box(o)]
        assert boxes, path
        saved = {b.Name: edges(b) for b in boxes}
        pre_edition = commit in ("95e8963", "56005ad", "aeef340", "9508a89", "9f6ae42")
        for b in boxes:
            b.touch()
            for sk in child_sketches(b):
                sk.touch()
        doc.recompute()
        bad = [(o.Label, o.State) for o in doc.Objects
               if "Invalid" in o.State or "Error" in o.State or "Touched" in o.State]
        assert not bad, (commit, bad)
        for b in boxes:
            n_boxes += 1
            new = edges(b)
            if (commit, b.Label) in FOLD_FIXES:
                assert geometry(new) == geometry(saved[b.Name]), (commit, b.Label)
                assert new != saved[b.Name]
            else:
                assert new == saved[b.Name], (commit, b.Label)
            assert b.PaperFoldFormat == FORMAT, (commit, b.Label)
            if b.Style == "FEFCO 0215":
                assert b.TuckCorners == "cut", (commit, b.Label)
            if b.Style in EDITION_STYLES:
                assert b.Edition == ("2007" if pre_edition else "2022"), (commit, b.Label)
        # switching an old box to the 12th edition changes it
        changed = {}
        for b in boxes:
            if pre_edition and b.Style in EDITION_STYLES and b.getPropertyByName("Edition") == "2007":
                frozen = (b.Style == "FEFCO 0711" and commit in ("95e8963", "56005ad", "aeef340",
                                                                 "9508a89")) or (
                    b.Style == "FEFCO 0427" and not b.LockTabCountAuto)
                b.Edition = "2022"
                changed[b.Name] = frozen
        doc.recompute()
        for name, frozen in changed.items():
            b = doc.getObject(name)
            n_edition += 1
            assert (edges(b) == saved[name]) if frozen else (edges(b) != saved[name]), \
                (commit, b.Label)
        # resave and reopen: the document is current now, nothing migrates again
        after = {b.Name: (edges(b), b.getPropertyByName("Edition")
                          if "Edition" in b.PropertiesList else None) for b in boxes}
        resaved = os.path.join(out, f"legacy_{commit}_resaved.FCStd")
        doc.saveAs(resaved)
        App.closeDocument(doc.Name)
        doc = App.openDocument(resaved)
        for b in [o for o in doc.Objects if is_box(o)]:
            b.touch()
        doc.recompute()
        for b in [o for o in doc.Objects if is_box(o)]:
            e, ed = after[b.Name]
            assert edges(b) == e, (commit, "resaved", b.Label)
            assert ed is None or b.Edition == ed
        App.closeDocument(doc.Name)
        os.remove(work)
        print(f"{commit}: {len(boxes)} boxes keep their blanks")
    assert n_edition >= 10, n_edition
    # new boxes take the current defaults
    doc = App.newDocument("LegacyNew")
    box = make_parametric_box("0427", 300, 200, 150, 4, doc=doc)
    assert box.Edition == "2022" and box.LockTabCountAuto and box.LockTabCount == 2
    box = make_parametric_box("0421", 300, 200, 150, 4, doc=doc)
    assert box.TuckCorners == "cut"
    box = make_parametric_box("0215", 300, 200, 150, 4, doc=doc)
    assert box.TuckCorners == "round" and box.PaperFoldFormat == FORMAT
    assert any(e.is_arc for e in pattern_of(box).edges)
    print(f"{n_boxes} boxes, {n_edition} switched to 2022")
    print("PAPERFOLD-LEGACY-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
