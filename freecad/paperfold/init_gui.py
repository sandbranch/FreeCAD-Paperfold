"""Registers the PaperFold workbench. FreeCAD imports this module at GUI
start for every ``freecad.*`` package that has one."""

import FreeCADGui as Gui

from .gui.i18n import QT_TRANSLATE_NOOP, install, translate
from .resources import icon

# translations first, so the texts below are looked up in the user's language
install()


class PaperFoldWorkbench(Gui.Workbench):
    MenuText = "PaperFold"
    ToolTip = translate("Workbench", "Parametric FEFCO and ECMA packaging dielines")
    Icon = icon("PaperFold")

    def Initialize(self):
        from .gui import commands

        commands.register()
        self.appendToolbar(QT_TRANSLATE_NOOP("Workbench", "PaperFold"), commands.COMMANDS)
        self.appendMenu(QT_TRANSLATE_NOOP("Workbench", "PaperFold"), commands.COMMANDS)

    def Activated(self):
        pass

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(PaperFoldWorkbench())
