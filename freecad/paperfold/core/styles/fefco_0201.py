"""FEFCO 0201: regular slotted container (RSC).

Written from the published conventions and first-principles geometry, not
from any pattern book. What each number rests on:

Confirmed in public sources
    * Dimensions are internal, L x B x H, L the longer side at the opening,
      measured on the flat blank from the centre of the crease "bearing the
      thickness of the material in mind" (FEFCO International Fibreboard
      Case Code, 11th ed., 2007, "Case dimensions"). FEFCO gives no numeric
      allowance itself.
    * Layouts are drawn viewed from the inside of the case (same document).
    * All flaps have the same length, and the outer flaps (normally the
      lengthwise ones) are one half the container's width so they meet in
      the centre (Fibre Box Association, "Box Styles Basics", 2014; PMMI
      B155-TR2.1-2018 section 3).
    * Major flaps should not overlap, and their gap should not exceed
      1/4 in (6.4 mm) (PMMI B155-TR2.1-2018 section 5.2).
    * Gap at the manufacturer's joint, at the flap scores: 1/8 in (3 mm)
      to 1/2 in (12.7 mm) (PMMI B155-TR2.1-2018 section 5.1.2).
    * Score allowance: panel score-to-score = inside dimension plus an
      allowance that depends on flute (B155-TR2.1 section 4.4, no numbers).
      Two independent converter tables give the same pattern, roughly one
      board caliper on length and width panels and two on the depth
      (between the two flap scores): E 1/16, 1/16, 1/8 in; B 1/8, 1/8,
      1/4 in; C 3/16, 3/16, 3/8 in (Atlantic Packaging, "How to Measure a
      Corrugated Box"); B 3, 3, 6 mm; C 4, 4, 8 mm (OfficeMax NZ carton
      guide). Hence the defaults T, T, 2T.

Unconfirmed defaults (explicit parameters; override them per converter)
    * ``slot_width`` = board thickness. No public figure found.
    * ``glue_flap_width`` = 32 mm. One customer spec (Snap-on, "Standard for
      Corrugated Box Construction") asks 1.25 to 1.375 in (31.8 to 34.9 mm)
      for single wall and 1.5 to 1.75 in for double wall; that is one
      company's rule, not a standard.
    * ``glue_tab_taper`` = 10 mm. A cosmetic chamfer so the tab clears the
      flap slots; not taken from any source.
    * Flap length uses the score-to-score width: ``(W + width_allowance -
      flap_gap) / 2``. This is the half-width rule applied at the crease
      centreline (the outer flap spans from the wall's mid-plane to the box
      centre); it is geometry, not a quoted figure.
"""

from __future__ import annotations

from ..messages import error

from .. import grain as _grain

from ..params import Dimension, Param, StyleSchema
from ..pattern import FlatPattern
from . import _slotted

STYLE = "FEFCO 0201"
NAME = "Regular slotted container (RSC)"

DEFAULT_GLUE_FLAP_WIDTH = 32.0
DEFAULT_GLUE_TAB_TAPER = 10.0
DEFAULT_JOINT_GAP = 3.0  # B155-TR2.1 minimum, 1/8 in

FOLD_ANGLE = _slotted.FOLD_ANGLE


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    slot_width: float | None = None,
    flap_gap: float = 0.0,
    joint_gap: float | None = None,
    glue_flap_width: float = DEFAULT_GLUE_FLAP_WIDTH,
    glue_tab_taper: float = DEFAULT_GLUE_TAB_TAPER,
    joint_panel: str = "length",
    joint_side: str = "inside",
) -> FlatPattern:
    """Build the flat blank of an RSC from its internal dimensions.

    Parameters
    ----------
    length, width, height
        Internal dimensions L, B, H in mm (FEFCO convention).
    board_thickness
        Board caliper T in mm. Drives the default allowances and slot width.
    length_allowance, width_allowance, height_allowance
        Score allowances added to L, B and H to get score-to-score panel
        sizes. Defaults T, T and 2T (see module docstring for sources).
    slot_width
        Width of the slots between flaps. Default T (unconfirmed).
    flap_gap
        Designed gap between the outer flaps when closed. 0 means they meet
        exactly; B155-TR2.1 allows up to 6.4 mm and no overlap.
    joint_gap
        The free-end panel is shortened by this much, leaving this gap at
        the manufacturer's joint. B155-TR2.1: 3 to 12.7 mm. Default max(3, 0.75 T).
    glue_flap_width, glue_tab_taper
        Glue tab width, and how far each end of its free edge is cut back.
    joint_panel
        ``"length"`` or ``"width"``: which panel type carries the glue tab
        (FEFCO allows either).
    joint_side
        ``"inside"`` or ``"outside"``: whether the tab lies against the
        inside or the outside face of the panel it is glued to. Either way
        its crease bends the same way as the wall creases, inward (a valley
        viewed from inside): an outside tab turns round the outer corner,
        an inside one round the inner corner, both by +90 degrees. (Until
        milestone 6 an outside tab was drawn as a mountain crease; the fold
        preview showed that folds the tab away from the case.)
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    joint_gap = _slotted.joint_gap_default(joint_gap, T)
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    aL = T if length_allowance is None else float(length_allowance)
    aW = T if width_allowance is None else float(width_allowance)
    aH = 2 * T if height_allowance is None else float(height_allowance)
    s = T if slot_width is None else float(slot_width)
    if flap_gap < 0:
        raise error("flap_gap must not be negative")
    F = (W + aW - flap_gap) / 2.0
    if not F > 0:
        raise error("flap_gap leaves no flap")
    flaps = _slotted.Closure(F, F)
    pat = _slotted.build(
        STYLE, NAME, L, W, H, T, aL=aL, aW=aW, aH=aH, slot_width=s,
        joint_gap=joint_gap, glue_flap_width=glue_flap_width,
        glue_tab_taper=glue_tab_taper, joint_panel=joint_panel,
        joint_side=joint_side, bottom=flaps, top=flaps)
    m = pat.metadata
    G, t = m["joint"]["glue_flap_width"], m["joint"]["glue_tab_taper"]
    m["flap_length"] = F
    m["flap_gap"] = float(flap_gap)
    m["unconfirmed"] = ["slot_width", "glue_flap_width", "glue_tab_taper"]
    # every keyword argument as actually used, defaults resolved
    m["params"] = {
        "length_allowance": aL,
        "width_allowance": aW,
        "height_allowance": aH,
        "slot_width": s,
        "flap_gap": float(flap_gap),
        "joint_gap": float(joint_gap),
        "glue_flap_width": G,
        "glue_tab_taper": t,
        "joint_panel": joint_panel,
        "joint_side": joint_side,
    }
    return pat


SCHEMA = StyleSchema(
    code=STYLE,
    name=NAME,
    standard="FEFCO",
    length=Dimension("Length L (inside)",
                     "Inside length, the longer side at the opening (FEFCO L)"),
    width=Dimension("Width W (inside)", "Inside width at the opening (FEFCO W; B in the 11th edition)"),
    height=Dimension("Height H (inside)", "Inside depth of the case (FEFCO H)"),
    params=(
        Param("length_allowance", "Length allowance",
              tooltip="Added to L to get the score-to-score length panels",
              auto="T (one board caliper)"),
        Param("width_allowance", "Width allowance",
              tooltip="Added to B to get the score-to-score width panels",
              auto="T (one board caliper)"),
        Param("height_allowance", "Height allowance",
              tooltip="Added to H to get the distance between the flap scores",
              auto="2T (two board calipers)"),
        Param("slot_width", "Slot width",
              tooltip="Width of the slots between flaps",
              auto="T (one board caliper)", unconfirmed=True),
        Param("flap_gap", "Outer flap gap", default=0.0,
              tooltip="Designed gap between the outer flaps when closed; "
                      "PMMI B155-TR2.1 allows up to 6.4 mm, never overlapping"),
        Param("joint_gap", "Joint gap",
              tooltip="Gap at the manufacturer's joint; B155-TR2.1: 3 to 12.7 mm",
              auto="max(3 mm, 0.75 T)"),
        Param("glue_flap_width", "Glue flap width", default=DEFAULT_GLUE_FLAP_WIDTH,
              tooltip="Width of the glue tab", unconfirmed=True),
        Param("glue_tab_taper", "Glue tab taper", default=DEFAULT_GLUE_TAB_TAPER,
              tooltip="How far each end of the glue tab's free edge is cut back",
              unconfirmed=True),
        Param("joint_panel", "Glue tab on", kind="choice", default="length",
              choices=("length", "width"),
              tooltip="Which panel type carries the glue tab"),
        Param("joint_side", "Glue tab folds", kind="choice", default="inside",
              choices=("inside", "outside"),
              tooltip="Whether the glue tab sits inside or outside the case"),
    ),
)


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
