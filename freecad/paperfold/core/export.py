"""Production DXF, SVG and CFF2 export of a FlatPattern. Pure Python.

    python3 -m freecad.paperfold.core.export 0201 300 200 150 4 rsc.dxf
    python3 -m freecad.paperfold.core.export A20.20.03.01 60 30 120 0.5 rte.svg
    python3 -m freecad.paperfold.core.export 0201 300 200 150 4 rsc.cf2

Layers
------
There is no standard for DXF layer names in packaging. The die-making
exchange formats (CFF2, DDES) carry numbered line types instead of layers,
and each CAD system and cutting table maps those or the layers to tools in
its own import settings. So every line goes on a layer named for what it
is, and the names are configurable (``layers=``). The default map:

    key               layer             colour (ACI)  linetype
    cut               CUT               7 black       CONTINUOUS
    crease_valley     CREASE_VALLEY     5 blue        DASHED
    crease_mountain   CREASE_MOUNTAIN   1 red         DASHDOT
    perforation       PERF              3 green       DOTTED

Valley and mountain are relative to the face the file is drawn from, which
both files state (a DXF 999 comment, the SVG ``<desc>``). By default that is
the style's own convention: FEFCO layouts from the inside of the case, ECMA
layouts printed side up. ``face="inside"`` or ``"outside"`` mirrors the
blank to the other face if needed, which also swaps valley and mountain. To
put all creases on one layer, map both crease keys to the same name, as
the ``"simple"`` preset does.

DXF details: ASCII DXF R12 (AC1009), the most widely read version, with a
LTYPE and LAYER table, LINE and ARC entities (arcs are real ARC entities,
counter-clockwise as DXF requires), millimetres (``$INSUNITS`` 4,
``$MEASUREMENT`` 1). Entities take colour and linetype from their layer.

SVG details: sizes in mm (``width="...mm"`` with a matching viewBox, so 1
user unit = 1 mm), one Inkscape layer (``<g inkscape:groupmode="layer">``)
per DXF layer name, the outline cut chained into one closed ``<path>`` per
loop (cutting plotters and laser software follow one path without
lifting), arcs as SVG arc commands, no fills unless ``fill_panels=True``.
"""

from __future__ import annotations

from .messages import ENGLISH, Lang, error, msg

import math
import os
import sys
import unicodedata
from dataclasses import replace
from typing import Mapping

from .pattern import Edge, FlatPattern, Fold, LineType, Panel, PanelKind

LINE_KEYS = ("cut", "crease_valley", "crease_mountain", "perforation")

DEFAULT_LAYERS: dict[str, str] = {
    "cut": "CUT",
    "crease_valley": "CREASE_VALLEY",
    "crease_mountain": "CREASE_MOUNTAIN",
    "perforation": "PERF",
}

LAYER_PRESETS: dict[str, dict[str, str]] = {
    "paperfold": DEFAULT_LAYERS,
    # one crease layer, for shops whose tables have no fold direction
    "simple": {
        "cut": "CUT",
        "crease_valley": "CREASE",
        "crease_mountain": "CREASE",
        "perforation": "PERF",
    },
}

# AutoCAD colour index, linetype name, SVG colour, SVG dash pattern
_LOOK = {
    "cut": (7, "CONTINUOUS", "#000000", None),
    "crease_valley": (5, "DASHED", "#1f5fbf", "6 3"),
    "crease_mountain": (1, "DASHDOT", "#c0392b", "6 2 0.5 2"),
    "perforation": (3, "DOTTED", "#2e8b57", "0.5 1.5"),
}

# name, description, pattern (positive dash, negative gap, 0 dot), in mm
_LTYPES = (
    ("CONTINUOUS", "Solid line", ()),
    ("DASHED", "Dashed __ __ __", (6.0, -3.0)),
    ("DASHDOT", "Dash dot __ . __ .", (6.0, -2.0, 0.0, -2.0)),
    ("DOTTED", "Dotted . . . .", (0.0, -1.5)),
)


def line_key(edge: Edge) -> str:
    """Layer key of an edge (one of :data:`LINE_KEYS`)."""
    if edge.line_type is LineType.CUT:
        return "cut"
    if edge.line_type is LineType.PERFORATION:
        return "perforation"
    return "crease_valley" if edge.fold is Fold.VALLEY else "crease_mountain"


def resolve_layers(layers: str | Mapping[str, str] | None) -> dict[str, str]:
    """A full key -> layer name map from a preset name or a partial map."""
    if layers is None:
        return dict(DEFAULT_LAYERS)
    if isinstance(layers, str):
        try:
            return dict(LAYER_PRESETS[layers])
        except KeyError:
            raise KeyError(f"unknown layer preset {layers!r}; known: "
                           f"{', '.join(LAYER_PRESETS)}") from None
    unknown = set(layers) - set(LINE_KEYS)
    if unknown:
        raise KeyError(f"unknown layer keys {sorted(unknown)}; use {LINE_KEYS}")
    out = dict(DEFAULT_LAYERS)
    out.update(layers)
    for k, v in out.items():
        if not v or any(c in v for c in '<>/\\":;?*|=`'):
            raise error("layer name {layer} for {kind} is not valid in DXF", layer=repr(v), kind=k)
    return out


def as_viewed_from(pattern: FlatPattern, face: str = "drawn") -> FlatPattern:
    """The pattern as seen from ``face`` (``"drawn"``, ``"inside"`` or
    ``"outside"``). Seeing the other face mirrors the blank left to right
    and turns every valley into a mountain and back."""
    drawn = pattern.metadata.get("viewed_from", "inside")
    if face in ("drawn", None, drawn):
        return pattern
    if face not in ("inside", "outside"):
        raise error("face must be 'drawn', 'inside' or 'outside'")
    x0, _, x1, _ = pattern.bbox
    m = x0 + x1

    def fx(p):
        return (m - p[0], p[1])

    flip = {Fold.VALLEY: Fold.MOUNTAIN, Fold.MOUNTAIN: Fold.VALLEY, None: None}
    edges = [
        replace(e, start=fx(e.start), end=fx(e.end), fold=flip[e.fold],
                center=fx(e.center) if e.center else None,
                clockwise=not e.clockwise if e.center else e.clockwise)
        for e in pattern.edges
    ]
    panels = [Panel(p.name, p.kind, [fx(q) for q in reversed(p.polygon)],
                    dict(p.metadata)) for p in pattern.panels]
    meta = dict(pattern.metadata)
    meta["viewed_from"] = face
    meta["mirrored_from"] = drawn
    return FlatPattern(pattern.style, panels, edges, meta)


GRAIN_LAYER = "GRAIN"


def grain_arrow(pattern: FlatPattern) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Segments of a double-headed arrow showing the board's grain (ECMA
    fibre / machine direction, or FEFCO flute direction) when the pattern
    has ``metadata["grain"]`` (``{"axis": "x" | "y", "kind": ...}``):
    the shaft first, then the four head strokes. Drawn on the first wall
    panel, 0.4 of its smaller side long. Double headed because the grain is
    an axis, not a sense. Empty when no grain is set."""
    g = pattern.metadata.get("grain")
    if not g:
        return []
    walls = pattern.panels_of(PanelKind.PANEL) or pattern.panels
    x0, y0, x1, y1 = walls[0].bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    half = 0.2 * min(x1 - x0, y1 - y0)
    h = 0.25 * half  # head stroke length
    if g["axis"] == "y":
        a, b = (cx, cy - half), (cx, cy + half)
        heads = [(b, (cx - h, b[1] - h)), (b, (cx + h, b[1] - h)),
                 (a, (cx - h, a[1] + h)), (a, (cx + h, a[1] + h))]
    else:
        a, b = (cx - half, cy), (cx + half, cy)
        heads = [(b, (b[0] - h, cy - h)), (b, (b[0] - h, cy + h)),
                 (a, (a[0] + h, cy - h)), (a, (a[0] + h, cy + h))]
    return [(a, b)] + heads


def _grain_note(pattern: FlatPattern, tr: Lang = ENGLISH) -> str:
    g = pattern.metadata.get("grain")
    if not g:
        return ""
    kind = g.get("kind", "MD")
    if g["axis"] == "y":
        return "; " + tr(msg("grain ({kind}) vertical on this drawing", kind=kind))
    return "; " + tr(msg("grain ({kind}) horizontal on this drawing", kind=kind))


def _face_note(pattern: FlatPattern, tr: Lang = ENGLISH) -> str:
    face = pattern.metadata.get("viewed_from", "inside")
    if face == "outside":
        m = msg("{style}, drawn viewed from the outside of the box; valley and mountain "
                "are relative to that face; units mm", style=pattern.style)
    else:
        m = msg("{style}, drawn viewed from the inside of the box; valley and mountain "
                "are relative to that face; units mm", style=pattern.style)
    return tr(m) + _grain_note(pattern, tr)


def _dieline_note(pattern: FlatPattern, tr: Lang = ENGLISH) -> str:
    return tr(msg("PaperFold dieline: {note}", note=_face_note(pattern, tr)))


def ascii_text(s: str) -> str:
    """``s`` for an ASCII file (DXF R12, CFF2): accents dropped where
    Unicode decomposes the letter (a ring and a umlaut become a, o umlaut
    becomes o), anything else outside ASCII becomes "?"."""
    out = []
    for c in str(s):
        if ord(c) < 128:
            out.append(c)
            continue
        base = "".join(b for b in unicodedata.normalize("NFKD", c)
                       if not unicodedata.combining(b))
        out.append(base if base and base.isascii() else "?")
    return "".join(out)


def _offset(pattern: FlatPattern, origin: str) -> tuple[float, float]:
    if origin == "blank":
        x0, y0, _, _ = pattern.bbox
        return (-x0, -y0)
    if origin == "pattern":
        return (0.0, 0.0)
    raise error("origin must be 'blank' or 'pattern'")


# DXF ------------------------------------------------------------------------


def _num(v: float) -> str:
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _arc_angles(e: Edge) -> tuple[float, float]:
    """DXF arc start and end angles in degrees, counter-clockwise."""
    cx, cy = e.center
    a = math.degrees(math.atan2(e.start[1] - cy, e.start[0] - cx)) % 360.0
    b = math.degrees(math.atan2(e.end[1] - cy, e.end[0] - cx)) % 360.0
    return (b, a) if e.clockwise else (a, b)


def to_dxf(pattern: FlatPattern, layers: str | Mapping[str, str] | None = None,
           face: str = "drawn", origin: str = "blank", lang: Lang | None = None) -> str:
    """ASCII DXF R12 of the pattern; see the module docstring. ``lang``
    (``core.messages.Lang``) translates the 999 comment, reduced to ASCII
    (:func:`ascii_text`); layer names stay as they are."""
    pattern = as_viewed_from(pattern, face)
    names = resolve_layers(layers)
    dx, dy = _offset(pattern, origin)
    out: list[str] = []

    def g(code: int, value) -> None:
        out.append(f"{code:>3}")
        out.append(_num(value) if isinstance(value, float) else str(value))

    g(999, ascii_text(_dieline_note(pattern, lang or ENGLISH)))
    x0, y0, x1, y1 = pattern.bbox
    g(0, "SECTION"); g(2, "HEADER")
    g(9, "$ACADVER"); g(1, "AC1009")
    g(9, "$INSUNITS"); g(70, 4)
    g(9, "$MEASUREMENT"); g(70, 1)
    g(9, "$EXTMIN"); g(10, x0 + dx); g(20, y0 + dy); g(30, 0.0)
    g(9, "$EXTMAX"); g(10, x1 + dx); g(20, y1 + dy); g(30, 0.0)
    g(9, "$LTSCALE"); g(40, 1.0)
    g(0, "ENDSEC")

    # layers in use, in key order, each name once (keys may share a name)
    used = {line_key(e) for e in pattern.edges}
    layer_rows: dict[str, str] = {}
    for k in LINE_KEYS:
        if k in used and names[k] not in layer_rows:
            layer_rows[names[k]] = k

    g(0, "SECTION"); g(2, "TABLES")
    g(0, "TABLE"); g(2, "LTYPE"); g(70, len(_LTYPES))
    for name, desc, pat in _LTYPES:
        g(0, "LTYPE"); g(2, name); g(70, 0); g(3, desc); g(72, 65)
        g(73, len(pat)); g(40, float(sum(abs(v) for v in pat)))
        for v in pat:
            g(49, float(v))
    g(0, "ENDTAB")
    arrow = grain_arrow(pattern)
    g(0, "TABLE"); g(2, "LAYER"); g(70, len(layer_rows) + 1 + bool(arrow))
    g(0, "LAYER"); g(2, "0"); g(70, 0); g(62, 7); g(6, "CONTINUOUS")
    for name, k in layer_rows.items():
        colour, ltype, _, _ = _LOOK[k]
        g(0, "LAYER"); g(2, name); g(70, 0); g(62, colour); g(6, ltype)
    if arrow:  # annotation only: grey, never a tool layer
        g(0, "LAYER"); g(2, GRAIN_LAYER); g(70, 0); g(62, 8); g(6, "CONTINUOUS")
    g(0, "ENDTAB")
    g(0, "ENDSEC")

    g(0, "SECTION"); g(2, "ENTITIES")
    for e in pattern.edges:
        layer = names[line_key(e)]
        if e.is_arc:
            a, b = _arc_angles(e)
            g(0, "ARC"); g(8, layer)
            g(10, e.center[0] + dx); g(20, e.center[1] + dy); g(30, 0.0)
            g(40, float(e.radius)); g(50, a); g(51, b)
        else:
            g(0, "LINE"); g(8, layer)
            g(10, e.start[0] + dx); g(20, e.start[1] + dy); g(30, 0.0)
            g(11, e.end[0] + dx); g(21, e.end[1] + dy); g(31, 0.0)
    for (ax, ay), (bx, by) in arrow:
        g(0, "LINE"); g(8, GRAIN_LAYER)
        g(10, ax + dx); g(20, ay + dy); g(30, 0.0)
        g(11, bx + dx); g(21, by + dy); g(31, 0.0)
    g(0, "ENDSEC")
    g(0, "EOF")
    return "\n".join(out) + "\n"


def read_dxf_entities(text: str) -> list[dict]:
    """Tiny reader for the entities this module writes (for tests and
    round trips without ezdxf). Returns dicts with ``type``, ``layer`` and
    the numeric group codes."""
    lines = text.splitlines()
    pairs = [(int(lines[i].strip()), lines[i + 1].strip())
             for i in range(0, len(lines) - 1, 2)]
    out, cur, in_entities = [], None, False
    for code, value in pairs:
        if code == 2 and value == "ENTITIES":
            in_entities = True
            continue
        if not in_entities:
            continue
        if code == 0:
            if cur:
                out.append(cur)
            if value in ("ENDSEC", "EOF"):
                break
            cur = {"type": value}
        elif cur is not None:
            cur["layer" if code == 8 else code] = (
                value if code == 8 else float(value))
    return out


# SVG ------------------------------------------------------------------------


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


_FILLS = {PanelKind.PANEL: "#f4ead8", PanelKind.FLAP: "#ede0c8",
          PanelKind.GLUE_TAB: "#d9c7a3"}


def to_svg(pattern: FlatPattern, layers: str | Mapping[str, str] | None = None,
           face: str = "drawn", margin: float = 0.0, fill_panels: bool = False,
           stroke_width: float = 0.25, lang: Lang | None = None) -> str:
    """Layered SVG of the pattern in true mm; see the module docstring.
    ``lang`` (``core.messages.Lang``) translates the ``<desc>`` note."""
    pattern = as_viewed_from(pattern, face)
    names = resolve_layers(layers)
    x0, y0, x1, y1 = pattern.bbox
    w, h = x1 - x0 + 2 * margin, y1 - y0 + 2 * margin

    def tx(p) -> str:
        # SVG is y-down, the pattern y-up
        return f"{_num(p[0] - x0 + margin)},{_num(y1 - p[1] + margin)}"

    def seg(e: Edge) -> str:
        """Path command from e.start to e.end (current point is e.start)."""
        if not e.is_arc:
            return f"L{tx(e.end)}"
        large = 1 if abs(e.sweep) > math.pi else 0
        # tx() keeps the picture upright (a counter-clockwise arc still
        # looks counter-clockwise), and SVG sweep-flag 1 is clockwise on
        # screen
        sweep = 1 if e.clockwise else 0
        r = _num(e.radius)
        return f"A{r},{r} 0 {large} {sweep} {tx(e.end)}"

    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
        f'width="{_num(w)}mm" height="{_num(h)}mm" viewBox="0 0 {_num(w)} {_num(h)}">',
        f"<title>{_esc(pattern.style)}</title>",
        f"<desc>{_esc(_dieline_note(pattern, lang or ENGLISH))}</desc>",
    ]
    if fill_panels:
        out.append('<g id="PANELS" inkscape:groupmode="layer" '
                   'inkscape:label="PANELS" stroke="none">')
        for p in pattern.panels:
            pts = " ".join(tx(q) for q in p.polygon)
            out.append(f'<polygon id="panel-{_esc(p.name)}" points="{pts}" '
                       f'fill="{_FILLS[p.kind]}"/>')
        out.append("</g>")

    groups: dict[str, list[str]] = {}
    look: dict[str, str] = {}
    # creases and perforations first, cuts on top
    for k in ("crease_valley", "crease_mountain", "perforation", "cut"):
        look.setdefault(names[k], k)
    for i, e in enumerate(pattern.edges):
        if e.line_type is LineType.CUT:
            continue
        attrs = f' data-line="{e.line_type.value}"'
        if e.fold is not None:
            attrs += f' data-fold="{e.fold.value}"'
        if e.angle is not None:
            attrs += f' data-angle="{_num(float(e.angle))}"'
        groups.setdefault(names[line_key(e)], []).append(
            f'<path id="edge-{i}" d="M{tx(e.start)} {seg(e)}"{attrs}/>')
    for n, loop in enumerate(pattern.cut_loop_edges()):
        d = [f"M{tx(loop[0].start)}"] + [seg(e) for e in loop]
        closed = math.dist(loop[0].start, loop[-1].end) < 1e-6
        if closed:
            d.append("Z")
        groups.setdefault(names["cut"], []).append(
            f'<path id="cut-{n}" d="{" ".join(d)}" data-line="cut"/>')

    for name, k in look.items():
        if name not in groups:
            continue
        _, _, colour, dash = _LOOK[k]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(
            f'<g id="{_esc(name)}" inkscape:groupmode="layer" '
            f'inkscape:label="{_esc(name)}" fill="none" stroke="{colour}" '
            f'stroke-width="{_num(stroke_width)}" stroke-linecap="round" '
            f'stroke-linejoin="round"{dash_attr}>')
        out.extend(groups.pop(name))
        out.append("</g>")
    arrow = grain_arrow(pattern)
    if arrow:
        d = " ".join(f"M{tx(a)} L{tx(b)}" for a, b in arrow)
        kind = pattern.metadata["grain"].get("kind", "MD")
        out.append(f'<g id="{GRAIN_LAYER}" inkscape:groupmode="layer" '
                   f'inkscape:label="{GRAIN_LAYER}" fill="none" stroke="#888888" '
                   f'stroke-width="{_num(stroke_width)}" stroke-linecap="round">')
        out.append(f'<path id="grain" d="{d}" data-grain="{_esc(kind)}" '
                   f'data-axis="{pattern.metadata["grain"]["axis"]}"/>')
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


# CFF2 -----------------------------------------------------------------------
#
# Common File Format revision 2, the plain text exchange format between
# packaging CAD systems and die makers. Written from "Common File Format
# Revision 2. (cff2)" (the specification text, PDF dated 1998, as kept in
# the GPL CF2DXF converter's repository, github.com/bikinon/CF2DXF), with
# the arc direction sign confirmed by two independent sources (see
# ``to_cff2``).

CFF2_LINE_TYPES: dict[str, tuple[int, int]] = {
    # key -> (common file line type, auxiliary line type)
    "cut": (1, 0),  # 1 Cut
    "crease_valley": (2, 0),  # 2 Crease
    "crease_mountain": (2, 0),  # CFF2 has no fold direction for creases
    "perforation": (3, 0),  # 3 Perforation; aux type = rule size, shop specific
}

# Points (1/72 in). 2 pt rule is the usual carton cutting and creasing rule;
# corrugated shops often use 3 pt. Override per shop.
CFF2_POINTAGE = 2.0

# The spec allows only these characters in a file (plus space in text).
_CFF2_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-$:%,. ")


def _cff2_text(s: str) -> str:
    """Text reduced to the characters the CFF2 spec allows."""
    s = ascii_text(s).replace("/", "-").replace("(", "").replace(")", "")
    return "".join(c if c in _CFF2_CHARS else "_" for c in s).strip()


def _cff2_name(s: str) -> str:
    name = "".join(c for c in s.upper() if c.isalnum() or c == "_")
    return name or "PAPERFOLD"


def to_cff2(pattern: FlatPattern, face: str = "drawn", origin: str = "blank",
            line_types: Mapping[str, tuple[int, int]] | None = None,
            pointage: float | Mapping[str, float] = CFF2_POINTAGE,
            name: str | None = None, subroutine: bool = False,
            lang: Lang | None = None) -> str:
    """CFF2 (Common File Format revision 2) text of the pattern. ``lang``
    (``core.messages.Lang``) translates the ORDER block's notes (reduced to
    the characters CFF2 allows).

    Layout, per the specification::

        $BOF
        V2
        ORDER                      order block: free text lines up to END
        ...
        END
        MAIN,<name>
        UM                         units metric (mm)
        LL,<x>,<y>                 drawing limits, lower left
        UR,<x>,<y>                 upper right
        SCALE,1,1
        L,p,t,at,sx,sy,ex,ey,nbridges,wbridge
        A,p,t,at,sx,sy,ex,ey,cx,cy,dir,nbridges,wbridge
        END
        $EOF

    ``p`` is the pointage (rule thickness in points), ``t`` the common file
    line type (1 cut, 2 crease, 3 perforation, 4 score/half cut, ...),
    ``at`` the auxiliary line type (the rule size, shop specific; 0 here).
    Arc direction ``dir`` is 1 for counter-clockwise from start to end and
    -1 for clockwise. The spec only writes "+/-1"; the sense is confirmed
    by ArtiosCAD's GNC driver guide (its CFF2 example closes a left-turning
    quarter arc with 1) and by the CF2DXF converter (it reads -1 by
    swapping start and end of a counter-clockwise DXF arc). No bridges
    (nicks) are written: 0, 0.

    CFF2 has no fold direction, so valley and mountain creases are both
    type 2 by default; ``line_types`` maps any of :data:`LINE_KEYS` to
    another ``(type, aux)``. ``pointage`` is one value or a map by key.
    ``face`` and ``origin`` work as for :func:`to_dxf`; the order block
    states the face. With ``subroutine=True`` the geometry goes in a
    ``SUB`` called once from ``MAIN`` at 0, 0 (some systems write files
    that way); by default it sits directly in ``MAIN``, as in the spec's
    own example.
    """
    pattern = as_viewed_from(pattern, face)
    types = dict(CFF2_LINE_TYPES)
    if line_types:
        unknown = set(line_types) - set(LINE_KEYS)
        if unknown:
            raise KeyError(f"unknown line keys {sorted(unknown)}; use {LINE_KEYS}")
        types.update({k: (int(v[0]), int(v[1])) for k, v in line_types.items()})
    if isinstance(pointage, Mapping):
        unknown = set(pointage) - set(LINE_KEYS)
        if unknown:
            raise KeyError(f"unknown line keys {sorted(unknown)}; use {LINE_KEYS}")
        points = {k: float(pointage.get(k, CFF2_POINTAGE)) for k in LINE_KEYS}
    else:
        points = {k: float(pointage) for k in LINE_KEYS}
    dx, dy = _offset(pattern, origin)
    x0, y0, x1, y1 = pattern.bbox
    main = _cff2_name(name or pattern.style)[:32]
    face_now = pattern.metadata.get("viewed_from", "inside")

    tr = lang or ENGLISH
    out = ["$BOF", "V2", "ORDER",
           _cff2_text(tr(msg("Style : {style}", style=pattern.style))),
           _cff2_text(tr(msg("Drawn from : outside of the box") if face_now == "outside"
                         else msg("Drawn from : inside of the box"))),
           "Units : mm",
           _cff2_text(tr(msg("Creases : type 2, no fold direction in CFF2"))),
           "Generator : PaperFold",
           "END",
           f"MAIN,{main}", "UM",
           f"LL,{_num(x0 + dx)},{_num(y0 + dy)}",
           f"UR,{_num(x1 + dx)},{_num(y1 + dy)}",
           "SCALE,1,1"]
    body: list[str] = []
    for e in pattern.edges:
        k = line_key(e)
        t, at = types[k]
        head = f"{_num(points[k])},{t},{at}"
        sx, sy = _num(e.start[0] + dx), _num(e.start[1] + dy)
        ex, ey = _num(e.end[0] + dx), _num(e.end[1] + dy)
        if e.is_arc:
            cx, cy = _num(e.center[0] + dx), _num(e.center[1] + dy)
            d = -1 if e.clockwise else 1
            body.append(f"A,{head},{sx},{sy},{ex},{ey},{cx},{cy},{d},0,0")
        else:
            body.append(f"L,{head},{sx},{sy},{ex},{ey},0,0")
    grain = pattern.metadata.get("grain")
    if grain:
        # CFF2 line type 46 (dimensions), aux 3: arrow heads at both ends
        (ax, ay), (bx, by) = grain_arrow(pattern)[0]
        body.append(f"L,{_num(points['cut'])},46,3,{_num(ax + dx)},{_num(ay + dy)},"
                    f"{_num(bx + dx)},{_num(by + dy)},0,0")
        kind = grain.get("kind", "MD")
        note = (msg("Grain : {kind} vertical, type 46 arrow", kind=kind) if grain["axis"] == "y"
                else msg("Grain : {kind} horizontal, type 46 arrow", kind=kind))
        out.insert(out.index("Generator : PaperFold"), _cff2_text(tr(note)))
    sub = main[:8]
    if subroutine:
        out += [f"C,{sub},0,0,0,1,1", "END", f"SUB,{sub}", *body, "END"]
    else:
        out += [*body, "END"]
    out.append("$EOF")
    return "\n".join(out) + "\n"


def read_cff2(text: str) -> dict:
    """Tiny reader for what :func:`to_cff2` writes (round trip tests).

    Returns ``{"units", "ll", "ur", "calls", "lines", "arcs"}``; each line or arc is
    a dict of its fields, subroutine calls applied (translation only)."""
    subs: dict[str, list[dict]] = {}
    calls: list[tuple[str, float, float]] = []
    main: list[dict] = []
    res = {"units": None, "ll": None, "ur": None}
    cur = None
    section = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        f = [v.strip() for v in line.split(",")]
        tag = f[0]
        if section == "order":
            if tag == "END":
                section = None
            continue
        if tag == "ORDER":
            section = "order"
        elif tag == "MAIN":
            cur = main
        elif tag == "SUB":
            cur = subs.setdefault(f[1], [])
        elif tag == "END":
            cur = None
        elif tag in ("UM", "UI"):
            res["units"] = tag
        elif tag in ("LL", "UR"):
            res[tag.lower()] = (float(f[1]), float(f[2]))
        elif tag == "C":
            calls.append((f[1], float(f[2]), float(f[3])))
        elif tag in ("L", "A") and cur is not None:
            nums = [float(v) for v in f[1:] if v != ""]
            rec = {"type": tag, "pointage": nums[0], "line_type": int(nums[1]),
                   "aux": int(nums[2]), "start": (nums[3], nums[4]),
                   "end": (nums[5], nums[6])}
            if tag == "A":
                rec.update(center=(nums[7], nums[8]), dir=int(nums[9]),
                           bridges=int(nums[10]), bridge_width=nums[11])
            else:
                rec.update(bridges=int(nums[7]), bridge_width=nums[8])
            cur.append(rec)
    items = list(main)
    for name, ox, oy in calls:
        for r in subs.get(name, []):
            q = dict(r)
            for key in ("start", "end", "center"):
                if key in q:
                    q[key] = (q[key][0] + ox, q[key][1] + oy)
            items.append(q)
    res["calls"] = calls
    res["lines"] = [r for r in items if r["type"] == "L"]
    res["arcs"] = [r for r in items if r["type"] == "A"]
    return res


# Files ----------------------------------------------------------------------


def export(pattern: FlatPattern, path: str, **kwargs) -> str:
    """Write ``pattern`` to ``path`` as DXF, SVG or CFF2 (``.cf2`` or
    ``.cff2``), chosen by extension. Keyword arguments go to
    :func:`to_dxf`, :func:`to_svg` or :func:`to_cff2`. Returns the path."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".dxf":
        text = to_dxf(pattern, **kwargs)
    elif ext == ".svg":
        text = to_svg(pattern, **kwargs)
    elif ext in (".cf2", ".cff2"):
        text = to_cff2(pattern, **kwargs)
    else:
        raise error("unsupported extension {ext}; use .dxf, .svg or .cf2", ext=repr(ext))
    # DXF R12 and CFF2 are ASCII; names and notes are ASCII by construction
    ascii_ = ext in (".dxf", ".cf2", ".cff2")
    with open(path, "w", encoding="ascii" if ascii_ else "utf-8",
              newline="\n") as f:
        f.write(text)
    return path


def main(argv: list[str]) -> int:
    from .styles import get_style

    args = [a for a in argv if not a.startswith("--")]
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    if len(args) != 6:
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        print("usage: python3 -m freecad.paperfold.core.export CODE L W H T OUT.{dxf,svg,cf2}"
              " [--face=inside|outside] [--layers=simple]", file=sys.stderr)
        return 2
    code, L, W, H, T, path = args
    pattern = get_style(code)(float(L), float(W), float(H), float(T))
    export(pattern, path, **opts)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
