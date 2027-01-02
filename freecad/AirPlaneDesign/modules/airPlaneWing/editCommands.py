"""Toolbar and menu commands that open the editors (roadmap 8.1.1).

Until now an editor opened only by a double click on the object in the tree. These two commands give the wing editor
and the rib editor an icon, with the selection rule of ``freecad.AirPlaneDesign.selection``: a command is **active only when
it knows what to edit** (so its icon is greyed out otherwise, and the tooltip says what it needs)."""

__title__ = "FreeCAD Airplane Design - editing commands"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from freecad.AirPlaneDesign import selection as SEL
from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

from .wingCommon import FreeCAD, FreeCADGui, os, smWB_icons_path

_WHY = {
    SEL.NO_SELECTION: QT_TRANSLATE_NOOP("EditCommands", "Select a wing, a wing panel, a rib or a structure element (or open a document that has exactly one wing)"),
    SEL.NOT_A_WING_PART: QT_TRANSLATE_NOOP("EditCommands", "The selected object does not belong to a wing"),
    SEL.NOT_A_RIB: QT_TRANSLATE_NOOP("EditCommands", "Select a rib"),
}


def _selected():
    return [s.Object for s in FreeCADGui.Selection.getSelectionEx()]


def _say(reason):
    FreeCAD.Console.PrintError(translate("EditCommands", _WHY[reason]) + "\n")


class CommandEditWing:
    "Open the wing editor on the wing of the selection."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "wing2.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignEditWing", "Edit the wing..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignEditWing", "Open the wing editor (the older dialog, kept for one release: the Wing panel replaces it) on the selected wing, or on the wing that "
                                         "holds the selected panel, rib or structure element; with nothing selected, on the only wing of the document"),
        }

    def _wing(self):
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return None, SEL.NO_SELECTION
        return SEL.wingFor(_selected(), doc.Objects)

    def IsActive(self):
        return self._wing()[0] is not None

    def Activated(self):
        wing, reason = self._wing()
        if wing is None:
            _say(reason)
            return
        from .wingEditor import openWingEditor

        openWingEditor(wing, FreeCADGui.getMainWindow())


class CommandEditRib:
    "Open the rib editor on the selected rib."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "rib.svg"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignEditRib", "Edit the rib..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignEditRib", "Open the rib editor (the older dialog, kept for one release: the Ribs tab of the Wing panel replaces it) on the selected rib: its profile, chord and "
                                         "thickness, for this rib, the ribs of its panel or the whole wing"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None and SEL.ribFor(_selected())[0] is not None

    def Activated(self):
        rib, reason = SEL.ribFor(_selected())
        if rib is None:
            _say(reason)
            return
        from freecad.AirPlaneDesign.modules.airPlaneRib.ribEditor import openRibEditor

        openRibEditor(rib, FreeCADGui.getMainWindow())


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignEditWing", CommandEditWing())
    register("airPlaneDesignEditRib", CommandEditRib())
