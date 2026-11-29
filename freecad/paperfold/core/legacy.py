"""Keep the geometry of documents saved by older PaperFold versions.

A parametric Box stores one property per style option. When a later
version adds an option whose default changes a style's blank (FEFCO
``edition``, 0427 ``tuck_ears``, ...), a document saved before that option
existed has no property for it, and on reopening it would silently pick up
the new default and a different blank. :func:`legacy_updates` gives the
property values that keep such a Box's old blank instead; the FreeCAD Box
applies them in ``onDocumentRestored`` before anything is recomputed.

A missing property dates the document: each early step below is keyed by
the property its version introduced, so the steps that apply are exactly
those whose property is absent. That fails when a change reuses a
property another style already had (0215 gained ``tuck_corners``, which
0421 and 0427 had), so since then a Box also carries a hidden format
number (:data:`FORMAT_PROP`, :data:`FORMAT`; absent means 0), and later
steps are keyed by the format that introduced them: they apply to a
saved Box with a lower one. New Boxes never see these values; they get
the current defaults and the current format.

Rule for future changes: an option added to an existing style whose default
changes that style's blank needs a step here (keyed by a new FORMAT) (``tests/test_legacy.py`` keeps
a snapshot of every style's options and fails when one is added, as a
reminder), plus a fixture document saved by the version before it in
``tests/data`` (see ``tools/make_legacy_fixture.py``).

Pure Python (no FreeCAD), so the steps are unit tested against the fixture
documents' stored blanks.
"""

from __future__ import annotations

from typing import Any, Callable

from .messages import Msg, msg

#: Hidden integer property of a Box: the format its document was saved in.
FORMAT_PROP = "PaperFoldFormat"
#: The current format. 1: 0215 tuck corners round by default. 2: ear
#: lead-ins on 0421/0427/0427.1, rounded B flap corners on 0711. 3: 0427 /
#: 0427.1 lid side flaps about H deep with rounded corners. 4: FEFCO slotted
#: joint gap automatic (at least 0.75 T).
FORMAT = 4

#: (property whose absence dates the document, or the format number that
#: introduced the change; styles it applies to; function (style, values)
#: -> property updates; version note)
Step = tuple["str | int", tuple[str, ...], Callable[[str, dict], dict], str]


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


def _tuck_corners_0215(style: str, v: dict) -> dict:
    # Before format 1 the 0215 tuck had 45 degree corner cuts (the corner
    # size default 0.3 x tuck length goes with "cut").
    return {"TuckCorners": "cut"}


def _ear_lead_in(style: str, v: dict) -> dict:
    # Before format 2 the 0421 / 0427 / 0427.1 ears were plain rectangles.
    return {"EarLeadInWidthAuto": False, "EarLeadInWidth": 0.0}


def _b_corners(style: str, v: dict) -> dict:
    # Before format 2 the 0711 B flaps had square corners.
    return {"CrashBCornerRadiusAuto": False, "CrashBCornerRadius": 0.0}


def _lid_flaps(style: str, v: dict) -> dict:
    # Before format 3 the 0427 / 0427.1 lid side flaps were half the wall
    # height deep, tapered 0.35 of that, square corners ("tapered" keeps
    # those auto rules, so the flaps still follow H).
    return {"LidFlapShape": "tapered"}


def _joint_gap(style: str, v: dict) -> dict:
    # Before format 4 the FEFCO slotted cases' joint gap was a plain 3 mm
    # (the stored JointGap); since then its Auto rule is max(3, 0.75 T).
    return {"JointGapAuto": False}


def _inner_flaps_0203(style: str, v: dict) -> dict:
    # Before format 4 the 0203 inner flaps were as long as the outer ones
    # even where that reached the opposite wall (near-square openings);
    # keep such a stored blank (explicit length).
    T = float(v["BoardThickness"])
    aW = _length(v, "WidthAllowance", T)
    aL = _length(v, "LengthAllowance", T)
    fo = _length(v, "FlapLength", float(v["Width"]) + aW)
    if v.get("InnerFlapLengthAuto", True) and fo > float(v["Length"]) + aL - 2 * T + 1e-9:
        return {"InnerFlapLengthAuto": False, "InnerFlapLength": fo}
    return {}


SLOTTED = ("FEFCO 0200", "FEFCO 0201", "FEFCO 0203", "FEFCO 0215", "FEFCO 0216",
           "FEFCO 0320", "FEFCO 0711")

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
    (1, ("FEFCO 0215",), _tuck_corners_0215,
     "format 1, 2026-11-29, 0215 tuck corners round as drawn"),
    (2, ("FEFCO 0421", "FEFCO 0427", "FEFCO 0427.1"), _ear_lead_in,
     "format 2, 2026-11-29, ear lead-ins as the 12th edition draws them"),
    (2, ("FEFCO 0711",), _b_corners,
     "format 2, 2026-11-29, 0711 B flap corners rounded as drawn"),
    (3, ("FEFCO 0427", "FEFCO 0427.1"), _lid_flaps,
     "format 3, 2026-11-29, 0427 lid side flaps as the 12th edition draws them"),
    (4, SLOTTED, _joint_gap,
     "format 4, 2026-11-29, slotted joint gap at least 0.75 T (robustness sweep)"),
    (4, ("FEFCO 0203",), _inner_flaps_0203,
     "format 4, 2026-11-29, 0203 inner flaps 2T short of the opposite wall"),
)


def applies(step: Step, style: str, values: dict) -> bool:
    """Whether a step applies to a saved Box (see :func:`legacy_updates`)."""
    key, styles = step[0], step[1]
    if style not in styles:
        return False
    if isinstance(key, int):
        return int(values.get(FORMAT_PROP, 0) or 0) < key
    return key not in values


def legacy_updates(style: str, values: dict[str, Any]) -> dict[str, Any]:
    """Property updates that keep the blank of a Box saved by an older
    version.

    ``style`` is the Box's Style, ``values`` maps every property the saved
    Box has (names as in the document, lengths as floats in mm, including
    ``Length``, ``Width``, ``Height`` and ``BoardThickness``) to its value. Properties missing from ``values``
    are the ones the saving version did not have yet; ``PaperFoldFormat``
    (absent: 0) is the format it was saved in. Returns
    ``{property: value}`` to set after the missing properties have been
    added with their defaults; empty for a current document.
    """
    out: dict[str, Any] = {}
    for step in STEPS:
        if applies(step, style, values):
            out.update(step[2](style, values))
    return out


def restore_warning(style: str, dims: tuple, err: Exception) -> Msg:
    """Why a restored Box keeps the blank stored in its document, and how
    to fix it, when the current version cannot rebuild it from its values
    (``err``, the generator's error; ``dims`` = (L, W, H, T)).

    Format 4 made W > L an error on the slotted cases (the inner flaps
    overlapped); an older document with such a Box opens with its old
    blank and this explanation instead of an error that blanks it."""
    L, W = float(dims[0]), float(dims[1])
    if style in SLOTTED and W > L + 1e-9:
        return msg("Showing the blank saved in this document: this version cannot rebuild "
                   "it because the width ({width} mm) exceeds the length ({length} mm), "
                   "which made the inner flaps overlap. FEFCO measures L along the longer "
                   "side at the opening. Swap Length and Width to rebuild the Box.",
                   width=f"{W:g}", length=f"{L:g}")
    reason = err.args[0] if err.args else str(err)
    return msg("Showing the blank saved in this document: this version cannot rebuild it "
               "from its values ({reason}). Change the values to rebuild the Box.",
               reason=reason)
