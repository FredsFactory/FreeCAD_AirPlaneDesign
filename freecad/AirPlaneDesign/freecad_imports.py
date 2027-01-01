"""Shared imports for scripts and workbench modules running in FreeCAD."""

import FreeCAD
import FreeCADGui
import Draft
import Mesh
import Part
import Sketcher
from FreeCAD import Console, Matrix, Placement, Rotation, Vector

try:
    from FreeCADGui import Workbench
except ImportError:
    # Some FreeCAD versions do not export the base class from FreeCADGui.
    class Workbench:
        def __init__(self):
            self.MenuText = ""
            self.ToolTip = ""
            self.Icon = ""

        def GetResources(self):
            return {
                "Pixmap": self.Icon,
                "MenuText": self.MenuText,
                "ToolTip": self.ToolTip,
            }

        def Initialize(self):
            pass

        def Activated(self):
            pass

        def Deactivated(self):
            pass


App = FreeCAD
Gui = FreeCADGui

__all__ = [
    "App",
    "Gui",
    "Part",
    "Draft",
    "Mesh",
    "Sketcher",
    "Vector",
    "Placement",
    "Rotation",
    "Matrix",
    "Console",
    "FreeCAD",
    "FreeCADGui",
    "Workbench",
]
