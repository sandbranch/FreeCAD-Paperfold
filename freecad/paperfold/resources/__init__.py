"""Icons and other files shipped with the workbench."""

import os

ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")


def icon(name: str) -> str:
    """Absolute path of an icon in resources/icons, e.g. ``icon("PaperFold")``."""
    return os.path.join(ICONS, name + ".svg")
