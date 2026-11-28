"""Minimal SVG preview of a FlatPattern, for eyeballing results.

Not the production exporter (that is milestone 5); just enough to see the
blank. Cuts are solid black, valley creases dashed blue, mountain creases
dash-dot red, perforations dotted green. Glue tabs are shaded. Valley and
mountain are relative to the drawn face (inside for FEFCO, printed side
for ECMA), so inward folds are blue on a FEFCO blank and red on an ECMA one.

    python3 -m freecad.paperfold.core.svg 0201 300 200 150 3 out.svg
"""

from __future__ import annotations

import math
import sys

from .pattern import Edge, FlatPattern, Fold, LineType, PanelKind

_STROKES = {
    "cut": 'stroke="#000" stroke-width="0.6"',
    "valley": 'stroke="#1f5fbf" stroke-width="0.5" stroke-dasharray="6 3"',
    "mountain": 'stroke="#c0392b" stroke-width="0.5" stroke-dasharray="6 2 1 2"',
    "perforation": 'stroke="#2e8b57" stroke-width="0.5" stroke-dasharray="1.5 1.5"',
}
_FILLS = {
    PanelKind.PANEL: "#f4ead8",
    PanelKind.FLAP: "#ede0c8",
    PanelKind.GLUE_TAB: "#d9c7a3",
}


def _stroke(e: Edge) -> str:
    if e.line_type is LineType.CREASE:
        return _STROKES["valley" if e.fold is Fold.VALLEY else "mountain"]
    return _STROKES[e.line_type.value]


def to_svg(pattern: FlatPattern, margin: float = 10.0) -> str:
    x0, y0, x1, y1 = pattern.bbox
    w, h = x1 - x0 + 2 * margin, y1 - y0 + 2 * margin

    def tx(p: tuple[float, float]) -> str:
        # flip y: SVG is y-down, the pattern is y-up
        return f"{p[0] - x0 + margin:.3f},{y1 - p[1] + margin:.3f}"

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}mm" '
        f'height="{h:.3f}mm" viewBox="0 0 {w:.3f} {h:.3f}">',
        f"<title>{pattern.style}</title>",
        f'<rect width="{w:.3f}" height="{h:.3f}" fill="#fff"/>',
        '<g id="panels" stroke="none">',
    ]
    for p in pattern.panels:
        pts = " ".join(tx(q) for q in p.polygon)
        out.append(f'<polygon id="{p.name}" points="{pts}" fill="{_FILLS[p.kind]}"/>')
    out.append("</g>")
    for lt in (LineType.CREASE, LineType.PERFORATION, LineType.CUT):
        out.append(f'<g id="{lt.value}" fill="none" stroke-linecap="round">')
        for e in pattern.edges_of(lt):
            a, b = tx(e.start).split(","), tx(e.end).split(",")
            if e.is_arc:
                # tx() keeps the picture upright, and SVG sweep 1 is
                # clockwise on screen
                large = 1 if abs(e.sweep) > math.pi else 0
                sweep = 1 if e.clockwise else 0
                r = f"{e.radius:.3f}"
                out.append(
                    f'<path d="M{a[0]},{a[1]} A{r},{r} 0 {large} {sweep} {b[0]},{b[1]}" '
                    f"{_stroke(e)}/>"
                )
                continue
            out.append(
                f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" {_stroke(e)}/>'
            )
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    from .styles import get_style

    if len(argv) != 6:
        print(__doc__.strip().splitlines()[-1].strip(), file=sys.stderr)
        return 2
    code, L, W, H, T, path = argv
    pattern = get_style(code)(float(L), float(W), float(H), float(T))
    with open(path, "w", encoding="utf-8") as f:
        f.write(to_svg(pattern))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
