"""Style catalogue: every style on one A4 page, as a PDF.

Each page shows the style's blank at a sample size (the same sizes the
GUI style browser uses: FEFCO corrugated, ECMA folding carton), fitted to
the page with its cut, crease and perforation lines in the specification
sheet's line styles, the size it was drawn at, the blank's size, area and
rule lengths, and every parameter with the value it resolved to (``*``
marks the unconfirmed defaults). A first page lists the styles with
their page numbers.

Pure Python: the pages are :class:`spec.Prim` primitives written by the
specification sheet's PDF writer (:func:`spec.pdf_document`), so the
catalogue has the same fonts, encoding (WinAnsi, 7-bit file) and
translations (``lang``) as the sheet.
"""

from __future__ import annotations

import datetime as _dt
import os

from .messages import ENGLISH, Lang, error, msg
from .pattern import LineType
from .spec import (BLACK, GREY, LIGHT, LINE_STYLES, Prim, _box_dims, _fmt, _sample,
                   pdf_document, text_width)
from .export import line_key

PAGE_W, PAGE_H = 210.0, 297.0  # A4 portrait, mm
MARGIN = 12.0
DRAW_TOP, DRAW_BOTTOM = 34.0, 168.0  # the blank's box on the page

#: sample inside dimensions (L, W, H, T) tried in turn per standard: FEFCO
#: corrugated sizes, ECMA folding carton sizes (a tray needs a low one)
SAMPLES = {
    "FEFCO": [(300, 200, 150, 4), (300, 225, 150, 4), (400, 300, 120, 4)],
    "ECMA": [(60, 30, 120, 0.5), (200, 150, 50, 0.5), (100, 60, 150, 0.5)],
}


def sample_pattern(code: str):
    """The style's blank at the first sample size it accepts, or None."""
    from .styles import SCHEMAS, STYLES

    gen, schema = STYLES[code], SCHEMAS[code]
    for dims in SAMPLES.get(schema.standard, SAMPLES["FEFCO"]):
        try:
            return gen(*dims)
        except (ValueError, TypeError):
            continue
    return None


def _value(v, tr: Lang) -> str:
    if isinstance(v, bool):
        return tr.style("yes" if v else "no")
    if isinstance(v, (int, float)):
        return tr.num(_fmt(float(v)))
    return tr.style(str(v))


def style_page(code: str, page: int, total: int, *, lang: Lang | None = None,
               date: str = "") -> list[Prim]:
    """The catalogue page of one style (primitives in page mm, y down)."""
    from .styles import SCHEMAS

    tr = lang or ENGLISH
    schema = SCHEMAS[code]
    pat = sample_pattern(code)
    if pat is None:
        raise error("no sample size suits {style}", style=code)
    m = pat.metadata
    x0, y0, x1, y1 = MARGIN, MARGIN, PAGE_W - MARGIN, PAGE_H - MARGIN
    out = [Prim("text", [(x0, y0 + 6.0)], text=code, size=6.0, bold=True),
           Prim("text", [(x1, y0 + 2.5)], text=tr(msg("PaperFold style catalogue")),
                size=2.6, anchor="end", color=GREY),
           Prim("text", [(x0, y0 + 13.0)], text=tr.style(schema.name), size=3.8),
           Prim("line", [(x0, y0 + 16.5), (x1, y0 + 16.5)], width=0.35)]

    # the blank, fitted into its box
    bx0, by0, bx1, by1 = pat.bbox
    bw, bh = bx1 - bx0, by1 - by0
    s = min((x1 - x0) / bw, (DRAW_BOTTOM - DRAW_TOP) / bh)
    ox = (x0 + x1) / 2 - (bx0 + bx1) / 2 * s
    oy = (DRAW_TOP + DRAW_BOTTOM) / 2 + (by0 + by1) / 2 * s

    def T(p):
        return (ox + p[0] * s, oy - p[1] * s)

    order = {"crease_valley": 0, "crease_mountain": 0, "perforation": 1, "cut": 2}
    for e in sorted(pat.edges, key=lambda e: order[line_key(e)]):
        k = line_key(e)
        st = LINE_STYLES[k]
        dash = [d * max(0.4, min(1.0, s * 4)) for d in st["dash"]] if st["dash"] else None
        out.append(Prim("line", [T(p) for p in _sample(e)], width=0.3 if k == "cut" else 0.2,
                        color=st["color"], dash=dash))

    # what it was drawn at
    knife = sum(e.length for e in pat.edges if e.line_type is LineType.CUT)
    crease = sum(e.length for e in pat.edges if e.line_type is LineType.CREASE)
    y = DRAW_BOTTOM + 9.0
    out.append(Prim("line", [(x0, y - 5.0), (x1, y - 5.0)], width=0.2, color=LIGHT))
    T_ = m.get("board_thickness")
    rows = [
        (tr(msg("Box")), tr(_box_dims(pat))),
        (tr(msg("Board")), tr(msg("caliper T {t} mm", t=_fmt(T_))) if T_ is not None else "-"),
        (tr(msg("Blank")), tr(msg("{w} x {h} mm, {area} m²", w=_fmt(bw), h=_fmt(bh),
                                  area=f"{pat.blank_area() / 1e6:.4f}"))),
        (tr(msg("Rule")), tr(msg("cut {cut} m, crease {crease} m", cut=f"{knife / 1000:.3f}",
                                 crease=f"{crease / 1000:.3f}"))),
    ]
    for label, value in rows:
        out.append(Prim("text", [(x0, y)], text=label, size=2.8, bold=True))
        out.append(Prim("text", [(x0 + 22.0, y)], text=value, size=2.8))
        y += 4.6

    # parameters, two columns
    y += 3.0
    out.append(Prim("text", [(x0, y)], text=tr(msg("Parameters (as drawn)")), size=3.2,
                    bold=True))
    y += 5.5
    params = m.get("params", {})
    items = []
    for p in schema.params:
        if p.name not in params or p.main:
            continue
        mark = " *" if p.unconfirmed else ""
        items.append((tr.style(p.label) + mark, _value(params[p.name], tr)))
    col_w = (x1 - x0) / 2
    rows_per_col = max(1, -(-len(items) // 2))
    size = 2.5
    room = y1 - 10.0 - y
    while rows_per_col * size * 1.55 > room and size > 1.6:
        size -= 0.1
    step = size * 1.55
    for i, (label, value) in enumerate(items):
        col, row = divmod(i, rows_per_col)
        cx, cy = x0 + col * col_w, y + row * step
        vw = text_width(value, size)
        lw = col_w - vw - 6.0
        if text_width(label, size) > lw:
            while text_width(label + "\u2026", size) > lw and len(label) > 4:
                label = label[:-1]
            label = label.rstrip() + "\u2026"
        out.append(Prim("text", [(cx, cy)], text=label, size=size))
        out.append(Prim("text", [(cx + col_w - 4.0, cy)], text=value, size=size,
                        anchor="end"))

    # footer
    out.append(Prim("line", [(x0, y1 - 6.0), (x1, y1 - 6.0)], width=0.2, color=LIGHT))
    out.append(Prim("text", [(x0, y1 - 1.5)],
                    text=tr(msg("* unconfirmed default: no public source gives it")),
                    size=2.3, color=GREY))
    out.append(Prim("text", [(x1, y1 - 1.5)],
                    text=f"{date}   " + tr(msg("page {n} of {total}", n=page, total=total)),
                    size=2.3, anchor="end", color=GREY))
    return out


def index_page(codes: list[str], total: int, *, lang: Lang | None = None,
               date: str = "", version: str = "") -> list[Prim]:
    """The first page: title and the styles with their page numbers."""
    from .styles import SCHEMAS

    tr = lang or ENGLISH
    x0, y0, x1, y1 = MARGIN, MARGIN, PAGE_W - MARGIN, PAGE_H - MARGIN
    out = [Prim("text", [(x0, y0 + 10.0)], text=tr(msg("PaperFold style catalogue")),
                size=8.0, bold=True),
           Prim("text", [(x0, y0 + 18.0)],
                text=tr(msg("{n} styles, each drawn at a sample size with its default "
                            "parameters", n=len(codes))), size=3.2),
           Prim("text", [(x0, y0 + 23.5)], text=f"PaperFold {version}   {date}".strip(),
                size=2.8, color=GREY),
           Prim("line", [(x0, y0 + 27.0), (x1, y0 + 27.0)], width=0.35),
           Prim("text", [(x0, y0 + 35.0)], text=tr(msg("Style")), size=3.0, bold=True),
           Prim("text", [(x1, y0 + 35.0)], text=tr(msg("Page")), size=3.0, bold=True,
                anchor="end")]
    size = 3.0
    step = min(6.0, (y1 - y0 - 50.0) / max(1, len(codes)))
    size = min(size, step / 1.6)
    y = y0 + 42.0
    for k, code in enumerate(codes):
        out.append(Prim("text", [(x0, y)], text=code, size=size, bold=True))
        out.append(Prim("text", [(x0 + 38.0, y)], text=tr.style(SCHEMAS[code].name),
                        size=size))
        out.append(Prim("text", [(x1, y)], text=str(k + 2), size=size, anchor="end"))
        y += step
    out.append(Prim("text", [(x0, y1 - 1.5)],
                    text=tr(msg("FEFCO styles: inside dimensions; ECMA styles: crease "
                                "centre to crease centre unless the style says otherwise.")),
                    size=2.3, color=GREY))
    out.append(Prim("text", [(x1, y1 - 1.5)],
                    text=tr(msg("page {n} of {total}", n=1, total=total)), size=2.3,
                    anchor="end", color=GREY))
    return out


def to_pdf(codes: list[str] | None = None, *, lang: Lang | None = None,
           date: str | None = None) -> bytes:
    """The catalogue (all styles, or ``codes``, e.g. "0201" or
    "A55.20.01.03") as PDF bytes."""
    from .. import __version__
    from .styles import STYLES, style_key

    codes = [style_key(c) for c in codes] if codes else list(STYLES)
    date = date or _dt.date.today().isoformat()
    total = len(codes) + 1
    pages = [(index_page(codes, total, lang=lang, date=date, version=__version__),
              PAGE_W, PAGE_H)]
    for k, code in enumerate(codes):
        pages.append((style_page(code, k + 2, total, lang=lang, date=date), PAGE_W, PAGE_H))
    return pdf_document(pages, "PaperFold style catalogue")


def write(path: str, codes: list[str] | None = None, **kw) -> str:
    """Write the catalogue to ``path`` (.pdf); returns the path."""
    if os.path.splitext(path)[1].lower() != ".pdf":
        raise error("catalogue path must end in .pdf")
    with open(path, "wb") as f:
        f.write(to_pdf(codes, **kw))
    return path
