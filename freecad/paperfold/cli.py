"""``paperfold``: PaperFold on the command line, no FreeCAD needed.

    paperfold styles                                 list the styles
    paperfold schema 0427                            parameters of a style
    paperfold info 0427 300 200 100 3                blank size, counts, values used
    paperfold export 0427 300 200 100 3 -o box.dxf   dieline: .dxf .svg .cf2
    paperfold spec 0427 300 200 100 3 -o box.pdf     specification sheet: .pdf .svg
    paperfold check 0427 300 200 100 3               fold it and check (exit 1 on problems)
    paperfold layout 0427 300 200 100 3 --sheet 1600x1200 -o sheet.dxf
    paperfold catalogue -o styles.pdf                every style, one A4 page each

Dimensions are L B H T (FEFCO: inside L x B x H; ECMA: A x B x H as the
style's ``dimensions`` parameter says) in millimetres. Any style parameter
goes in as ``-p name=value`` (repeatable), for example
``-p flute_direction=vertical -p lock_tabs=no``; ``paperfold schema`` lists
them. ``--json`` gives machine readable output for schema, info, check and
layout. ``--lang sv`` writes the specification sheet, the notes in export
files, the check report, the layout summary and error messages in Swedish
(from the shipped translations; default English). Run it as
``python3 -m freecad.paperfold.cli`` from a checkout.
"""

from __future__ import annotations

import argparse
import json
import math
import sys

from . import __version__
from .core import SCHEMAS, STYLES, get_schema, get_style, style_key


def _value(param, text: str):
    if param.kind == "int":
        return int(text)
    if param.kind == "choice":
        if text not in param.choices:
            raise ValueError(f"{param.name} must be one of {', '.join(param.choices)}")
        return text
    return float(text)


def _kwargs(code: str, items: list[str]) -> dict:
    schema = get_schema(code)
    out = {}
    for item in items or []:
        if "=" not in item:
            raise ValueError(f"-p takes name=value, got {item!r}")
        name, text = item.split("=", 1)
        name = name.strip().replace("-", "_")
        try:
            param = schema.param(name)
        except KeyError:
            raise ValueError(f"{schema.code} has no parameter {name!r}; see "
                             f"'paperfold schema {code}'") from None
        out[name] = _value(param, text.strip())
    return out


def _pattern(a):
    return get_style(a.style)(a.L, a.B, a.H, a.T, **_kwargs(a.style, a.param))


def _clean(v):
    """JSON friendly: NaN to None, tuples to lists, frozensets sorted."""
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, dict):
        return {str(k): _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted(_clean(x) for x in v)
    if hasattr(v, "value") and not isinstance(v, (int, float, str)):
        return v.value  # enums
    return v


def _print_json(obj) -> None:
    print(json.dumps(_clean(obj), indent=2, sort_keys=True))


# Commands -------------------------------------------------------------------


def cmd_styles(a) -> int:
    rows = [(k, SCHEMAS[k].name) for k in STYLES]
    if a.json:
        _print_json([{"code": k, "name": n, "standard": SCHEMAS[k].standard}
                     for k, n in rows])
        return 0
    w = max(len(k) for k, _ in rows)
    for k, n in rows:
        print(f"{k:<{w}}  {n}")
    return 0


def cmd_schema(a) -> int:
    s = get_schema(a.style)
    if a.json:
        _print_json({
            "code": s.code, "name": s.name, "standard": s.standard,
            "dimensions": {k: getattr(s, k).label for k in
                           ("length", "width", "height", "board_thickness")},
            "params": [{"name": p.name, "label": p.label, "kind": p.kind,
                        "default": p.default, "auto": p.auto or None,
                        "choices": list(p.choices) or None,
                        "unconfirmed": p.unconfirmed, "tooltip": p.tooltip}
                       for p in s.params]})
        return 0
    print(f"{s.code}: {s.name} ({s.standard})")
    for k in ("length", "width", "height", "board_thickness"):
        print(f"  {k:<18} {getattr(s, k).label}")
    print("parameters (-p name=value; * = default not backed by a published source):")
    for p in s.params:
        if p.kind == "choice":
            d = f"{p.default} (one of {', '.join(p.choices)})"
        elif p.is_auto:
            d = f"auto: {p.auto}" if p.auto else "auto"
        else:
            d = str(p.default)
        mark = "*" if p.unconfirmed else " "
        print(f" {mark}{p.name:<28} {d}")
    return 0


def cmd_info(a) -> int:
    pat = _pattern(a)
    m = pat.metadata
    w, h = pat.blank_size
    info = {"style": pat.style, "name": m.get("name"), "blank": [w, h],
            "blank_area_mm2": pat.blank_area(), "counts": pat.counts(),
            "viewed_from": m.get("viewed_from"), "params": m.get("params", {}),
            "unconfirmed": m.get("unconfirmed", [])}
    if a.json:
        _print_json(info)
        return 0
    print(f"{pat.style}  {m.get('name', '')}")
    print(f"blank {w:.1f} x {h:.1f} mm, {pat.blank_area() / 1e6:.4f} m2, drawn from the "
          f"{m.get('viewed_from')}")
    print("lines: " + ", ".join(f"{k} {v}" for k, v in pat.counts().items()))
    unc = set(m.get("unconfirmed", []))
    for k, v in m.get("params", {}).items():
        val = f"{v:g}" if isinstance(v, float) else str(v)
        print(f"  {'*' if k in unc else ' '}{k:<28} {val}")
    return 0


def cmd_export(a) -> int:
    from .core.export import export

    kw = {}
    if a.face:
        kw["face"] = a.face
    if a.layers:
        kw["layers"] = a.layers
    print(export(_pattern(a), a.output, lang=a.language, **kw))
    return 0


def cmd_spec(a) -> int:
    from .core.spec import write

    kw = {k: getattr(a, k) for k in ("board", "customer", "job", "drawing_no", "drawn_by",
                                     "date", "title") if getattr(a, k)}
    print(write(_pattern(a), a.output, sheet=a.sheet, scale=a.scale, lang=a.language, **kw))
    return 0


def cmd_catalogue(a) -> int:
    from .core.catalogue import write

    codes = [style_key(c) for c in a.styles.split(",")] if a.styles else None
    print(write(a.output, codes, lang=a.language, date=a.date or None))
    return 0


def cmd_check(a) -> int:
    from .core.fold import check, format_report

    rep = check(_pattern(a))
    if a.json:
        _print_json(rep)
    else:
        print("\n".join(a.language(line) for line in format_report(rep)))
    return 0 if rep["ok"] else 1


def _size(text: str) -> tuple[float, float]:
    try:
        w, h = text.lower().split("x")
        return float(w), float(h)
    except ValueError:
        raise argparse.ArgumentTypeError("sheet size is WIDTHxHEIGHT in mm, e.g. 1600x1200")


def cmd_layout(a) -> int:
    from .core.layout import nest, summary

    pat = _pattern(a)
    W, H = a.sheet
    lay = nest(pat, W, H, gutter=a.gutter, margin=a.margin, common_line=a.common_line,
               head_to_tail=not a.no_pairs)
    if a.output:
        from .core.export import export
        export(lay, a.output, lang=a.language)
    if a.json:
        d = dict(lay.metadata["layout"])
        if a.output:
            d["output"] = a.output
        _print_json(d)
    else:
        print(a.language(summary(lay)))
        if a.output:
            print(a.output)
    return 0


# Parser ---------------------------------------------------------------------


def _dims(p) -> None:
    p.add_argument("style", help="style code, e.g. 0201, FEFCO 0427, A20.20.03.01")
    for n, h in (("L", "length (ECMA: A)"), ("B", "breadth"), ("H", "height"),
                 ("T", "board caliper")):
        p.add_argument(n, type=float, help=f"{h}, mm")
    p.add_argument("-p", "--param", action="append", metavar="NAME=VALUE",
                   help="style parameter (repeatable); see 'paperfold schema STYLE'")


def _lang(p) -> None:
    # also accepted after the command; SUPPRESS keeps the global value
    p.add_argument("--lang", default=argparse.SUPPRESS,
                   help="en (default) or sv, as before the command")


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="paperfold", description="FEFCO / ECMA packaging dielines, fold check, "
        "specification sheets and sheet layouts.",
        epilog="Example: paperfold export 0201 300 200 150 4 -o rsc.dxf")
    ap.add_argument("--version", action="version", version=f"paperfold {__version__}")
    ap.add_argument("--lang", default="en", help="language of sheets, file notes and "
                    "reports: en (default) or sv")
    sub = ap.add_subparsers(dest="command", required=True, metavar="COMMAND")

    p = sub.add_parser("styles", help="list the styles")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_styles)

    p = sub.add_parser("schema", help="parameters of a style")
    p.add_argument("style")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_schema)

    p = sub.add_parser("info", help="blank size, line counts and every value used")
    _dims(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("export", help="write the dieline (.dxf, .svg, .cf2)")
    _dims(p)
    p.add_argument("-o", "--output", required=True, help="file name; the extension "
                   "picks the format")
    p.add_argument("--face", choices=("drawn", "inside", "outside"),
                   help="face to draw from (default: the standard's own)")
    p.add_argument("--layers", help="DXF/SVG layer preset (paperfold, simple)")
    _lang(p)
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("spec", help="write a dimensioned specification sheet (.pdf, .svg)")
    _dims(p)
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--sheet", default="auto",
                   help="auto (A3 or larger), A4 (notes on a second page), A3, A2, A1 or A0")
    p.add_argument("--scale", type=float, help="n of 1:n (default: largest that fits)")
    for opt in ("board", "customer", "job", "drawing-no", "drawn-by", "date", "title"):
        p.add_argument(f"--{opt}", default="")
    _lang(p)
    p.set_defaults(func=cmd_spec)

    p = sub.add_parser("catalogue", help="write a PDF catalogue of the styles, one page "
                       "each (blank at a sample size, its parameters)")
    p.add_argument("-o", "--output", required=True, help="file name (.pdf)")
    p.add_argument("--styles", default="", help="comma separated codes (default: all)")
    p.add_argument("--date", default="", help="date printed on the pages (default: today)")
    _lang(p)
    p.set_defaults(func=cmd_catalogue)

    p = sub.add_parser("check", help="fold the blank and run the structural check "
                       "(exit status 1 on problems)")
    _dims(p)
    p.add_argument("--json", action="store_true")
    _lang(p)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("layout", help="step and repeat on a sheet, with the yield")
    _dims(p)
    p.add_argument("--sheet", type=_size, required=True, metavar="WxH",
                   help="sheet size in mm, e.g. 1600x1200")
    p.add_argument("--gutter", type=float, default=5.0)
    p.add_argument("--margin", type=float, default=10.0)
    p.add_argument("--common-line", action="store_true",
                   help="neighbouring blanks share cut lines (gutter 0)")
    p.add_argument("--no-pairs", action="store_true",
                   help="do not pair blanks head to tail")
    p.add_argument("-o", "--output", help="write the layout (.dxf, .svg, .cf2)")
    p.add_argument("--json", action="store_true")
    _lang(p)
    p.set_defaults(func=cmd_layout)
    return ap


def main(argv: list[str] | None = None) -> int:
    from .core.catalog import load

    ap = parser()
    a = ap.parse_args(argv)
    try:
        a.language = load(a.lang)
    except ValueError as e:
        ap.exit(2, f"paperfold: {e.args[0]}\n")
    if getattr(a, "style", None):
        try:
            a.style = style_key(a.style)
        except KeyError as e:
            ap.exit(2, f"paperfold: {e.args[0]}\n")
    try:
        return a.func(a)
    except (ValueError, KeyError, TypeError) as e:
        msg = e.args[0] if e.args else str(e)
        ap.exit(2, f"paperfold: {a.language(msg) if isinstance(msg, str) else msg}\n")


if __name__ == "__main__":
    raise SystemExit(main())
