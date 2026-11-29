"""FEFCO 0320: full telescope half slotted box, two pieces.

Confirmed in the FEFCO code (International Fibreboard Case Code, 11th ed.,
2007, p. 36, layout 0320, erection M/A): two blanks, each a half slotted
case (0200) with a manufacturer's joint. The body has panels L, B, L, B
with flaps 1/2 B at the bottom; the lid has panels L+, B+, L+, B+ with
flaps 1/2 B+, drawn above the body with its flaps at the top; both are
labelled H, so the lid telescopes over the full height ("full
telescope"). FEFCO: "For telescope-type boxes the height (h) of the upper
part (lid) should be given as a fourth measurement" (p. 5), here
``lid_height``, default H as drawn. Dimensions inside L x B x H.

First-principles defaults
    * Body: FEFCO 0200 as implemented here (allowances T, T and T).
    * The lid's inside is the body's outside plus a clearance: L+ = L + 2T
      + ``lid_clearance``, B+ likewise (body walls are T thick each side).
    * The lid's glue tab goes on the outside of the lid by default
      (``lid_joint_side``), since an inside tab would sit between the lid
      and the body walls; the body keeps its own ``joint_side``.
    * When closed, the lid's inner flaps rest on the body walls' top edge,
      and its walls centre on the body with the clearance shared out.

Unconfirmed defaults
    * ``lid_clearance`` = T (total, so T/2 a side). No public figure found.
    * Slot width, glue flap width, glue tab taper as FEFCO 0201.
"""

from __future__ import annotations

from ..messages import error

from .. import grain as _grain

from dataclasses import replace

from ..params import Param
from ..pattern import FlatPattern, Panel
from . import _slotted, fefco_0200, fefco_0201

STYLE = "FEFCO 0320"
NAME = "Full telescope half slotted box (body and lid)"

BLANK_GAP = 20.0  # mm between the two blanks on the drawing


def generate(
    length: float,
    width: float,
    height: float,
    board_thickness: float,
    *,
    lid_height: float | None = None,
    lid_clearance: float | None = None,
    length_allowance: float | None = None,
    width_allowance: float | None = None,
    height_allowance: float | None = None,
    slot_width: float | None = None,
    joint_gap: float | None = None,
    glue_flap_width: float = fefco_0201.DEFAULT_GLUE_FLAP_WIDTH,
    glue_tab_taper: float = fefco_0201.DEFAULT_GLUE_TAB_TAPER,
    joint_panel: str = "length",
    joint_side: str = "inside",
    lid_joint_side: str = "outside",
) -> FlatPattern:
    """Body and lid blanks of a 0320 from the body's inside L x B x H.

    ``lid_height`` is FEFCO's h (default H), ``lid_clearance`` the total
    extra inside length and width of the lid over the body's outside. The
    other parameters are those of FEFCO 0200 and apply to both pieces,
    except ``lid_joint_side`` for the lid's glue tab.
    """
    L, W, H, T = (float(v) for v in (length, width, height, board_thickness))
    joint_gap = _slotted.joint_gap_default(joint_gap, T)
    _slotted.check_dims(length=L, width=W, height=H, board_thickness=T)
    h = H if lid_height is None else float(lid_height)
    cl = T if lid_clearance is None else float(lid_clearance)
    if not h > 0:
        raise error("lid_height must be positive")
    if cl < 0:
        raise error("lid_clearance must not be negative")
    common = dict(length_allowance=length_allowance, width_allowance=width_allowance,
                  height_allowance=height_allowance, slot_width=slot_width,
                  joint_gap=joint_gap, glue_flap_width=glue_flap_width,
                  glue_tab_taper=glue_tab_taper, joint_panel=joint_panel)
    body = fefco_0200.generate(L, W, H, T, joint_side=joint_side, open_end="top", **common)
    Lplus, Wplus = L + 2 * T + cl, W + 2 * T + cl
    lid = fefco_0200.generate(Lplus, Wplus, h, T, joint_side=lid_joint_side,
                              open_end="bottom", **common)

    # Lid blank above the body blank, as FEFCO draws it.
    by1 = body.bbox[3]
    ly0 = lid.bbox[1]
    dy = by1 + BLANK_GAP - ly0

    def lname(n: str) -> str:
        return f"lid_{n}"

    def mv(p):
        return (p[0], p[1] + dy)

    panels = []
    for p in body.panels:
        panels.append(Panel(p.name, p.kind, list(p.polygon),
                            {**p.metadata, "piece": "body"}))
    for p in lid.panels:
        md = {**p.metadata, "piece": "lid"}
        for key in ("parent", "attached_to"):
            if key in md:
                md[key] = lname(md[key])
        panels.append(Panel(lname(p.name), p.kind, [mv(q) for q in p.polygon], md))
    edges = list(body.edges)
    for e in lid.edges:
        edges.append(replace(e, start=mv(e.start), end=mv(e.end),
                             center=mv(e.center) if e.center else None,
                             panels=tuple(lname(n) for n in e.panels)))

    # Where the folded lid goes. Both pieces fold with their first panel
    # (length_1, or width_1) flat at z = 0 and the walls rising to +z, so
    # the lid only moves: its walls centre on the body's, one wall caliper
    # and half the clearance further out, and its top crease sits one
    # caliper above the body's top edge (its inner flaps, T thick inside
    # the crease, then rest on the body walls).
    bm, lm = body.metadata, lid.metadata
    off = T + cl / 2  # body wall mid-plane to lid wall mid-plane
    first = "length_1" if joint_panel == "length" else "width_1"
    body_top = body.panel(first).bbox[3]  # open edge of the body walls
    lid_crease = lid.panel(first).bbox[3] + dy  # lid's top flap crease, moved
    tx = -off  # lid's joint crease sits at x = 0 on its blank as on the body's
    ty = body_top + T - lid_crease
    tz = -off
    place = [1.0, 0.0, 0.0, tx, 0.0, 1.0, 0.0, ty, 0.0, 0.0, 1.0, tz,
             0.0, 0.0, 0.0, 1.0]

    meta = {
        "style": STYLE,
        "name": NAME,
        "units": "mm",
        "viewed_from": "inside",
        "erection": "M/A",
        "inside": {"length": L, "width": W, "height": H},
        "board_thickness": T,
        "pieces": {
            "body": {"base": first},
            "lid": {"base": lname(first), "place": place},
        },
        "lid": {"inside": {"length": Lplus, "width": Wplus, "height": h},
                "clearance": cl, "joint_side": lid_joint_side},
        "body": {k: bm[k] for k in ("allowances", "score_to_score", "flap_length")},
        "lid_blank": {k: lm[k] for k in ("allowances", "score_to_score", "flap_length")},
        "joint": bm["joint"],
        "slot_width": bm["slot_width"],
        "unconfirmed": ["lid_clearance", "slot_width", "glue_flap_width",
                        "glue_tab_taper"],
        "params": {
            "lid_height": h,
            "lid_clearance": cl,
            **{k: bm["params"][k] for k in (
                "length_allowance", "width_allowance", "height_allowance",
                "slot_width", "joint_gap", "glue_flap_width", "glue_tab_taper",
                "joint_panel", "joint_side")},
            "lid_joint_side": lid_joint_side,
        },
    }
    return FlatPattern(STYLE, panels, edges, meta)


def _params():
    out = [Param("lid_height", "Lid height h",
                 tooltip="FEFCO h: the lid's inside height (full telescope: H)",
                 auto="H (full telescope)"),
           Param("lid_clearance", "Lid clearance",
                 tooltip="Total extra inside length and width of the lid over "
                         "the body's outside", auto="T", unconfirmed=True)]
    for p in fefco_0200.SCHEMA.params:
        if p.name in ("flap_gap", "open_end"):
            continue
        out.append(p)
    out.append(Param("lid_joint_side", "Lid glue tab folds", kind="choice",
                     default="outside", choices=("inside", "outside"),
                     tooltip="Whether the lid's glue tab sits inside or outside "
                             "the lid (inside, it lies between lid and body)"))
    return tuple(out)


SCHEMA = replace(fefco_0200.SCHEMA, code=STYLE, name=NAME, params=_params())


generate = _grain.with_flute(generate)
SCHEMA = _grain.with_flute_param(SCHEMA)
