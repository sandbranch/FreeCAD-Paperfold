"""Translation helpers for the workbench (Qt .ts/.qm, FreeCAD's addon
convention: see the Addon Academy "Translations (i18n)" guide).

Contexts:

``"PaperFold"``
    the workbench's own panels, dialogs and messages;
``"PaperFoldStyle"``
    texts declared by the style schemas in ``core`` (style names, field
    labels, tooltips, auto rules, choice values). ``core`` stays free of
    FreeCAD and Qt, so these are listed for ``lupdate`` in the generated
    ``_schema_strings.py`` (``tools/gen_schema_strings.py``; a test fails
    when it is out of date) and looked up here at run time;
``"PaperFold_<Command>"``
    command menu texts and tooltips (FreeCAD looks them up with the command
    name as context);
``"Workbench"``
    toolbar and menu names; ``"App::Property"`` property descriptions.

Compiled files live in ``resources/translations`` as
``PaperFold_<locale>.qm``; FreeCAD loads the one matching its language
(``sv-SE`` for Swedish).
"""

from __future__ import annotations

import os

import FreeCAD as App

TRANSLATIONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "resources", "translations")


def QT_TRANSLATE_NOOP(context, text):  # noqa: N802 (Qt's name, lupdate keys on it)
    return text


def translate(context, text):
    """Qt lookup through FreeCAD (returns ``text`` when no translation)."""
    qt = getattr(App, "Qt", None)
    if qt is None or not text:
        return text
    return qt.translate(context, text)


def tr(text: str) -> str:
    """Workbench text, context "PaperFold", for strings built at run time
    (literals should call ``translate("PaperFold", ...)`` directly so
    lupdate sees them)."""
    return translate("PaperFold", text)


def tr_style(text: str) -> str:
    """A text declared by a style schema (context "PaperFoldStyle")."""
    return translate("PaperFoldStyle", text)


def install() -> None:
    """Register the translations folder with FreeCAD and reload the
    translators for the current language."""
    import FreeCADGui as Gui

    Gui.addLanguagePath(TRANSLATIONS)
    Gui.updateLocale()
