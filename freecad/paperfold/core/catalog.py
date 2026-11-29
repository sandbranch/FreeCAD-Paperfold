"""Translations without Qt, for the command line tool.

The workbench translates through Qt (FreeCAD loads the compiled .qm). The
command line tool has no Qt, so it reads the same translations from the
Qt Linguist source files shipped next to them
(``resources/translations/PaperFold_<locale>.ts``, plain XML): one source
of truth, no second catalogue to keep in step.

    from freecad.paperfold.core.catalog import load
    sv = load("sv")          # or "sv-SE", "sv_SE"
    sv(msg("Cut"))           # "Skär"

Unfinished and obsolete entries are skipped (the English text is used).
"""

from __future__ import annotations

import glob
import os
import xml.etree.ElementTree as ET
from functools import lru_cache

from .messages import ENGLISH, Lang, error

TRANSLATIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "resources", "translations")


def _locale_files() -> dict[str, str]:
    """Locale (``sv-SE``) -> .ts file."""
    out = {}
    for path in sorted(glob.glob(os.path.join(TRANSLATIONS, "PaperFold_*.ts"))):
        out[os.path.basename(path)[len("PaperFold_"):-3]] = path
    return out


def languages() -> list[str]:
    """Language codes :func:`load` accepts: "en" plus each shipped locale
    and its language part ("sv", "sv-SE")."""
    codes = ["en"]
    for loc in _locale_files():
        codes += [loc.split("-")[0], loc]
    return list(dict.fromkeys(codes))


@lru_cache(maxsize=None)
def read_ts(path: str) -> dict[tuple[str, str], str]:
    """``{(context, source): translation}`` of the finished entries."""
    table = {}
    root = ET.parse(path).getroot()
    for ctx in root.iter("context"):
        name = ctx.findtext("name", "")
        for m in ctx.iter("message"):
            src = m.findtext("source")
            tr = m.find("translation")
            if src is None or tr is None or tr.get("type") in ("unfinished", "obsolete",
                                                               "vanished"):
                continue
            if tr.text:
                table[(name, src)] = tr.text
    return table


def load(code: str | None) -> Lang:
    """The language ``code`` ("en", "sv", "sv-SE", "sv_SE"; None or ""
    means English) as a :class:`Lang`."""
    if not code or code.lower() in ("en", "en-us", "en-gb", "c", "posix"):
        return ENGLISH
    want = code.replace("_", "-").lower()
    files = _locale_files()
    for loc, path in files.items():
        if want in (loc.lower(), loc.split("-")[0].lower()):
            table = read_ts(path)
            return Lang(lambda ctx, text: table.get((ctx, text), text), code=loc)
    raise error("unknown language {code}; known: {known}", code=repr(code),
                known=", ".join(languages()))
