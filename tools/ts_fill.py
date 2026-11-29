#!/usr/bin/env python3
"""Fill unfinished entries of a Qt .ts file from a tab-separated list.

    tools/ts_fill.py freecad/paperfold/resources/translations/PaperFold_sv-SE.ts \
        < new_texts.tsv
    tools/ts_fill.py --list FILE.ts      # print the unfinished source texts

Each input line is ``source<TAB>translation`` (``\\n`` and ``\\t`` escapes
allowed). Only entries marked ``type="unfinished"`` whose source matches
exactly are filled; the rest of the file is left byte for byte as lupdate
wrote it (edited by text replacement, not re-serialised). Run
tools/update_translations.sh afterwards to compile the .qm.
"""

from __future__ import annotations

import html
import re
import sys


def _unesc(s: str) -> str:
    return s.replace("\\n", "\n").replace("\\t", "\t")


MSG = re.compile(r"(<message>.*?</message>)", re.S)
SRC = re.compile(r"<source>(.*?)</source>", re.S)
UNF = re.compile(r'<translation type="unfinished">(.*?)</translation>', re.S)


def unfinished(text: str) -> list[str]:
    out = []
    for m in MSG.finditer(text):
        block = m.group(1)
        if UNF.search(block):
            out.append(html.unescape(SRC.search(block).group(1)))
    return out


def fill(text: str, table: dict[str, str]) -> tuple[str, int]:
    n = 0

    def repl(m):
        nonlocal n
        block = m.group(1)
        src = html.unescape(SRC.search(block).group(1))
        if src in table and UNF.search(block):
            n += 1
            tr = html.escape(table[src], quote=False).replace("'", "&apos;")
            return UNF.sub(lambda _m: f"<translation>{tr}</translation>", block, count=1)
        return block

    return MSG.sub(repl, text), n


def main(argv: list[str]) -> int:
    if argv[:1] == ["--list"]:
        for s in unfinished(open(argv[1], encoding="utf-8").read()):
            print(s.replace("\n", "\\n"))
        return 0
    path = argv[0]
    table = {}
    for line in sys.stdin.read().splitlines():
        if line.strip():
            a, b = line.split("\t", 1)
            table[_unesc(a)] = _unesc(b)
    text = open(path, encoding="utf-8").read()
    new, n = fill(text, table)
    open(path, "w", encoding="utf-8").write(new)
    left = unfinished(new)
    print(f"filled {n}, unfinished left {len(left)}")
    for s in left:
        print("  " + s.replace("\n", "\\n"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
