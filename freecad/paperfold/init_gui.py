"""Registers the PaperFold workbench. FreeCAD imports this module at GUI
start for every ``freecad.*`` package that has one."""

import FreeCADGui as Gui

from .resources import icon


class PaperFoldWorkbench(Gui.Workbench):
    MenuText = "PaperFold"
    ToolTip = "Parametric FEFCO and ECMA packaging dielines"
    Icon = icon("PaperFold")

    def Initialize(self):
        from .gui import commands

        commands.register()
        self.appendToolbar("PaperFold", commands.COMMANDS)
        self.appendMenu("PaperFold", commands.COMMANDS)

    def Activated(self):
        pass

    def Deactivated(self):
        pass

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(PaperFoldWorkbench())
