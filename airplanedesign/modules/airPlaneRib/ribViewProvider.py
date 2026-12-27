#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.3
#
# For FreeCAD Versions = or > 0.17 Revision xxxx
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License (LGPL)
# as published by the Free Software Foundation; either version 2 of
# the License, or (at your option) any later version.
# for detail see the LICENCE text file.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Library General Public License for more details.
#
################################################

__title__ = "FreeCAD airPlaneRib - rib view provider"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import freecad_imports

# Import des modules FreeCAD avec autocomplétion
try:
    import FreeCAD, FreeCADGui, os, math
    from freecad_imports import App, Gui, Vector, Console
except ImportError:
    from freecad_imports import App, Gui, Vector, Console
    import os, math

from PySide import QtCore
from PySide import QtGui
from airplanedesign import colors
from airplanedesign.paths import ICONS_DIR as smWB_icons_path
from .ribEditor import RibEditor, openRibEditor  # noqa: F401


def ribHolder(rib):
    """What a rib belongs to as a structural rib, as ``(object, reason)``, or None.

    The root rib of a wing, the root rib (``Base``) of a panel and the first and last rib of a
    panel are what the wing is built from: deleting one by hand leaves a panel without a root. An
    intermediate rib, or a rib that belongs to nothing, can be deleted (the panel offers it back
    when it is rebuilt)."""
    for other in rib.InList:
        names = other.PropertiesList
        if "WingPanels" in names and getattr(other, "RootRib", None) is rib:
            return other, "the root rib of the wing %s" % other.Label
        if "Hullcurves" in names:
            if getattr(other, "Base", None) is rib:
                return other, "the root rib of the panel %s" % other.Label
            ribs = list(getattr(other, "Ribs", None) or [])
            if rib in ribs and rib in (ribs[0], ribs[-1]):
                return other, "a root or tip rib of the panel %s" % other.Label
    return None


class ViewProviderWingRib:
    def __init__(self, obj):
        """Set this object to the proxy object of the actual view provider"""
        obj.Proxy = self
        colors.paint(obj, colors.RIB)  # a blue darker than the skin of the wing

    def getDefaultDisplayMode(self):
        """Return the name of the default display mode. It must be defined in getDisplayModes."""
        return "Flat Lines"

    def getIcon(self):
        """Return the icon in XPM format which will appear in the tree view. This method is\
            optional and if not defined a default icon is shown."""
        return os.path.join(smWB_icons_path, "rib.xpm")

    def __getstate__(self):
        """When saving the document this object gets stored using Python's json module.\
            Since we have some un-serializable parts here -- the Coin stuff -- we must define this method\
            to return a tuple of all serializable objects or None."""
        return None

    def __setstate__(self, state):
        """When restoring the serialized object from document we have the chance to set some internals here.\
            Since no data were serialized nothing needs to be done here."""
        return None

    def dumps(self):
        """When saving the document this object gets stored using Python's json module.\
            Since we have some un-serializable parts here -- the Coin stuff -- we must define this method\
            to return a tuple of all serializable objects or None."""
        return None

    def loads(self, state):
        """When restoring the serialized object from document we have the chance to set some internals here.\
            Since no data were serialized nothing needs to be done here."""
        return None

    def onDelete(self, feature, subelements):
        """Refuse to delete a rib the wing is built from (see ``ribHolder``)."""
        from airplanedesign import treeDelete

        rib = feature.Object
        holder = ribHolder(rib)
        if holder is None:
            # an intermediate or a loose rib: allowed, after a confirmation
            return treeDelete.confirmRibDelete(rib)
        FreeCAD.Console.PrintError(
            "%s is %s: it was not deleted. Delete the panel instead, or undo.\n"
            % (rib.Label, holder[1])
        )
        treeDelete.refuseRibDelete(rib, holder[1])
        return False

    def setEdit(self, vobj, mode):
        """Double click: the wing panel (dock), on the *Ribs* tab, for a rib of a wing it can show; for a loose rib, or a wing it cannot show (an
        older release), the rib editor dialog (it applies and closes by itself). The dialog also stays one release as *Edit the rib...*."""
        from airplanedesign import selection as SEL
        from airplanedesign.modules.airPlaneWing import wingDock, wingDockModel

        rib = vobj.Object
        wing = SEL.wingOf(rib)
        if wing is not None and wingDockModel.isReadable(wing):
            wingDock.showDock().followSelection([rib])
        else:
            openRibEditor(rib, FreeCADGui.getMainWindow())  # shows the error if it cannot open
        FreeCADGui.ActiveDocument.resetEdit()
        return True

    def unsetEdit(self, vobj, mode):
        return True
