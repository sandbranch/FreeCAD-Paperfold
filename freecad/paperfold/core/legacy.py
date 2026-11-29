"""Keep the geometry of documents saved by older PaperFold versions.

A parametric Box stores one property per style option. When a later
version adds an option whose default changes a style's blank (FEFCO
``edition``, 0427 ``tuck_ears``, ...), a document saved before that option
existed has no property for it, and on reopening it would silently pick up
the new default and a different blank. :func:`legacy_updates` gives the
property values that keep such a Box's old blank instead; the FreeCAD Box
applies them in ``onDocumentRestored`` before anything is recomputed.

A missing property dates the document: each step below is keyed by the
property its version introduced, so the steps that apply are exactly those
whose property is absent. New Boxes never see these values; they get the
current defaults.

Rule for future changes: an option added to an existing style whose default
changes that style's blank needs a step here (``tests/test_legacy.py`` keeps
a snapshot of every style's options and fails when one is added, as a
reminder), plus a fixture document saved by the version before it in
``tests/data`` (see ``tools/make_legacy_fixture.py``).

Pure Python (no FreeCAD), so the steps are unit tested against the fixture
documents' stored blanks.
"""

from __future__ import annotations

from typing import Any, Callable

#: (property whose absence dates the document, styles it applies to,
#: function (style, values) -> property updates, version note)
Step = tuple[str, tuple[str, ...], Callable[[str, dict], dict], str]


def _length(values: dict, name: str, default: float) -> float:
    """A stored length option, or ``default`` while its Auto flag is on
    (the old auto rules used here are plain multiples of T)."""
    if values.get(name + "Auto", True) or name not in values:
        return float(default)
    return float(values[name])


def _dust_flap_tuck(style: str, v: dict) -> dict:
    # Before the fold preview (56005ad) both ends of an ECMA dust flap hinge
    # had the same relief, dust_flap_clearance (auto T).
    c = _length(v, "DustFlapClearance", v["BoardThickness"])
    return {"DustFlapTuckClearanceAuto": False, "DustFlapTuckClearance": c}


def _tuck_seam(style: str, v: dict) -> dict:
    # Before c3afd7c the tuck had the same side clearance (auto T) on the
    # glue seam side as on the other.
    ct = _length(v, "TuckSideClearance", v["BoardThickness"])
    return {"TuckSeamClearanceAuto": False, "TuckSeamClearance": ct}


def _tuck_ears(style: str, v: dict) -> dict:
    # Before 7a151fc the 0427 tuck was a plain rounded rectangle.
    return {"TuckEars": "no"}


def _crash_details(style: str, v: dict) -> dict:
    # Before 46d3db0 the crash-lock outline had none of the drawn cut
    # details: a nick as long as the corner clearance (auto T), no chamfer,
    # no lead-in, no L flap taper.
    c = _length(v, "CrashCornerClearance", v["BoardThickness"])
    out = {"CrashCornerNick": c, "CrashNotchChamfer": 0.0, "CrashLeadInWidth": 0.0,
           "CrashLeadInDepth": 0.0, "CrashLFlapTaper": 0.0}
    out.update({k + "Auto": False for k in list(out)})
    return out


def _edition(style: str, v: dict) -> dict:
    # Before the FEFCO 12th edition audit (4618655) these styles followed
    # the 11th edition (2007) drawings.
    out: dict[str, Any] = {"Edition": "2007"}
    if style == "FEFCO 0427" and "LockTabCount" in v:
        # 9f6ae42..4618655 stored LockTabCount as a plain number (default 1,
        # which edition 2007 derives); keep any other value the user set.
        out["LockTabCountAuto"] = int(v["LockTabCount"]) == 1
    elif style in ("FEFCO 0426", "FEFCO 0427"):
        out["LockTabCountAuto"] = True
    if style in ("FEFCO 0409", "FEFCO 0410"):
        out["LidEndOffsetAuto"] = True
    return out


def _tuck_corners(style: str, v: dict) -> dict:
    # Before e447cfe the 0421 tuck had rounded corners (and the tuck length
    # and radius defaults that go with them).
    return {"TuckCorners": "round"}


STEPS: tuple[Step, ...] = (
    ("DustFlapTuckClearance", ("ECMA A20.20.03.01",), _dust_flap_tuck,
     "56005ad, 2026-11-28, fold preview"),
    ("TuckSeamClearance", ("ECMA A20.20.03.01",), _tuck_seam,
     "c3afd7c, 2026-11-28, ECMA tuck seam clearance 2T"),
    ("TuckEars", ("FEFCO 0427",), _tuck_ears,
     "7a151fc, 2026-11-28, 0427 tuck ears"),
    ("CrashCornerNick", ("FEFCO 0711", "ECMA A60.20.00.03"), _crash_details,
     "46d3db0, 2026-11-29, crash-lock cut details"),
    ("Edition", ("FEFCO 0409", "FEFCO 0410", "FEFCO 0426", "FEFCO 0427", "FEFCO 0711"),
     _edition, "4618655, 2026-11-29, FEFCO 12th edition audit"),
    ("TuckCorners", ("FEFCO 0421",), _tuck_corners,
     "e447cfe, 2026-11-29, 0421 cut tuck corners"),
)


def legacy_updates(style: str, values: dict[str, Any]) -> dict[str, Any]:
    """Property updates that keep the blank of a Box saved by an older
    version.

    ``style`` is the Box's Style, ``values`` maps every property the saved
    Box has (names as in the document, lengths as floats in mm, including
    ``BoardThickness``) to its value. Properties missing from ``values``
    are the ones the saving version did not have yet. Returns
    ``{property: value}`` to set after the missing properties have been
    added with their defaults; empty for a current document.
    """
    out: dict[str, Any] = {}
    for prop, styles, fn, _note in STEPS:
        if prop not in values and style in styles:
            out.update(fn(style, values))
    return out
