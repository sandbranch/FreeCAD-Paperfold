"""Documents saved by older versions keep their blanks (core.legacy).

The fixtures in tests/data were saved by FreeCAD running older commits
(tools/make_legacy_fixtures.sh). Each Box stores the blank its version
made (PatternJSON); restoring its properties the way the current Box does
must give that blank back edge for edge.
"""

import json
import os

import pytest

from freecad.paperfold.core import SCHEMAS, get_style
from freecad.paperfold.core.legacy import (FORMAT, FORMAT_PROP, SLOTTED, STEPS, applies,
                                           legacy_updates, restore_warning)

from legacy_fixtures import (DATA, FIXTURES, dims_of, edge_set, kwargs_from, read_boxes,
                             restored_values)

ALL_BOXES = [(os.path.basename(f)[7:-6], b) for f in FIXTURES for b in read_boxes(f)]
IDS = [f"{c}-{b['label']}" for c, b in ALL_BOXES]


def _held(box) -> bool:
    """A Box this version cannot rebuild: W > L on a slotted case (an
    error since format 4). The FreeCAD Box keeps its saved blank and says
    why (fc.feature, core.legacy.restore_warning)."""
    p = box["props"]
    return p["Style"] in SLOTTED and p["Width"] > p["Length"]


#: the Boxes whose blanks the current version rebuilds
BOXES = [(c, b) for c, b in ALL_BOXES if not _held(b)]
HELD = [(c, b) for c, b in ALL_BOXES if _held(b)]

# Known, deliberate change that is not blank geometry: before 56005ad an
# outside 0201 joint tab had a mountain joint crease, which folds the tab
# away from the case (a bug); it is a valley now. Same cut and crease
# lines, only the fold direction differs.
FOLD_FIXES = {("95e8963", "0201 extra0"): {((0.0, 102.0), (0.0, 260.0))}}


def _restored(box, with_legacy=True):
    p = box["props"]
    st = p["Style"]
    values = restored_values(st, p) if with_legacy else _plain_restore(st, p)
    return get_style(st)(*dims_of(p), **kwargs_from(st, values)).to_dict()


def _plain_restore(style, saved):
    from freecad.paperfold.core import get_schema
    values = dict(saved)
    for prm in get_schema(style).params:
        values.setdefault(prm.prop_name, prm.default if not prm.is_auto else 0.0)
        if prm.kind == "choice" and values[prm.prop_name] not in prm.choices:
            values[prm.prop_name] = prm.default
        if prm.is_auto:
            values.setdefault(prm.prop_name + "Auto", True)
    return values


def _without_fold(edges, fixed):
    return [e[:5] + ((None,) if (e[1], e[2]) in fixed else (e[5],)) + e[6:] for e in edges]


def test_fixtures_present():
    commits = {c for c, _ in BOXES}
    assert {"95e8963", "56005ad", "aeef340", "9508a89", "9f6ae42", "da56c73",
            "0f1625c", "7fb612d", "95db444"} <= commits
    assert len(BOXES) > 80


@pytest.mark.parametrize("commit,box", ALL_BOXES, ids=IDS)
def test_reopened_blank_is_the_saved_one(commit, box):
    if _held(box):
        with pytest.raises(ValueError) as e:
            _restored(box)
        p = box["props"]
        w = restore_warning(p["Style"], dims_of(p), e.value)
        assert "Swap Length and Width" in w and "exceeds the length" in w
        assert w.args["width"] == f"{p['Width']:g}"
        return
    old = edge_set(box["props"]["PatternJSON"])
    new = edge_set(_restored(box))
    fixed = FOLD_FIXES.get((commit, box["label"]))
    if fixed:
        assert old != new
        old, new = _without_fold(old, fixed), _without_fold(new, fixed)
    assert old == new


EDITION_BOXES = [(c, b) for c, b in BOXES if "Edition" not in b["props"]
                 and b["props"]["Style"] in dict((s[0], s[1]) for s in STEPS)["Edition"]]


@pytest.mark.parametrize("commit,box", EDITION_BOXES,
                         ids=[f"{c}-{b['label']}" for c, b in EDITION_BOXES])
def test_edition_2022_changes_an_old_box(commit, box):
    p = box["props"]
    st = p["Style"]
    values = restored_values(st, p)
    assert values["Edition"] == "2007"
    old = edge_set(get_style(st)(*dims_of(p), **kwargs_from(st, values)).to_dict())
    values["Edition"] = "2022"
    new = edge_set(get_style(st)(*dims_of(p), **kwargs_from(st, values)).to_dict())
    # What the edition changes comes from auto values. A 0711 saved before
    # the crash-lock details existed has them frozen at "none" (explicit
    # values, Auto off), and a 0427 with an explicit LockTabCount keeps it,
    # so for those the edition alone changes nothing.
    frozen = (st == "FEFCO 0711" and "CrashCornerNick" not in p) or (
        st == "FEFCO 0427" and p.get("LockTabCount", 1) != 1)
    assert (old == new) if frozen else (old != new)


def test_held_boxes_present():
    # fixture Boxes saved with W > L before format 4 made it an error
    assert {b["props"]["Style"] for _c, b in HELD} >= {"FEFCO 0201", "FEFCO 0711"}


def test_restore_warning_other_errors():
    from freecad.paperfold.core.messages import out_of_range
    e = out_of_range("height")
    w = restore_warning("FEFCO 0201", (300, 200, 10, 4), e)
    assert "height out of range" in w and "Change the values" in w
    # W > L on a style that is not a slotted case is not explained as that
    w = restore_warning("FEFCO 0427", (200, 300, 100, 4), e)
    assert "Swap" not in w


def test_every_step_matters():
    """Negative control: dropping each step's updates changes at least one
    fixture blank, so every step is exercised by a real old document."""
    for step in STEPS:
        fn, note = step[2], step[3]
        hit = False
        for _c, box in BOXES:
            p = box["props"]
            if not applies(step, p["Style"], p):
                continue
            values = restored_values(p["Style"], p)
            for k in fn(p["Style"], p):
                values.pop(k, None)
            values = {**_plain_restore(p["Style"], p), **values}
            new = edge_set(get_style(p["Style"])(*dims_of(p),
                                                  **kwargs_from(p["Style"], values)).to_dict())
            if new != edge_set(p["PatternJSON"]):
                hit = True
                break
        assert hit, note


def test_without_legacy_updates_old_boxes_change():
    changed = {b["props"]["Style"] for _c, b in BOXES
               if edge_set(_restored(b, with_legacy=False)) != edge_set(b["props"]["PatternJSON"])}
    assert {s for st in (x[1] for x in STEPS) for s in st} <= changed


def test_explicit_lock_tab_count_is_kept():
    # 9f6ae42 stored LockTabCount as a plain number; a user's 2 stays 2
    up = legacy_updates("FEFCO 0427", {"LockTabCount": 2, "BoardThickness": 4.0})
    assert up["Edition"] == "2007" and up["LockTabCountAuto"] is False
    up = legacy_updates("FEFCO 0427", {"LockTabCount": 1, "BoardThickness": 4.0})
    assert up["LockTabCountAuto"] is True


def test_current_document_needs_no_updates():
    from freecad.paperfold.core import get_schema
    for style in SCHEMAS:
        values = {"BoardThickness": 4.0}
        for p in get_schema(style).params:
            values[p.prop_name] = p.default
            values[p.prop_name + "Auto"] = True
        # the union of every style's options, as a current Box carries
        for prop, *_ in STEPS:
            if isinstance(prop, str):
                values.setdefault(prop, 0)
        values[FORMAT_PROP] = FORMAT
        assert legacy_updates(style, values) == {}, style


def test_option_snapshot():
    """Tripwire: an option added to an existing style may change the blank
    of documents saved before it. If this fails, decide whether the new
    option's default changes the style's blank; if it does, add a step to
    core/legacy.py and a fixture (tools/make_legacy_fixtures.sh). Then
    update tests/data/option_snapshot.json."""
    with open(os.path.join(DATA, "option_snapshot.json")) as f:
        snap = json.load(f)
    for style, schema in SCHEMAS.items():
        if style not in snap:
            continue  # a new style has no old documents
        added = sorted({p.name for p in schema.params} - set(snap[style]))
        assert not added, f"{style}: new options {added}"
