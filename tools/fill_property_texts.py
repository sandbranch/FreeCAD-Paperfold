#!/usr/bin/env python3
"""Fill the "App::Property" translations that derive from the style
schemas (option property names, tooltips, auto switch documentation; see
tools/gen_schema_strings.py) from each locale's "PaperFoldStyle"
translations, so they are translated once, in one place.

    python3 tools/fill_property_texts.py        (every PaperFold_*.ts)

Run after lupdate and before lrelease (tools/update_translations.sh does).
Only entries still marked unfinished, or whose derived text changed, are
written; the file is edited as text, as tools/ts_fill.py does.
"""

from __future__ import annotations

import glob
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TR = os.path.join(ROOT, "freecad", "paperfold", "resources", "translations")
sys.path.insert(0, os.path.join(ROOT, "tools"))

import gen_schema_strings as gss  # noqa: E402

CTX = re.compile(r"<context>\s*<name>(.*?)</name>(.*?)</context>", re.S)
MSG = re.compile(r"<message>.*?</message>", re.S)
SRC = re.compile(r"<source>(.*?)</source>", re.S)
TRN = re.compile(r"<translation( type=\"unfinished\")?>(.*?)</translation>", re.S)


def table(text: str, context: str) -> dict[str, str]:
    out = {}
    for name, body in CTX.findall(text):
        if name != context:
            continue
        for block in MSG.findall(body):
            t = TRN.search(block)
            if t and not t.group(1) and t.group(2):
                out[html.unescape(SRC.search(block).group(1))] = html.unescape(t.group(2))
    return out


def lower_first(s: str) -> str:
    """Lowercase an initial capital unless it starts an acronym or a
    symbol ("Width W" -> "width W", "L flap" stays)."""
    if len(s) > 1 and s[0].isupper() and s[1].islower():
        return s[0].lower() + s[1:]
    return s


def derived(sv: dict[str, str], pattern: str) -> dict[str, str]:
    out = {}
    for text, kind, src in gss.property_texts():
        if kind == "tooltip":
            tr = sv.get(src)
        elif kind == "name":
            tr = sv.get(src)
        elif kind == "name_auto":
            tr = sv[src] + " (auto)" if src in sv else None
        else:
            label, rule = src.split("\n", 1)
            tr = (pattern.format(label=lower_first(sv[label]), rule=sv[rule])
                  if label in sv and rule in sv else None)
        if tr:
            out[text] = tr
    return out


def fill(path: str) -> int:
    text = open(path, encoding="utf-8").read()
    style = table(text, "PaperFoldStyle")
    pattern = table(text, "PaperFold").get(gss.AUTO_PATTERN, gss.AUTO_PATTERN)
    want = derived(style, pattern)
    n = 0

    def ctx(m):
        nonlocal n
        name, body = m.group(1), m.group(2)
        if name != "App::Property":
            return m.group(0)

        def one(mm):
            nonlocal n
            block = mm.group(0)
            src = html.unescape(SRC.search(block).group(1))
            if src not in want:
                return block
            t = TRN.search(block)
            if t and not t.group(1) and html.unescape(t.group(2)) == want[src]:
                return block
            n += 1
            esc = html.escape(want[src], quote=False).replace("'", "&apos;")
            return TRN.sub(lambda _m: f"<translation>{esc}</translation>", block, count=1)

        return m.group(0).replace(body, MSG.sub(one, body))

    new = CTX.sub(ctx, text)
    if new != text:
        open(path, "w", encoding="utf-8").write(new)
    return n


def main() -> None:
    for path in sorted(glob.glob(os.path.join(TR, "PaperFold_*.ts"))):
        print(os.path.basename(path), "filled", fill(path))


if __name__ == "__main__":
    main()
