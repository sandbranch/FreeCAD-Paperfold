"""Reopen documents saved by older PaperFold versions in FreeCAD, headless.

    tests/run_freecad.sh tests/freecad_legacy_check.py

The fixtures (tests/data/legacy_<commit>.FCStd, tools/make_legacy_fixtures.sh)
were saved by FreeCAD running older commits. For every Box: the blank after
reopening and a full recompute is the one the old version saved, edge for
edge; boxes of the styles that gained an ``edition`` come back as "2007"
and change when switched to "2022"; a resaved document reopens unchanged
(no second migration). A Box this version cannot rebuild (W > L on a
slotted case, an error since format 4) keeps its saved blank with a
warning in its Status and rebuilds once L and W are swapped. Prints
PAPERFOLD-LEGACY-OK.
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

from freecad.paperfold.core.legacy import FORMAT, SLOTTED, STEPS  # noqa: E402
from freecad.paperfold.fc import make_parametric_box, pattern_of  # noqa: E402
from freecad.paperfold.fc.feature import child_sketches, is_box  # noqa: E402
from legacy_fixtures import FIXTURES, edge_set  # noqa: E402

EDITION_STYLES = dict((s[0], s[1]) for s in STEPS)["Edition"]
FOLD_FIXES = {("95e8963", "0201 extra0")}  # see tests/test_legacy.py
FORMAT1 = {"7fb612d"}  # fixtures saved with PaperFoldFormat 1
FORMAT2 = {"95db444"}  # ... and 2
FORMAT3 = {"8026c13"}  # ... and 3


def edges(box):
    return edge_set(json.loads(box.PatternJSON))


def geometry(es):
    return [e[:5] + e[6:] for e in es]


try:
    assert not App.GuiUp
    assert len(FIXTURES) >= 6, FIXTURES
    n_boxes = n_edition = n_held = 0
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
        # W > L on a slotted case: an error since format 4; such a Box keeps
        # its saved blank and says why (Status, report view)
        held = {b.Name: b.Shape.Area for b in boxes
                if b.Style in SLOTTED and b.Width.Value > b.Length.Value}
        n_held += len(held)
        for name, area in held.items():
            assert area > 0, (commit, name)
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
            status = b.getPropertyByName("Status") if "Status" in b.PropertiesList else ""
            if b.Name in held:
                assert "Swap Length and Width" in status, (commit, b.Label, status)
                assert abs(b.Shape.Area - held[b.Name]) < 1e-6, (commit, b.Label)
                assert len(b.Shape.Faces) >= 1
            else:
                assert status == "", (commit, b.Label, status)
            if (commit, b.Label) in FOLD_FIXES:
                assert geometry(new) == geometry(saved[b.Name]), (commit, b.Label)
                assert new != saved[b.Name]
            else:
                assert new == saved[b.Name], (commit, b.Label)
            assert b.PaperFoldFormat == FORMAT, (commit, b.Label)
            if b.Style == "FEFCO 0215" and commit not in FORMAT1 | FORMAT2 | FORMAT3:
                assert b.TuckCorners == "cut", (commit, b.Label)
            # format 3: 0427 lid side flaps
            if b.Style in ("FEFCO 0427", "FEFCO 0427.1"):
                assert b.LidFlapShape == ("auto" if commit in FORMAT3 else "tapered"), \
                    (commit, b.Label)
            # every fixture predates format 4 (slotted joint gap auto)
            if b.Style in SLOTTED:
                assert not b.JointGapAuto, (commit, b.Label)
            # format 2: ear lead-ins, 0711 B corners
            if commit not in FORMAT2 | FORMAT3 and b.Style in ("FEFCO 0421", "FEFCO 0427", "FEFCO 0427.1"):
                assert not b.EarLeadInWidthAuto and b.EarLeadInWidth.Value == 0, \
                    (commit, b.Label)
            if b.Style == "FEFCO 0711" and commit not in FORMAT2 | FORMAT3:
                assert not b.CrashBCornerRadiusAuto and b.CrashBCornerRadius.Value == 0, \
                    (commit, b.Label)
            if b.Style in EDITION_STYLES and (pre_edition or "extra" not in b.Label):
                # (later fixtures' extras may be saved with Edition 2007 on purpose)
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
        # a held Box rebuilds once L and W are swapped, and the warning goes;
        # the others stay held through a resave
        fixed = sorted(held)[:1]
        for name in fixed:
            b = doc.getObject(name)
            b.Length, b.Width = b.Width, b.Length
        doc.recompute()
        for name in held:
            b = doc.getObject(name)
            assert "Error" not in b.State and "Invalid" not in b.State, (commit, b.Label)
            if name in fixed:
                assert b.Status == "" and edges(b) != saved[name], (commit, b.Label)
                assert abs(b.Shape.Area - held[name]) > 1, (commit, b.Label)
            else:
                assert "Swap Length and Width" in b.Status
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
            if b.Name in held and b.Name not in fixed:
                assert "Swap Length and Width" in b.Status and "Error" not in b.State
        bad = [(o.Label, o.State) for o in doc.Objects
               if "Invalid" in o.State or "Error" in o.State]
        assert not bad, (commit, "resaved", bad)
        App.closeDocument(doc.Name)
        os.remove(work)
        print(f"{commit}: {len(boxes)} boxes keep their blanks")
    assert n_edition >= 10, n_edition
    assert n_held >= 2, n_held
    # new boxes take the current defaults
    doc = App.newDocument("LegacyNew")
    box = make_parametric_box("0427", 300, 200, 150, 4, doc=doc)
    assert box.Edition == "2022" and box.LockTabCountAuto and box.LockTabCount == 2
    assert box.LidFlapShape == "auto" and box.LidFlapCornerRadiusAuto
    box = make_parametric_box("0201", 300, 200, 150, 7, doc=doc)
    doc.recompute()
    assert box.JointGapAuto and abs(pattern_of(box).metadata["joint"]["gap"] - 5.25) < 1e-9
    box = make_parametric_box("0421", 300, 200, 150, 4, doc=doc)
    assert box.TuckCorners == "cut"
    box = make_parametric_box("0215", 300, 200, 150, 4, doc=doc)
    assert box.TuckCorners == "round" and box.PaperFoldFormat == FORMAT
    assert any(e.is_arc for e in pattern_of(box).edges)
    for st in ("0427", "0421", "0427.1"):
        box = make_parametric_box(st, 300, 200, 150, 4, doc=doc)
        assert box.EarLeadInWidthAuto and box.EarLeadInWidth.Value > 4, st
    box = make_parametric_box("0711", 300, 200, 150, 4, doc=doc)
    assert box.CrashBCornerRadiusAuto and box.CrashBCornerRadius.Value > 0
    assert sum(e.is_arc for e in pattern_of(box).edges) == 4
    print(f"{n_boxes} boxes, {n_edition} switched to 2022, {n_held} kept their saved blank")
    print("PAPERFOLD-LEGACY-OK")
except Exception:  # noqa: BLE001
    traceback.print_exc()
