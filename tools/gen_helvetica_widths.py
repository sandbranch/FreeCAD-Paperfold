"""Regenerate freecad/paperfold/core/_helvetica.py from the Adobe Core 14
AFM files (Helvetica, Helvetica-Bold), for the characters of
WinAnsiEncoding (Windows code page 1252, PDF 32000-1 Annex D).

    python3 tools/gen_helvetica_widths.py /path/to/pdfcorefonts > freecad/paperfold/core/_helvetica.py

Needs fontTools (for the Adobe Glyph List). Debian ships the AFM files in
python-matplotlib-data (/usr/share/matplotlib/mpl-data/fonts/pdfcorefonts).
"""
import os
import sys

from fontTools.agl import UV2AGL

# AGL entries fontTools leaves out (the Adobe names used in the AFM files)
EXTRA = {0xB2: "twosuperior", 0xB3: "threesuperior", 0xB9: "onesuperior"}

NOTICE = """\
# Glyph widths of Helvetica and Helvetica-Bold, extracted from Adobe's
# Core 14 AFM files (only the WX advance widths of the WinAnsiEncoding
# characters are kept; the rest of the files is not reproduced; generated
# by tools/gen_helvetica_widths.py; do not edit; keys are written as
# escapes so the file stays ASCII).
#
# Copyright (c) 1985, 1987, 1989, 1990, 1997 Adobe Systems Incorporated.
# All Rights Reserved. Helvetica is a trademark of Linotype-Hell AG and/or
# its subsidiaries.
#
# This file and the 14 PostScript(R) AFM files it accompanies may be used,
# copied, and distributed for any purpose and without charge, with or
# without modification, provided that all copyright notices are retained;
# that the AFM files are not distributed without this file; that all
# modifications to this file or any of the AFM files are prominently noted
# in the modified file(s); and that this paragraph is not modified. Adobe
# Systems has no responsibility or obligation to support the use of the AFM
# files.
"""


def widths(path):
    out = {}
    for line in open(path, encoding="latin-1"):
        if line.startswith("C "):
            parts = dict(p.strip().split(" ", 1) for p in line.split(";") if p.strip())
            out[parts["N"]] = int(parts["WX"])
    return out


def table(afm):
    w = widths(afm)
    res = {}
    for b in range(32, 256):
        if b == 0x7F:
            continue
        try:
            ch = bytes([b]).decode("cp1252")
        except UnicodeDecodeError:
            continue
        name = "space" if b == 0xA0 else ("hyphen" if b == 0xAD else UV2AGL.get(ord(ch), EXTRA.get(b)))
        if name in w:
            res[ch] = w[name]
    return res


def main(d):
    print('"""Helvetica advance widths (per 1000 em) for WinAnsiEncoding text."""')
    print()
    print(NOTICE)
    for var, fn in (("REGULAR", "Helvetica.afm"), ("BOLD", "Helvetica-Bold.afm")):
        t = table(os.path.join(d, fn))
        items = [f"{ascii(ch)}: {v}" for ch, v in t.items()]
        print(f"{var} = {{")
        line = "   "
        for it in items:
            if len(line) + len(it) + 2 > 79:
                print(line.rstrip())
                line = "   "
            line += " " + it + ","
        print(line.rstrip())
        print("}")
        print()


if __name__ == "__main__":
    main(sys.argv[1])
