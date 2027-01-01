"""Menu *Fuselage...*: make the fuselage of the aircraft (from its reference dimensions) or open the one it has."""

__title__ = "AirPlaneDesign - fuselage command"

import os

import FreeCAD

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.paths import ICONS_DIR

from . import fuselageObject as FO


def openFuselage(doc, selection=()):
    """The fuselage of the selection: the one selected, else that of the aircraft of the selection or of the only aircraft, made when missing."""
    from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI

    for obj in selection:
        if FO.isFuselage(obj):
            return obj
    planes = [p for p in (PI.planeOf(o) for o in selection) if p is not None] or [o for o in doc.Objects if PI.isPlane(o)]
    plane = planes[0] if planes else None
    existing = FO.fuselagesOf(plane) if plane is not None else [o for o in doc.Objects if FO.isFuselage(o)]
    return existing[0] if existing else FO.createFuselage(doc, plane)


class CommandFuselage:
    def GetResources(self):
        return {"Pixmap": os.path.join(ICONS_DIR, "fuselage.svg"), "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignFuselage", "Fuselage..."),
                "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignFuselage", "Make the fuselage of the aircraft, or edit its stations")}

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        import FreeCADGui
        from PySide import QtWidgets

        from . import fuselagePanel

        try:
            obj = openFuselage(FreeCAD.ActiveDocument, FreeCADGui.Selection.getSelection())
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), translate("Fuselage", "Fuselage"), str(exc))
            return
        fuselagePanel.show(obj)


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignFuselage", CommandFuselage())
